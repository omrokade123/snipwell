"""Local job API. Only the website talks to the write endpoints (it holds WORKER_API_KEY and
has already checked sign-in and the paid plan); reads of a single job, its files and the
showcase are public so shared clip pages and the landing gallery work.

  uvicorn snipwell.api:app --port 8787
  POST /jobs          {"url": "...", "mode": "viral", ...}         X-Worker-Key, X-User-Id
  POST /jobs/upload   multipart: file + optional mode/prompt       X-Worker-Key, X-User-Id
  GET  /jobs?user_id=...                                           X-Worker-Key
  GET  /jobs/{id}, GET /showcase, GET /files/{id}/clips/01/clip.mp4  (public)
"""
from __future__ import annotations

import hmac
import logging
import re
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, HttpUrl

from . import ingest, pipeline
from .config import settings

log = logging.getLogger("snipwell.api")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
app = FastAPI(title="Snipwell worker")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:3000"], allow_methods=["GET"], allow_headers=["*"])
pipeline.JOBS.mkdir(parents=True, exist_ok=True)
app.mount("/files", StaticFiles(directory=pipeline.JOBS), name="files")

# One render at a time on a home PC; raise when running on a bigger box.
executor = ThreadPoolExecutor(max_workers=1)
ALLOWED = {".mp4", ".mov", ".webm", ".avi", ".mkv", ".m4v", ".mp3", ".m4a", ".wav"}
USER_ID = re.compile(r"^[A-Za-z0-9_\-]{1,64}$")

if not settings.worker_api_key:
    log.warning("WORKER_API_KEY is not set: anyone who can reach this port can create jobs.")


def require_key(x_worker_key: str | None = Header(default=None)) -> None:
    if settings.worker_api_key and not hmac.compare_digest(x_worker_key or "", settings.worker_api_key):
        raise HTTPException(401, "Missing or wrong worker key")


def user_header(x_user_id: str | None = Header(default=None)) -> str | None:
    if x_user_id is not None and not USER_ID.fullmatch(x_user_id):
        raise HTTPException(400, "Bad user id")
    return x_user_id


class Options(BaseModel):
    captions: bool = True
    caption_style: str = "ink"
    hook: bool = True
    reframe: bool = True
    duration: Literal["auto", "0-30", "30-60", "60-120", "120-180"] = "auto"
    language: Literal["auto", "en", "hi"] = "auto"
    range: tuple[float, float] | None = None


class JobIn(BaseModel):
    url: HttpUrl
    options: Options = Options()
    mode: str = "viral"
    prompt: str | None = None
    max_clips: int | None = None
    cold_open: bool = True
    preset: str = "ink"


def _public(job: dict) -> dict:
    hidden = {"user_id"}
    return {k: v for k, v in job.items() if k not in hidden and (k != "source" or str(v).startswith("http"))}


@app.post("/jobs", dependencies=[Depends(require_key)])
def create_job(body: JobIn, user_id: str | None = Depends(user_header)):
    opts = body.options.model_dump()
    job = pipeline.create(str(body.url), body.mode, body.prompt, body.max_clips, body.cold_open,
                          opts.pop("caption_style"), options=opts)
    job["user_id"] = user_id
    pipeline.save(job)
    executor.submit(pipeline.run, job["id"])
    return _public(job)


@app.post("/jobs/upload", dependencies=[Depends(require_key)])
def upload_job(file: UploadFile = File(...), mode: str = Form("viral"), prompt: str | None = Form(None),
               max_clips: int | None = Form(None), options: str | None = Form(None),
               user_id: str | None = Depends(user_header)):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED:
        raise HTTPException(415, f"Unsupported file type {ext or '(none)'}")
    try:
        opts = Options.model_validate_json(options).model_dump() if options else Options().model_dump()
    except ValueError:
        raise HTTPException(422, "Invalid options")
    job = pipeline.create("pending-upload", mode, prompt, max_clips, True, opts.pop("caption_style"), options=opts)
    d = pipeline.job_dir(job["id"])
    dest = d / f"upload{ext}"
    limit = settings.max_upload_mb * 1024 * 1024
    written = 0
    with dest.open("wb") as out:
        while chunk := file.file.read(8 * 1024 * 1024):
            written += len(chunk)
            if written > limit:
                out.close()
                shutil.rmtree(d, ignore_errors=True)
                raise HTTPException(413, f"File is larger than {settings.max_upload_mb} MB")
            out.write(chunk)
    job["source"] = str(dest)
    job["user_id"] = user_id
    job["meta"]["filename"] = re.sub(r"[^\w.\- ]", "", file.filename or "upload")[:120]
    pipeline.save(job)
    executor.submit(pipeline.run, job["id"])
    return _public(job)


@app.post("/jobs/{job_id}/rerun", dependencies=[Depends(require_key)])
def rerun_job(job_id: str):
    """Pick and render again, reusing the cached transcript (admin/maintenance)."""
    if not re.fullmatch(r"[a-f0-9]{12}", job_id) or not (pipeline.job_dir(job_id) / "job.json").exists():
        raise HTTPException(404, "Job not found")
    executor.submit(pipeline.run, job_id)
    return {"id": job_id, "stage": "queued"}


@app.get("/jobs", dependencies=[Depends(require_key)])
def list_jobs(user_id: str):
    if not USER_ID.fullmatch(user_id):
        raise HTTPException(400, "Bad user id")
    jobs = [pipeline.load(p.name) for p in pipeline.JOBS.iterdir() if (p / "job.json").exists()]
    mine = [j for j in jobs if j.get("user_id") == user_id]
    return [_public(j) for j in sorted(mine, key=lambda j: -j["created_at"])]


class ProbeIn(BaseModel):
    url: HttpUrl


@app.post("/probe", dependencies=[Depends(require_key)])
def probe_link(body: ProbeIn):
    """Title, channel, thumbnail and length of a link, without downloading the video."""
    try:
        return ingest.probe_link(str(body.url))
    except ingest.IngestError as e:
        raise HTTPException(422, str(e))


@app.get("/showcase")
def showcase():
    """Finished videos picked for the landing page gallery (python -m snipwell.cli feature <job_id>)."""
    return [_public(j) for j in pipeline.showcase()]


@app.get("/jobs/{job_id}")
def get_job(job_id: str):
    if not re.fullmatch(r"[a-f0-9]{12}", job_id) or not (pipeline.job_dir(job_id) / "job.json").exists():
        raise HTTPException(404, "Job not found")
    job = pipeline.load(job_id)
    # A featured demo shows only its best clips to visitors.
    return _public(pipeline.best_clips(job, pipeline.featured_top(job_id)))
