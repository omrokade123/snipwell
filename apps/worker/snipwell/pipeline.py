"""Orchestrates one job: ingest → transcribe → pick → (reframe + render) per clip.

Job state lives in data/jobs/<id>/job.json so the CLI, the local API and (Day 2) the Supabase
queue all read the same thing. Clips are appended as each one finishes.
"""
from __future__ import annotations

import json
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
import logging
import os
import time
import traceback
import uuid
from pathlib import Path

from . import picker, reframe, render
from .config import settings
from .ingest import ingest
from .transcribe import all_words, transcribe

log = logging.getLogger(__name__)
JOBS = settings.data_dir / "jobs"

STAGES = ["queued", "downloading", "transcribing", "picking", "rendering", "done", "failed"]


def job_dir(job_id: str) -> Path:
    return JOBS / job_id


def load(job_id: str) -> dict:
    return json.loads((job_dir(job_id) / "job.json").read_text(encoding="utf-8"))


_SAVE_LOCK = threading.Lock()


def save(job: dict) -> None:
    with _SAVE_LOCK:  # download threads and render threads all report progress
        _save(job)


def _save(job: dict) -> None:
    d = job_dir(job["id"])
    d.mkdir(parents=True, exist_ok=True)
    tmp = d / f"job.json.{uuid.uuid4().hex[:8]}.tmp"
    job["updated_at"] = time.time()
    tmp.write_text(json.dumps(job, ensure_ascii=False, indent=1), encoding="utf-8")
    # Windows refuses to replace a file while another process (the API serving progress) has it open.
    # That read lasts milliseconds, so wait and retry instead of failing the job.
    for attempt in range(20):
        try:
            os.replace(tmp, d / "job.json")
            return
        except PermissionError:
            if attempt == 19:
                raise
            time.sleep(0.05)


DEFAULT_OPTIONS = {"captions": True, "hook": True, "reframe": True, "duration": "auto",
                   "language": "auto", "range": None}
DURATIONS = {"0-30": (8, 30), "30-60": (30, 60), "60-120": (60, 120), "120-180": (120, 180)}


def create(source: str, mode: str = "viral", prompt: str | None = None, max_clips: int | None = None,
           cold_open: bool = True, preset: str = "ink", job_id: str | None = None, options: dict | None = None) -> dict:
    job = {"id": job_id or uuid.uuid4().hex[:12], "source": source, "mode": mode, "prompt": prompt,
           "max_clips": max_clips, "cold_open": cold_open, "preset": preset, "stage": "queued",
           "options": DEFAULT_OPTIONS | (options or {}),
           "progress": 0.0, "error": None, "meta": {}, "clips": [], "planned": 0, "created_at": time.time()}
    save(job)
    return job


FACE_LOCK = threading.Lock()
RENDER_WORKERS = int(os.getenv("SNIPWELL_RENDER_WORKERS", "3"))  # clips rendered at once

SHOWCASE = settings.data_dir / "showcase.json"


def _showcase_entries() -> list[dict]:
    if not SHOWCASE.exists():
        return []
    raw = json.loads(SHOWCASE.read_text(encoding="utf-8"))
    return [e if isinstance(e, dict) else {"id": e, "top": None} for e in raw]


def featured_top(job_id: str) -> int | None:
    """How many clips a featured demo video shows (its best ones), or None if not featured."""
    return next((e.get("top") or 10**6 for e in _showcase_entries() if e["id"] == job_id), None)


def best_clips(job: dict, top: int | None) -> dict:
    if not top:
        return job
    picked = sorted(job["clips"], key=lambda c: -c["score"])[:top]
    return {**job, "clips": sorted(picked, key=lambda c: -c["score"])}


def showcase() -> list[dict]:
    """Jobs featured on the landing page with their best clips only, in the order they were added."""
    out = []
    for e in _showcase_entries():
        try:
            job = load(e["id"])
        except FileNotFoundError:
            continue
        if job["clips"]:  # show a video once it has rendered clips; only those clips are listed
            out.append(best_clips(job, e.get("top")))
    return out


def set_title(job_id: str, title: str) -> None:
    job = load(job_id)
    job["meta"]["title"], job["meta"]["title_set"] = title.strip()[:150], True
    save(job)


def feature(job_id: str, on: bool = True, top: int | None = 8) -> list[dict]:
    entries = [e for e in _showcase_entries() if e["id"] != job_id] + ([{"id": job_id, "top": top}] if on else [])
    SHOWCASE.write_text(json.dumps(entries), encoding="utf-8")
    return entries


def _clip_text(words: list[dict], s: float, e: float) -> str:
    return " ".join(w["word"] for w in words if s <= w["start"] < e)


def run(job_id: str) -> dict:
    job = load(job_id)
    d = job_dir(job_id)

    def stage(name: str, progress: float):
        progress = round(progress, 2)
        # Download/transcribe hooks fire hundreds of times; only save when something visible changes.
        if job["stage"] == name and job["progress"] == progress:
            return
        job["stage"], job["progress"] = name, progress
        save(job)
        log.info("[%s] %s %.0f%%", job_id, name, progress * 100)

    job["clips"], job["planned"], job["error"] = [], 0, None  # a re-run starts clean (the transcript is cached)
    try:
        stage("downloading", 0.02)
        video, meta = ingest(job["source"], d, on_progress=lambda p: stage("downloading", 0.02 + 0.13 * p))
        kept = {k: job["meta"][k] for k in ("filename",) if job["meta"].get(k)}
        job["meta"] = meta | kept
        if kept.get("filename") and not job["meta"].get("title_set"):
            job["meta"]["title"] = Path(kept["filename"]).stem  # uploads: the user's file name, not ours

        stage("transcribing", 0.15)
        opts = DEFAULT_OPTIONS | job.get("options", {})
        lang = None if opts["language"] == "auto" else opts["language"]
        tr = transcribe(video, meta["duration"], d, language=lang, on_progress=lambda p: stage("transcribing", 0.15 + 0.4 * p))
        job["meta"]["language"] = tr["language"]
        words = all_words(tr)
        if not words:
            raise RuntimeError("No speech found in this video, so there is nothing to clip.")

        stage("picking", 0.55)
        picks = picker.pick_clips(tr, job["mode"], job.get("prompt"), job.get("max_clips"),
                                  length=DURATIONS.get(opts["duration"]), window=opts.get("range"), context=job["meta"])
        if not picks:
            raise RuntimeError("Couldn't find any clip-worthy moments in this video.")
        job["planned"] = len(picks)
        save(job)

        def render_one(i: int, c: dict) -> dict:
            ranges = [(c["start"], c["end"])]
            if job["cold_open"] and c.get("cold_open_start") is not None:
                ranges.insert(0, (c["cold_open_start"], c["cold_open_end"]))
            with FACE_LOCK:  # the face model is not thread-safe; it is also the quick part
                layouts = (reframe.plan(str(video), c["start"], c["end"], meta["width"], meta["height"])
                           if opts["reframe"] else [{"t0": c["start"], "t1": c["end"], "layout": "fit"}])
            out = render.render_clip(video, meta["width"], meta["height"], ranges, layouts,
                                     words if opts["captions"] else [],
                                     (c["title_line1"], c["title_line2"]) if opts["hook"] else None,
                                     d / "clips" / f"{i + 1:02d}",
                                     job.get("preset", "ink"))
            return {
                "index": i + 1, "start": c["start"], "end": c["end"], "duration": out["duration"],
                "title": f"{c['title_line1']} {c['title_line2']}".strip(), "title_lines": [c["title_line1"], c["title_line2"]],
                "score": c["score"], "reason": c["reason"],
                "cold_open": None if len(ranges) == 1 else [c["cold_open_start"], c["cold_open_end"]],
                "transcript": _clip_text(words, c["start"], c["end"]),
                "layouts": sorted({s["layout"] for s in out["layouts"]}),
                "file": f"clips/{i + 1:02d}/clip.mp4", "thumb": f"clips/{i + 1:02d}/thumb.jpg",
            }

        stage("rendering", 0.6)
        with ThreadPoolExecutor(max_workers=RENDER_WORKERS) as pool:
            futures = [pool.submit(render_one, i, c) for i, c in enumerate(picks)]
            for fut in as_completed(futures):  # each clip shows up as soon as it is done
                job["clips"].append(fut.result())
                job["clips"].sort(key=lambda x: x["index"])
                stage("rendering", 0.6 + 0.4 * len(job["clips"]) / len(picks))
                save(job)

        stage("done", 1.0)
    except Exception as e:  # surface a readable error to the user, keep the trace in logs
        log.error("[%s] failed: %s\n%s", job_id, e, traceback.format_exc())
        job["stage"], job["error"] = "failed", str(e)
        save(job)
    return job
