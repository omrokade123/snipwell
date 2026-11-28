"""Step 2 — speech to text with word-level timestamps, ~99 languages, auto-detected.

Groq's hosted Whisper is used when GROQ_API_KEY is set (fast, free tier); local faster-whisper
is the fallback, including mid-file when Groq's free quota runs out.
"""
from __future__ import annotations

import json
import logging
import subprocess
from functools import lru_cache
from pathlib import Path

from .config import settings

log = logging.getLogger(__name__)

GROQ_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
CHUNK_SECONDS = 600  # 10-min chunks keep each upload well under Groq's file-size limit


class QuotaExceeded(RuntimeError):
    pass


# ---------------------------------------------------------------- audio helpers
def extract_audio(video: Path, out: Path, start: float | None = None, dur: float | None = None,
                  codec: str = "wav") -> Path:
    cmd = ["ffmpeg", "-v", "error", "-y"]
    if start is not None:
        cmd += ["-ss", f"{start:.3f}"]
    cmd += ["-i", str(video)]
    if dur is not None:
        cmd += ["-t", f"{dur:.3f}"]
    cmd += ["-vn", "-ac", "1", "-ar", "16000"]
    # mp3 at 48 kbps keeps a 10-minute chunk near 3.6 MB, well under Groq's upload limit
    cmd += ["-c:a", "pcm_s16le"] if codec == "wav" else ["-c:a", "libmp3lame", "-b:a", "48k"]
    subprocess.run(cmd + [str(out)], check=True)
    return out


def _group_words(words: list[dict], max_gap: float = 0.8, max_len: float = 12.0) -> list[dict]:
    """Rebuild sentence-ish segments from a flat word list."""
    segs, cur = [], []
    for w in words:
        if cur and (w["start"] - cur[-1]["end"] > max_gap or w["end"] - cur[0]["start"] > max_len
                    or cur[-1]["word"].endswith((".", "?", "!", "।", "؟"))):
            segs.append(cur)
            cur = []
        cur.append(w)
    if cur:
        segs.append(cur)
    return [{"start": s[0]["start"], "end": s[-1]["end"], "text": " ".join(w["word"] for w in s), "words": s}
            for s in segs]


# ---------------------------------------------------------------- Groq
def _groq_chunk(path: Path, language: str | None) -> dict:
    import httpx

    data = {"model": settings.groq_model, "response_format": "verbose_json",
            "timestamp_granularities[]": ["word", "segment"], "temperature": "0"}
    if language:
        data["language"] = language
    with path.open("rb") as f:
        r = httpx.post(GROQ_URL, headers={"Authorization": f"Bearer {settings.groq_api_key}"},
                       data=data, files={"file": (path.name, f, "audio/mpeg")}, timeout=300)
    if r.status_code == 429:
        raise QuotaExceeded(r.text[:300])
    r.raise_for_status()
    return r.json()


def _groq_with_retry(path: Path, language: str | None, attempts: int = 3) -> dict:
    """Network blips on a long upload shouldn't fail an hour-long job."""
    import time

    import httpx

    for i in range(attempts):
        try:
            return _groq_chunk(path, language)
        except QuotaExceeded:
            raise
        except (httpx.HTTPError, OSError) as e:
            log.warning("Groq chunk failed (attempt %d/%d): %s", i + 1, attempts, e)
            time.sleep(3 * (i + 1))
    raise RuntimeError("Groq kept failing")


def _transcribe_groq(video: Path, duration: float, job_dir: Path, language: str | None, on_progress) -> dict:
    words: list[dict] = []
    detected = language
    t = 0.0
    while t < duration:
        dur = min(CHUNK_SECONDS, duration - t)
        chunk = extract_audio(video, job_dir / "chunk.mp3", start=t, dur=dur, codec="mp3")
        try:
            res = _groq_with_retry(chunk, detected)
        except (QuotaExceeded, RuntimeError) as e:
            log.warning("Groq unavailable at %.0fs (%s); finishing locally", t, e)
            rest = _transcribe_local(video, job_dir, detected, None, offset=t)
            words += [w for s in rest["segments"] for w in s["words"]]
            detected = detected or rest["language"]
            break
        finally:
            chunk.unlink(missing_ok=True)
        detected = detected or _lang_code(res.get("language"))
        for w in res.get("words") or []:
            text = (w.get("word") or "").strip()
            if text:
                words.append({"start": round(t + w["start"], 3), "end": round(t + w["end"], 3), "word": text})
        t += dur
        if on_progress:
            on_progress(min(t / duration, 1.0))
    return {"language": detected or "en", "provider": "groq", "segments": _group_words(words)}


_LANG_NAMES = {"english": "en", "hindi": "hi", "spanish": "es", "portuguese": "pt", "arabic": "ar",
               "french": "fr", "german": "de", "indonesian": "id", "japanese": "ja", "korean": "ko",
               "chinese": "zh", "russian": "ru", "turkish": "tr", "italian": "it", "bengali": "bn",
               "tamil": "ta", "telugu": "te", "marathi": "mr", "urdu": "ur", "gujarati": "gu"}


def _lang_code(name: str | None) -> str | None:
    if not name:
        return None
    name = name.lower()
    return name if len(name) <= 3 else _LANG_NAMES.get(name, name[:2])


# ---------------------------------------------------------------- local faster-whisper
@lru_cache(maxsize=1)
def _model():
    from faster_whisper import WhisperModel

    device = settings.whisper_device
    if device == "auto":
        try:
            import ctranslate2
            device = "cuda" if ctranslate2.get_cuda_device_count() > 0 else "cpu"
        except Exception:
            device = "cpu"
    return WhisperModel(settings.whisper_model, device=device,
                        compute_type="float16" if device == "cuda" else "int8")


def _transcribe_local(video: Path, job_dir: Path, language: str | None, on_progress, offset: float = 0.0) -> dict:
    audio = extract_audio(video, job_dir / "audio.wav", start=offset or None)
    # Decode the 16 kHz mono WAV ourselves: avoids faster-whisper's PyAV path, which breaks on newer PyAV.
    import wave

    import numpy as np

    with wave.open(str(audio), "rb") as wf:
        pcm = np.frombuffer(wf.readframes(wf.getnframes()), np.int16).astype(np.float32) / 32768.0
    segments_iter, info = _model().transcribe(
        pcm, language=language, word_timestamps=True, vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 400}, beam_size=5, condition_on_previous_text=False)
    words = []
    for seg in segments_iter:
        for w in seg.words or []:
            if w.word.strip():
                words.append({"start": round(offset + w.start, 3), "end": round(offset + w.end, 3), "word": w.word.strip()})
        if on_progress and info.duration:
            on_progress(min(seg.end / info.duration, 1.0))
    audio.unlink(missing_ok=True)
    return {"language": info.language, "provider": "local", "segments": _group_words(words)}


# ---------------------------------------------------------------- entry point
def transcribe(video: Path, duration: float, job_dir: Path, language: str | None = None, on_progress=None) -> dict:
    cache = job_dir / "transcript.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    provider = settings.transcribe_provider
    if provider == "auto":
        provider = "groq" if settings.groq_api_key else "local"
    if provider == "groq":
        result = _transcribe_groq(video, duration, job_dir, language, on_progress)
    else:
        result = _transcribe_local(video, job_dir, language, on_progress)
    result["duration"] = duration
    if result["language"] == "hi":  # Snipwell captions Hindi as Hinglish (Roman letters)
        from .romanize import romanize

        romanize(result)
    cache.write_text(json.dumps(result, ensure_ascii=False), encoding="utf-8")
    return result


def all_words(transcript: dict) -> list[dict]:
    return [w for s in transcript["segments"] for w in s["words"]]
