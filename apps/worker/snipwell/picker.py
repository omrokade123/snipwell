"""Step 3 — choose the clip-worthy moments, write hook titles, score them.

Uses Fireworks AI (OpenAI-compatible chat API) when FIREWORKS_API_KEY is set; otherwise a simple
offline heuristic so the pipeline still runs end to end in development.
"""
from __future__ import annotations

import json
import logging
import re
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from .config import settings
from .transcribe import all_words

log = logging.getLogger(__name__)
FIREWORKS_URL = "https://api.fireworks.ai/inference/v1/chat/completions"

Mode = Literal["viral", "topic", "phrases", "jokes", "product", "custom"]

MODE_BRIEF = {
    "viral": "the moments most likely to stop a scroll and be watched to the end: strong opinions, surprising facts, stories with a payoff, emotional peaks, clear advice",
    "topic": "one clip per distinct topic discussed, each a self-contained explanation of that topic",
    "phrases": "short memorable, quotable lines with just enough context to land (10-30 s)",
    "jokes": "the funniest moments: jokes, banter, reactions, with the full setup and punchline",
    "product": "moments that show or explain a product, feature, demo or result",
    "custom": "moments that match the user's request",
}


class Clip(BaseModel):
    start: float
    end: float
    title_line1: str = Field(description="first line of the hook title, 1-4 words")
    title_line2: str = Field(description="second line, the accent line, 1-4 words")
    score: int = Field(ge=0, le=100)
    reason: str
    cold_open_start: float | None = None
    cold_open_end: float | None = None


class ClipList(BaseModel):
    clips: list[Clip]


MIN_SCORE = 80  # clips scoring below this are never rendered


def target_count(duration: float) -> int:
    """An upper bound on clips for a video of this length, never a goal."""
    minutes = duration / 60
    if minutes < 5:
        return 2
    if minutes < 15:
        return 3
    if minutes < 30:
        return 4
    if minutes < 60:
        return 6
    return min(12, int(minutes / 6))


def _transcript_lines(transcript: dict) -> str:
    return "\n".join(f"[{s['start']:.1f}-{s['end']:.1f}] {s['text']}" for s in transcript["segments"])


def _title_language(language: str) -> str:
    if language == "hi":
        return "Hinglish: Hindi written in Roman letters the way people type it (for example: 'Yahi asli baat hai'), never Devanagari"
    if language == "en":
        return "English"
    return f"the same language as the transcript (language code {language}), in Roman letters where it is commonly written that way"


def _system_prompt(mode: Mode, language: str, n: int, min_len: int, max_len: int, prompt: str | None) -> str:
    want = MODE_BRIEF[mode] + (f'. User request: "{prompt}"' if prompt else "")
    title_lang = _title_language(language)
    return f"""You are a senior short-form video editor. You cut long videos into vertical clips for YouTube Shorts, Instagram Reels and TikTok.

Find ONLY the moments in this part of the video that would genuinely work as a standalone Short: {want}. At most {n}. Most stretches of a long video are not clip-worthy; returning 0 or 1 clip is normal and correct. Never pad the list to reach a number.

Rules for every clip:
- It must make sense on its own to someone who never saw the video: start where a thought starts (never mid-sentence, never on "and"/"so"/"but" filler) and end right after the point lands.
- Length {min_len}-{max_len} seconds. Use the [start-end] timestamps from the transcript lines; start and end must be line boundaries.
- Clips must not overlap. If you are unsure a moment would hold a stranger's attention for its whole length, leave it out.
- title_line1 + title_line2: a hook title that makes people want to watch, written in {title_lang}. Each line at most 22 characters (2-4 words); short and punchy beats complete. No clickbait lies, no emoji, no quotes.
- score 0-100 = how likely this clip is to stop a scroll and be watched to the end, on an absolute scale. Be a harsh editor: 90+ = would go viral, 80-89 = clearly strong, below 80 = do not include. Most moments in any video are below 80. reason = one short sentence on why it works.
- cold_open_start/cold_open_end: optional. If the clip contains a punchy 2-5 second line that would hook viewers better than its opening, give that line's timestamps (inside the clip). Otherwise null.

Reply with JSON only: {{"clips": [{{"start": 0.0, "end": 0.0, "title_line1": "", "title_line2": "", "score": 0, "reason": "", "cold_open_start": null, "cold_open_end": null}}]}}"""


def _call_fireworks(system: str, user: str) -> str:
    import httpx

    body = {
        "model": settings.fireworks_model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "max_tokens": 16000,  # reasoning models think before answering; leave them room
        "reasoning_effort": "medium",
        "temperature": 0.4,
        "response_format": {"type": "json_object"},
    }
    r = httpx.post(FIREWORKS_URL, json=body, timeout=300,
                   headers={"Authorization": f"Bearer {settings.fireworks_api_key}"})
    if r.status_code >= 400:
        raise ValueError(f"Fireworks error {r.status_code}: {r.text[:400]}")
    choice = r.json()["choices"][0]
    content = choice["message"].get("content")
    if not content:
        raise ValueError(f"empty reply (finish_reason={choice.get('finish_reason')})")
    return content


def _parse(text: str) -> ClipList:
    text = text.strip()
    m = re.search(r"\{.*\}", text, re.S)  # tolerate stray prose around the JSON
    return ClipList.model_validate_json(m.group(0) if m else text)


# ---------------------------------------------------------------- post-processing
def _snap(clips: list[Clip], words: list[dict], duration: float, min_len: float, max_len: float) -> list[Clip]:
    """Snap to real word boundaries, enforce length, drop overlaps, sort by score."""
    out: list[Clip] = []
    for c in sorted(clips, key=lambda c: -c.score):
        inside = [w for w in words if w["start"] >= c.start - 0.5 and w["end"] <= c.end + 0.5]
        if not inside:
            continue
        start, end = inside[0]["start"], inside[-1]["end"]
        if end - start > max_len:  # trim to the last word that fits
            inside = [w for w in inside if w["end"] - start <= max_len]
            end = inside[-1]["end"]
        if end - start < min_len * 0.6:
            continue
        start, end = max(0.0, start - 0.15), min(duration, end + 0.35)
        if any(start < o.end and end > o.start for o in out):
            continue
        co_s, co_e = c.cold_open_start, c.cold_open_end
        if co_s is None or co_e is None or not (start <= co_s < co_e <= end) or not (1.5 <= co_e - co_s <= 6) or co_s - start < 3:
            co_s = co_e = None
        out.append(c.model_copy(update={"start": round(start, 3), "end": round(end, 3),
                                        "cold_open_start": co_s, "cold_open_end": co_e}))
    return out


def _heuristic(transcript: dict, n: int, min_len: float, max_len: float) -> list[Clip]:
    """Offline fallback: windows of whole segments, scored by speech density and punctuation energy."""
    segs = transcript["segments"]
    cands = []
    for i in range(len(segs)):
        j, text = i, ""
        while j < len(segs) and segs[j]["end"] - segs[i]["start"] < max_len:
            text += " " + segs[j]["text"]
            length = segs[j]["end"] - segs[i]["start"]
            if length >= min_len:
                words = len(text.split())
                energy = text.count("?") * 3 + text.count("!") * 3 + len(re.findall(r"\d", text))
                cands.append((words / length + energy * 0.2, segs[i]["start"], segs[j]["end"], text.strip()))
            j += 1
    cands.sort(reverse=True)
    picked: list[Clip] = []
    for raw, s, e, text in cands:
        if len(picked) >= n:
            break
        if any(s < p.end and e > p.start for p in picked):
            continue
        words = text.split()
        picked.append(Clip(start=s, end=e, title_line1=" ".join(words[:3]), title_line2=" ".join(words[3:6]),
                           score=0, reason="offline picker (no FIREWORKS_API_KEY)"))
    for rank, c in enumerate(picked):  # spread scores by rank
        c.score = max(50, 92 - rank * 4)
    return picked


WINDOW_SECONDS = 1200


def _context_note(meta: dict | None, segs: list[dict]) -> str:
    """Title, description, tags and the chapters inside this section, to help the AI understand the topic."""
    if not meta:
        return ""
    lo, hi = segs[0]["start"], segs[-1]["end"]
    parts = []
    if meta.get("title"):
        parts.append(f"Video title: {meta['title']}")
    if meta.get("description"):
        parts.append("Description (excerpt): " + " ".join(meta["description"].split())[:600])
    if meta.get("tags"):
        parts.append("Tags: " + ", ".join(meta["tags"]))
    chapters = [c for c in meta.get("chapters") or [] if c.get("start") is not None and lo - 1 <= c["start"] <= hi]
    if chapters:
        parts.append("Chapters in this section: " + "; ".join(f"{c['start']:.0f}s {c['title']}" for c in chapters))
    if not parts:
        return ""
    return ("About this video (context only; pick moments from what is actually said in the transcript):\n"
            + "\n".join(parts) + "\n\n")


def _windows(segments: list[dict], size: float) -> list[list[dict]]:
    out, cur = [], []
    for seg in segments:
        if cur and seg["end"] - cur[0]["start"] > size:
            out.append(cur)
            cur = []
        cur.append(seg)
    if cur:
        out.append(cur)
    return out


def pick_clips(transcript: dict, mode: Mode = "viral", prompt: str | None = None,
               max_clips: int | None = None, length: tuple[int, int] | None = None,
               window: list[float] | None = None, context: dict | None = None) -> list[dict]:
    if window:  # only the part of the video the user chose
        lo, hi = float(window[0]), float(window[1])
        transcript = {**transcript, "segments": [s for s in transcript["segments"] if s["start"] >= lo and s["end"] <= hi],
                      "duration": max(1.0, hi - lo)}
    duration = transcript["duration"]
    words = all_words(transcript)
    if not words:
        return []
    min_len, max_len = length or ((10, 35) if mode == "phrases" else (20, 75))
    if duration < min_len * 1.5:  # very short source: one clip of everything
        min_len, max_len = 3, duration
    n = max_clips or target_count(duration)

    clips: list[Clip] = []
    if settings.fireworks_api_key:
        # Long videos go in ~20-minute windows: each reply stays small, and the model reads every part closely.
        def pick_window(seg_group: list[dict]) -> list[Clip]:
            span = seg_group[-1]["end"] - seg_group[0]["start"]
            want = max(1, round(n * span / duration) + 1)  # a ceiling for this window, not a target
            system = _system_prompt(mode, transcript["language"], want, min_len, max_len, prompt)
            user = _context_note(context, seg_group) + "Transcript with [start-end] seconds:\n\n" + "\n".join(
                f"[{s['start']:.1f}-{s['end']:.1f}] {s['text']}" for s in seg_group)
            for attempt in range(3):
                try:
                    return _parse(_call_fireworks(system, user)).clips
                except (ValidationError, ValueError, KeyError, AttributeError) as e:
                    log.warning("Picker reply invalid (window at %.0fs, attempt %d): %s", seg_group[0]["start"], attempt + 1, e)
            return []

        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(max_workers=4) as pool:  # windows are independent: ask about them at once
            for found in pool.map(pick_window, _windows(transcript["segments"], WINDOW_SECONDS)):
                clips += found
        if not clips:
            log.warning("Fireworks gave no usable clips; using offline picker")
    if not clips:
        clips = _heuristic(transcript, n, min_len, max_len)

    # Quality over quantity: only moments that clear the bar get rendered (less waiting, better clips).
    strong = [c for c in clips if c.score >= MIN_SCORE]
    snapped = _snap(strong, words, words[-1]["end"] + 1.0, min_len, max_len)[:n]
    return [c.model_dump() for c in snapped]
