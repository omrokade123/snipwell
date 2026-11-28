# Snipwell

Paste a link or upload a long video → get captioned, speaker-tracked 9:16 clips for Shorts, Reels and TikTok. Global from day 1.

## Layout

```
Snipwell-clipper/
├── apps/
│   ├── worker/      Python clipping engine (ingest → transcribe → pick → reframe → render)
│   └── web/         Next.js app: landing, dashboard, editor (Day 2)
└── public/
    ├── docs/        Research and the build plan (RESEARCH_AND_PLAN.md)
    └── Clips/       Reference screenshots and sample output clips from ScaleReach
```

## Stack (₹0 until paying customers)

Next.js + Tailwind + shadcn/ui + next-intl · Clerk (sign-in/sign-up) · Supabase (Postgres, Realtime, job queue) · Cloudflare (hosting + R2 storage) · Python worker with yt-dlp, Groq Whisper / faster-whisper, Fireworks AI, MediaPipe, FFmpeg. Full reasoning in `public/docs/RESEARCH_AND_PLAN.md`.

## Run the worker (Day 1)

```powershell
cd apps\worker
copy .env.example .env      # add GROQ_API_KEY and FIREWORKS_API_KEY
.\.venv\Scripts\python -m snipwell.cli run "https://www.youtube.com/watch?v=..."
.\.venv\Scripts\python -m snipwell.cli run "C:\path\to\video.mp4"
```

Requires Python 3.12+ and FFmpeg (with libass) on PATH.
