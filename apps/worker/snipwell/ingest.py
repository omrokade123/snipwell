"""Step 1 — get the source video onto local disk (link via yt-dlp, or an uploaded file)."""
from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlparse

from .config import settings


class IngestError(RuntimeError):
    pass


def is_url(source: str) -> bool:
    p = urlparse(source)
    return p.scheme in ("http", "https") and bool(p.netloc)


def probe(path: Path) -> dict:
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-print_format", "json", "-show_format", "-show_streams", str(path)],
        capture_output=True, text=True, check=True,
    ).stdout
    info = json.loads(out)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    if v is None:
        raise IngestError("File has no video stream")
    num, den = (v.get("r_frame_rate") or "30/1").split("/")
    return {
        "duration": float(info["format"]["duration"]),
        "width": int(v["width"]),
        "height": int(v["height"]),
        "fps": float(num) / float(den or 1),
        "has_audio": any(s["codec_type"] == "audio" for s in info["streams"]),
    }


def _friendly(err: str) -> str:
    e = err.lower()
    if "sign in to confirm" in e or "not a bot" in e:
        return "YouTube is asking us to prove we're not a bot. Try again in a few minutes, or upload the file instead."
    if "private" in e or "sign in" in e or "members" in e or "login" in e:
        return "This video is private or needs a login. Make it public or unlisted, or upload the file instead."
    if "not available in your country" in e or "geo" in e:
        return "This video is blocked in our region. Upload the file instead."
    if "is_live" in e or "live event" in e:
        return "Live streams can't be clipped until they finish. Try again once the stream has ended."
    if "duration" in e and "<" in e:
        return f"This video is longer than {settings.max_source_minutes} minutes."
    if "404" in e or "unsupported url" in e or "unable to download webpage" in e or "no video formats" in e:
        return "We couldn't find a video at that link. Check the link, or upload the file instead."
    return "We couldn't download that video. Check the link, or upload the file instead."


def probe_link(url: str) -> dict:
    import yt_dlp

    try:
        with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "noplaylist": True, "skip_download": True}) as ydl:
            info = ydl.extract_info(url, download=False)
    except Exception as e:  # yt_dlp raises many types
        raise IngestError(_friendly(str(e))) from e
    if info.get("is_live"):
        raise IngestError("Live streams can't be clipped until they finish.")
    return {"title": info.get("title"), "channel": info.get("uploader") or info.get("channel"),
            "thumbnail": info.get("thumbnail"), "duration": info.get("duration"),
            "webpage_url": info.get("webpage_url", url)}


def download(url: str, job_dir: Path, on_progress=None) -> tuple[Path, dict]:
    """Download with yt-dlp. Works for YouTube, Twitch VODs, Kick, Vimeo, Loom, Dailymotion,
    Rumble, Streamable, public Drive/Dropbox links and direct MP4 URLs (~1800 extractors)."""
    import yt_dlp

    meta: dict = {}
    done: list[Path] = []

    def hook(d):
        if on_progress and d.get("status") == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            if total:
                try:  # a progress update must never abort the download itself
                    on_progress(d.get("downloaded_bytes", 0) / total)
                except Exception:
                    pass

    opts = {
        # <=1080p is plenty for a 1080x1920 crop; prefer mp4/m4a to avoid re-muxing.
        "format": "bv*[height<=1080][ext=mp4]+ba[ext=m4a]/bv*[height<=1080]+ba/b[height<=1080]/b",
        "merge_output_format": "mp4",
        "outtmpl": str(job_dir / "source.%(ext)s"),
        "noplaylist": True,
        "concurrent_fragment_downloads": 8,  # YouTube serves pieces; fetch 8 at once
        "quiet": True,
        "no_warnings": True,
        "progress_hooks": [hook],
        "match_filter": yt_dlp.utils.match_filter_func(f"!is_live & duration < {settings.max_source_minutes * 60}"),
    }
    try:
        # Pieces left by an interrupted attempt would confuse the downloader and the file pick below.
        for leftover in job_dir.glob("source.*"):
            if ".part" in leftover.name or leftover.name.endswith(".ytdl") or ".f" in leftover.stem:
                leftover.unlink(missing_ok=True)
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(url, download=True)
            done = [Path(r["filepath"]) for r in info.get("requested_downloads") or [] if r.get("filepath")]
            meta = {
                "title": info.get("title"),
                "uploader": info.get("uploader"),
                "thumbnail": info.get("thumbnail"),
                "language": info.get("language"),
                "webpage_url": info.get("webpage_url", url),
                # Context for the AI picker: the creator's own summary and structure.
                "description": (info.get("description") or "")[:1500],
                "chapters": [{"start": c.get("start_time"), "title": c.get("title")} for c in (info.get("chapters") or [])][:60],
                "tags": (info.get("tags") or [])[:15],
            }
    except Exception as e:  # yt_dlp raises many types
        raise IngestError(_friendly(str(e))) from e

    # The finished, merged file the downloader reports; otherwise the largest complete source file.
    files = [f for f in done if f.exists()] or sorted(
        (f for f in job_dir.glob("source.*") if ".part" not in f.name and not f.name.endswith(".ytdl")),
        key=lambda f: f.stat().st_size, reverse=True)
    if not files:
        raise IngestError("Download finished but no file was produced (private, live or too long?)")
    return files[0], meta


def ingest(source: str, job_dir: Path, on_progress=None) -> tuple[Path, dict]:
    job_dir.mkdir(parents=True, exist_ok=True)
    if is_url(source):
        path, meta = download(source, job_dir, on_progress)
    else:
        src = Path(source)
        if not src.exists():
            raise IngestError(f"File not found: {source}")
        path = job_dir / f"source{src.suffix.lower() or '.mp4'}"
        if src.resolve() != path.resolve():
            shutil.copyfile(src, path)
        meta = {"title": src.stem}
    meta.update(probe(path))
    if meta["duration"] > settings.max_source_minutes * 60:
        raise IngestError(f"Video is longer than {settings.max_source_minutes} minutes")
    if not meta["has_audio"]:
        raise IngestError("Video has no audio track, so there is nothing to transcribe")
    return path, meta
