"""Command line:  python -m snipwell.cli run <link-or-file> [options]   |   python -m snipwell.cli models"""
from __future__ import annotations

import argparse
import logging
import sys

from . import pipeline
from .config import settings


def _models() -> None:
    import httpx

    if not settings.fireworks_api_key:
        sys.exit("Set FIREWORKS_API_KEY in apps/worker/.env first.")
    r = httpx.get("https://api.fireworks.ai/inference/v1/models",
                  headers={"Authorization": f"Bearer {settings.fireworks_api_key}"}, timeout=30)
    r.raise_for_status()
    for m in sorted(x["id"] for x in r.json().get("data", [])):
        print(m)


def main() -> None:
    ap = argparse.ArgumentParser(prog="snipwell")
    sub = ap.add_subparsers(dest="cmd", required=True)
    run = sub.add_parser("run", help="clip a video link or local file")
    run.add_argument("source")
    run.add_argument("--mode", default="viral", choices=["viral", "topic", "phrases", "jokes", "product", "custom"])
    run.add_argument("--prompt", help='e.g. "find every moment about pricing" (implies --mode custom)')
    run.add_argument("--max-clips", type=int)
    run.add_argument("--no-cold-open", action="store_true")
    run.add_argument("--preset", default="ink", choices=["ink", "clean"])
    sub.add_parser("models", help="list Fireworks models available to your key")
    feat = sub.add_parser("feature", help="show a finished job in the landing page gallery")
    feat.add_argument("job_id")
    feat.add_argument("--remove", action="store_true")
    feat.add_argument("--top", type=int, default=8, help="show only the N best clips (default 8)")
    ttl = sub.add_parser("title", help="set the title a video shows in the gallery")
    ttl.add_argument("job_id")
    ttl.add_argument("title")
    args = ap.parse_args()
    if args.cmd == "title":
        pipeline.set_title(args.job_id, args.title)
        print("Title set")
        return
    if args.cmd == "feature":
        print("Showcase:", pipeline.feature(args.job_id, not args.remove, args.top))
        return

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", datefmt="%H:%M:%S")
    if args.cmd == "models":
        return _models()

    mode = "custom" if args.prompt and args.mode == "viral" else args.mode
    job = pipeline.create(args.source, mode, args.prompt, args.max_clips, not args.no_cold_open, args.preset)
    job = pipeline.run(job["id"])
    d = pipeline.job_dir(job["id"])
    if job["stage"] == "failed":
        sys.exit(f"Failed: {job['error']}")
    print(f"\n{len(job['clips'])} clips  ({job['meta'].get('language')}, {job['meta'].get('duration', 0) / 60:.1f} min source)")
    for c in job["clips"]:
        print(f"  {c['score']:>3}  {c['duration']:>5.1f}s  {c['title']:<45}  {','.join(c['layouts'])}")
    print(f"\nOutput: {d / 'clips'}")


if __name__ == "__main__":
    main()
