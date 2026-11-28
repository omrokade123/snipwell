# Snipwell — ScaleReach teardown & 4-day build plan

_Research date: 28 Nov 2026. Sources: every public page on scalereach.ai (home, pricing, 30 `/tools/*` pages, 16 use-case pages, demo gallery + demo clip pages, MCP, alternatives, help centre, changelog, API docs, sign-up page) and the reference files in `Clips/`._

---

## 1. The one job

Every one of their ~50 pages sells the same loop, just with a different keyword on top:

> **Paste a link (or upload) → AI picks the best moments → 9:16 clips with face-tracked crop, word-by-word captions and a hook title → review / tweak → download or schedule.**

Their own numbers prove it: **1,212 of 1,224 source videos came in as a YouTube URL** (12 uploads), **96 % of 7,101 clips were rendered 9:16**, and **6,683 of 6,790 clips used the default "viral clips" mode.** Everything else is SEO surface area around that loop.

## 2. The pipeline as they run it

| Stage (their API status) | What happens | Their numbers |
|---|---|---|
| `downloading` | yt-dlp-style ingest. Public/unlisted only; private, members-only and region-blocked links fail | 11 named sources + direct links; up to 3 h (30 min on free) |
| `transcribing` | Deepgram (named in changelog), word-level timestamps | mean confidence 0.972; English 1,180 videos, Hindi 31, all other languages single digits |
| `analyzing` | LLM reads the **transcript only**. "Detection listens, it does not watch": no visual, killfeed or screen understanding | clip median **42 s**, mean 46.7 s, range 5–180 s |
| render | Speaker-following crop, burned-in captions, AI hook overlay on first 3 s, viral score | 1080p MP4, 9:16 / 1:1 / 16:9 |

**Speed (median job start → clips ready):** under 5 min source = 2.3 min · 5–15 = 2.8 · 15–30 = 3.5 · over 30 = 5.5 min.

**Yield (average clips per video):** under 5 min = 2.9 · 5–15 = 4.3 · 15–30 = 5.4 · 30–60 = 7.5 · over 60 = 18. Average source = 22 min.

### What the output looks like (`Clips/clip2.mp4` is their output)
- 1080×1920. The crop follows the active speaker; on a two-shot it switches to a stacked split.
- **Hook title** pinned at the top for the whole clip: 2 lines, white + cyan accent, heavy uppercase with a glow.
- **Captions** in the lower third: 2–4 word chunks, uppercase, cyan glow, timed word by word.
- `Clips/clip1.mp4` is a richer, editorial style: captions that sit behind or around the subject, screen inserts, picture-in-picture, mixed type. **Use it as our premium look.**

## 3. Complete feature inventory

**Generation modes:** viral clips (default), topic clips, speaker insights, memorable phrases, jokes & memes, product features / showcase, testimonials, trailer, custom prompt ("find the funniest parts").

**Editor ("an editor for clips, not a timeline"):** it covers four jobs: trim the in and out points, fix caption words before they are burned in, change caption style, and fix the crop when tracking picked the wrong person. It also has transcript-based cutting (delete words and the video cuts), drag-to-reposition captions, snap-to-grid, a hook/text/image overlay, undo/redo and keyboard shortcuts.

**Captions:** 100+ languages, templates, custom font/colour/position, animations (bounce, pop, fade, karaoke), word highlight colour, emoji, saved presets.

**Reframe and layout:** auto speaker tracking, multi-speaker, manual override. Backgrounds include blur, mirror, zoom and gradients (Midnight / Ocean / Sunset). Split-screen gameplay comes from a library of **27 loops in 4 categories** (GTA 5, Minecraft ×7, Subway Surfers ×3, ASMR ×5), each up to 90 s.

**Faceless generator:** script, Reddit story or topic → AI narration + gameplay/ASMR background + captions (a Crayo-style feature).

**Output and organisation:** batch export, clip library with filter and favourites, public share links with embed, AI thumbnail per clip, brand kit (logo, colours, fonts, auto-apply), project folders.

**Publishing:** scheduler for YouTube, Instagram, TikTok, Threads, LinkedIn and X, with a calendar and failed-post view. **Their own figures: 103 of 118 posts published; YouTube 61, Instagram 41; TikTok has never completed a publish (app still in TikTok's audit, so only private posts work); X is not live.**

**Platform:** workspaces (1 / 3 / 10), team seats, API keys, REST API, an **MCP server with 15 tools** (clip, status, download, regenerate, schedule…) for Claude, Cursor, n8n, Zapier and others, plus 2FA and passkeys.

**Free browser tools (SEO bait):** YouTube thumbnail downloader, transcript download, headline match-cut generator, highlight-text animation (3 s canvas render in the browser, exports MP4/WebM/MOV/GIF).

**Growth engine:** a no-signup link box on every page; 30 tool pages and 16 industry pages built from one template plus one paragraph of honest stats each; a demo gallery of famous creators' videos already clipped; `llms.txt` and `llms-full.txt` (1.1 MB) plus "ask ChatGPT/Claude about us" buttons; 15 "vs" comparison pages; 40+ directory backlinks; an affiliate programme; time-limited deals ("GTA 6 offer").

**Pricing (billed per source minute):** Free 100 min one-time, watermark, no reframe, 24 h storage · Pro $18/mo ($12.50 annual, $99/yr promo) 400 min · Agency $99/mo ($49 annual) 5,000 min · Enterprise custom.

**Timeline:** launched 1 Jan 2026 → reframe and split-screen in Feb → scheduler and brand kit in Mar. It is a small, fast team; **about 1,200 videos processed in total**, so the market is far from locked up.

## 4. Where they are weak, and how we win

| Their weakness (from their own pages) | Our answer |
|---|---|
| Detection is transcript-only: silent gameplay, visual gags and demos are missed | **Multimodal picking**: transcript + sampled frames (Claude vision) + audio energy and laughter peaks |
| Screen-share, slides and tutorials break the 9:16 crop | **Smart layouts**: detect screen vs face per shot → screen on top, face cam below; or fit with a blurred fill |
| Clips "open mid-sentence", and they say nothing fully solves it | **Cold-open hook**: Claude chooses the punchiest 2–4 s line from inside the clip and moves it to the front, then the clip plays from its natural start |
| Viral score is meaningless (82 % of clips score ≥80; the top performer scored 64) | **Honest ranking**: a spread-out score with a one-line reason; later, learn from real YouTube/IG analytics |
| Crosstalk makes speaker switching indecisive | Speaker diarization drives the crop, not just face size |
| English-first: Hindi is 31 videos, everything else "unproven" | **Global from day 1**: native-script fonts, RTL, Hinglish/code-mixed text, hooks written in the video's language, localized UI and prices |
| TikTok posting broken, X not live | Ship download + YouTube Shorts + Instagram first; **file the TikTok and Meta app reviews on day 1** (they take weeks) |
| Results arrive all at once after 3–5 min | **Stream results**: the first clip shows up while the rest render |
| Free tier is one-time, watermarked, no reframe | A recurring monthly free allowance with reframe included; the watermark is the only limit |

## 5. Who we target

1. **Video podcasters and interview shows** (core): long, dialogue-heavy, 10–25 clips per episode, and they feel the speaker-tracking pain.
2. **Non-English and bilingual creators** (our wedge): India (Hindi, Hinglish, Tamil, Telugu…), LATAM (es/pt), MENA (ar), SEA (id). This is where ScaleReach serves people worst and where they will pay in their own currency.
3. **Educators, coaches, webinar and tutorial makers**: screen-share layouts are their unmet need.
4. **Clipping agencies**: volume, workspaces, brand kits, API/MCP.

Gaming streamers and faceless "Reddit story" channels come later; they need different detection and a footage library.

## 6. Global from day 1 (decisions)
- **Transcription** behind one interface: a cloud provider for speed in production (Deepgram, AssemblyAI or ElevenLabs Scribe, chosen by a bake-off on Hindi/Hinglish, Spanish and Arabic samples), with local faster-whisper for development.
- **Captions** rendered with libass + HarfBuzz + FriBidi (confirmed in our local ffmpeg) and the Noto font family, so Devanagari, Arabic RTL, CJK and Thai shape correctly. Uppercase styling is applied only to scripts that have case.
- **Claude Opus 5.5** writes the hooks and titles in the source language (or a target language the user picks).
- **UI** with `next-intl`: en, hi, es, pt-BR, ar (RTL), id at launch.
- **Payments** through a merchant of record (Paddle, Lemon Squeezy or Dodo) so they handle VAT/GST, UPI, Pix and cards; country-based purchasing-power pricing.
- **Storage** on Cloudflare R2 + CDN with signed URLs; auto-delete sources after N days (GDPR and India's DPDP Act).

## 7. Our style (not a copy)
They use a dark navy page, a Times-style serif headline and a blue button, the same template every AI tool uses. We should look like an **editorial video studio**: warm paper-white base, deep ink text, one loud accent (for example a signal orange or lime) taken from our default caption style, real clips shown in the hero instead of a stock landscape, and the product UI as the main visual. The default caption presets should be **ours**: (1) *Ink*, bold sans with an accent-highlighted active word; (2) *Editorial*, the clip1 look with mixed serif and sans and the subject in front of the text; (3) *Clean*, minimal sentence-case for business and education; (4) *Pop*, bouncy with emoji. Every preset works in every script.

---

## 8. Four-day build plan (AI-assisted, Claude Code doing most of the typing)

### Tech stack at ₹0

Rules: no monthly bills, no egress fees on video, every paid upgrade is a config switch. Only Fireworks usage (paise per video) and a per-sale % cost money before customers pay. Free limits are approximate; check them at signup.

| Layer | Pick | Why | Free limit |
|---|---|---|---|
| Web app | Next.js 15 + TypeScript | One codebase for landing, SEO pages, dashboard; SSR for SEO in every language | OSS |
| UI | Tailwind + shadcn/ui | Our own look fast; logical CSS for RTL | OSS |
| Languages | next-intl + Noto fonts | Localized URLs; every script renders | OSS |
| Hosting | Cloudflare Workers/Pages (OpenNext) | Global edge, commercial use allowed on free plan (Vercel Hobby is non-commercial) | ~100k req/day |
| Video storage | Cloudflare R2 | Zero egress fees for worldwide downloads | 10 GB/month |
| Sign-in / sign-up | Clerk (email + Google) | Ready-made, localized sign-in screens; Supabase trusts Clerk tokens so DB rules know the user | ~10k monthly users |
| DB + realtime + queue | Supabase | Postgres, live progress, and the job queue in one free service | 500 MB DB, pauses after 7 idle days |
| Queue | Postgres table + `SKIP LOCKED` | Workers pull jobs, so they can run behind a home router; no Redis | included |
| Worker (first) | Our own PC | ffmpeg + Python already installed; a home connection is less likely to be blocked by YouTube | free |
| Worker (24/7) | Oracle Cloud Always Free ARM VM | Always-on CPU worker | 4 cores, 24 GB RAM |
| Download / upload | yt-dlp / resumable multipart to R2 via presigned URLs | ~1,800 sites; big files bypass our servers | OSS / R2 |
| Transcription | Groq Whisper large-v3 free tier → local faster-whisper fallback | Fast, ~99 languages, word timestamps | daily audio limits |
| Face tracking / render | MediaPipe + OpenCV / FFmpeg + libass | CPU, any script incl. RTL | OSS |
| Moment picking | Fireworks AI (open models: Llama / Qwen / DeepSeek) behind one interface | Cheap pay-per-token with JSON output; signup credit covers testing; swap models (or move to Claude) by setting | signup credit, then paise per video |
| Payments | Dodo Payments or Paddle (merchant of record) | Global tax handled, UPI + cards, no monthly fee | per-sale % |
| Email / errors / analytics | Resend / Sentry / PostHog | Transactional mail, crash + funnel visibility | free tiers |
| Code + CI | GitHub + Actions | Free private repos and builds | free |

**When the first customers pay**, upgrade in this order: (1) domain ~₹900/yr, (2) Supabase Pro so the DB never pauses, (3) cloud GPU worker on Modal or RunPod, (4) paid transcription to lift daily audio limits, (5) Claude for picking/hooks if it beats Fireworks on our test set, (6) raise minute caps.

**Where ₹0 runs out:** capacity (cap free users at 60 min/month, waitlist when the queue is full) · storage (delete sources after processing, free clips after 7 days) · domain (start on `*.workers.dev`; a .com at ~₹900/yr is the first purchase) · YouTube upload quota (~6 uploads/day free; request a free increase).

**Working method:** one Claude Code session per track (worker / web / editor) running in parallel worktrees, each with a written spec and an "exit test". Merge at the end of every day.

### Day 1 — The engine (paste link → finished MP4s)
- Ingest **both ways**: yt-dlp for links, and resumable multipart upload straight to R2 for files (MP4/MOV/WebM/AVI/MKV, audio-only too); probe; length and size limits. (ScaleReach: 2 GB Free / 4 GB Pro; uploads are only 12 of their 1,224 videos, but they are the fallback for private, members-only and region-blocked videos.)
- Transcribe: word timestamps, language detection, speaker diarization.
- Pick: one model interface (Fireworks now; test 2–3 models on the same 5 videos and keep the best) with structured JSON output: clips with start/end snapped to sentence edges, mode (viral, topic, phrases, jokes, product, custom prompt), hook title, score + reason, cold-open line. Target 30–60 s.
- Reframe: MediaPipe faces + diarization → choose layout per shot (single speaker / stacked split / screen-on-top / fit-with-blur) → smoothed crop path.
- Render: FFmpeg crop + ASS captions (2 presets) + hook title → 1080×1920 MP4 + thumbnail.
- Job API with stages; clips are published one by one as they finish.
- **Exit test:** a 60-minute podcast link and a 1 GB uploaded file each produce 10+ watchable clips on our own PC (speed measured, not promised), and a Hindi video renders Devanagari captions correctly.

### Day 2 — The product (works end to end in the browser)
- Landing page in our style with the no-signup link box and a demo gallery (clip 3–5 permitted videos).
- Clerk sign-in/sign-up (email + Google) linked to Supabase; Supabase schema (workspaces, videos, clips, minute ledger, jobs table as the queue).
- Processing screen: live stages over Supabase Realtime, clips appear as they finish.
- Clip grid (score, duration, title) → clip modal (player, transcript, reason, download, prev/next).
- Library with filter, favourite and batch download.
- i18n framework + en/hi/es; RTL check with ar.
- **Exit test:** a stranger pastes a link on the landing page, signs up and downloads clips with no help.

### Day 3 — The editor + differentiators
- Clip editor: trim handles on a waveform, click-to-edit caption words, 4 caption presets + colour/position, layout switcher (fill / split / screen+face / blur-fit), manual crop drag, toggle for hook title and cold open, aspect ratio 9:16 / 1:1 / 16:9. Re-render on save.
- Brand kit (logo, colours, font) applied to presets.
- Multimodal pass: frame sampling + Claude vision for screen-heavy and silent segments; audio-peak signal.
- **Exit test:** fix a wrong crop and a misspelt name and re-export in under 1 minute.

### Day 4 — Money, distribution, launch
- Minute metering, plans, Dodo Payments or Paddle checkout in test mode with country pricing, watermark + 60 min/month cap on Free, waitlist when the queue is full.
- Public share page per clip; YouTube Shorts direct upload (Google OAuth; unverified apps have limits until review).
- 6 SEO tool pages from one template (captions, reframe, podcast→shorts, YouTube→shorts, Hindi captions, transcript) × 3 locales, `llms.txt`, sitemap.
- Deploy: web app on Cloudflare (free workers.dev subdomain) + R2; our PC as main worker, Oracle Always Free VM as 24/7 worker; Sentry; minutes-per-user cap.
- **Submit for TikTok Content Posting API audit and Meta (Instagram) app review on this day; both take weeks.**
- **Exit test:** a paid upgrade succeeds in a test-mode checkout, and a clip posts to a real YouTube channel.

### Explicitly after day 4
Scheduler calendar for IG/TikTok/LinkedIn/X (blocked on platform reviews), split-screen gameplay library (needs licensed or self-recorded footage), faceless script→video generator, REST API + MCP server, team seats, translated/dubbed captions, a feedback loop from post analytics into the score.

### Risks to plan around
- **YouTube download reliability:** YouTube blocks datacenter IPs. Budget for residential proxies or a fallback to upload, and respect the platform's terms; it is safest to require that users have the rights to the content.
- **Free-tier limits:** cap free usage, queue + waitlist, switch transcription/AI to paid providers by config once revenue starts.
- **Copyright:** the demo gallery should use creators who agreed, or our own videos, not famous creators by default.
- Four days produces a strong MVP, not ScaleReach's 11-month feature set. Scope above is ordered so each day ends with something shippable.
