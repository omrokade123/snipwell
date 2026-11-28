"""Runtime configuration, read from environment variables / worker/.env (see .env.example)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()


def _env(name: str, default: str = "") -> str:
    return os.getenv(name, default).strip()


@dataclass(frozen=True)
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(_env("SNIPWELL_DATA_DIR", str(ROOT / "data"))).resolve())
    models_dir: Path = field(default_factory=lambda: (ROOT / "models").resolve())

    # Transcription: "auto" = Groq when a key is set, local faster-whisper otherwise.
    transcribe_provider: str = _env("SNIPWELL_TRANSCRIBE", "auto")  # auto | groq | local
    groq_api_key: str = _env("GROQ_API_KEY")
    groq_model: str = _env("GROQ_WHISPER_MODEL", "whisper-large-v3-turbo")
    whisper_model: str = _env("SNIPWELL_WHISPER_MODEL", "small")  # local fallback
    whisper_device: str = _env("SNIPWELL_WHISPER_DEVICE", "auto")

    # Moment picking: Fireworks (OpenAI-compatible). Without a key a simple offline picker is used.
    fireworks_api_key: str = _env("FIREWORKS_API_KEY")
    fireworks_model: str = _env("FIREWORKS_MODEL", "accounts/fireworks/models/glm-5p3-flash")

    # Only the website knows this; requests that create or list jobs must carry it.
    worker_api_key: str = _env("WORKER_API_KEY")

    max_source_minutes: int = int(_env("SNIPWELL_MAX_SOURCE_MINUTES", "240"))
    max_upload_mb: int = int(_env("SNIPWELL_MAX_UPLOAD_MB", "4096"))
    out_width: int = 1080
    out_height: int = 1920
    fps: int = 30


settings = Settings()
settings.data_dir.mkdir(parents=True, exist_ok=True)
