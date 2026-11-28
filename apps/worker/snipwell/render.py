"""Step 5 — render one clip: cut ranges, apply per-segment 9:16 layouts, burn captions + title."""
from __future__ import annotations

import subprocess
from pathlib import Path

from . import captions
from .config import settings

OW, OH = settings.out_width, settings.out_height


def _even(v: float) -> int:
    return max(2, int(round(v / 2)) * 2)


def _crop_box(W: int, H: int, aspect: float, cx: float, cy: float, height_frac: float = 1.0):
    """Crop of given aspect (w/h) centred on (cx, cy), clamped inside the frame."""
    ch = H * height_frac
    cw = ch * aspect
    if cw > W:
        cw, ch = W, W / aspect
    cw, ch = _even(cw), _even(ch)
    x = min(max(cx * W - cw / 2, 0), W - cw)
    y = min(max(cy * H - ch / 2, 0), H - ch)
    return cw, ch, int(x), int(y)


def _layout_filter(src: str, out: str, seg: dict, W: int, H: int, uid: str) -> str:
    lay = seg["layout"]
    norm = f"setsar=1,fps={settings.fps},format=yuv420p"
    if lay == "crop":
        cw, ch, x, y = _crop_box(W, H, OW / OH, seg["x"], min(max(seg["y"], 0.35), 0.65))
        return f"[{src}]crop={cw}:{ch}:{x}:{y},scale={OW}:{OH},{norm}[{out}]"
    if lay == "split":
        half = OH // 2
        boxes = [_crop_box(W, H, OW / half, seg[k], seg[ky], 0.9) for k, ky in (("x", "y"), ("x2", "y2"))]
        (aw, ah, ax, ay), (bw, bh, bx, by) = boxes
        return (f"[{src}]split=2[{uid}a][{uid}b];"
                f"[{uid}a]crop={aw}:{ah}:{ax}:{ay},scale={OW}:{half}[{uid}ta];"
                f"[{uid}b]crop={bw}:{bh}:{bx}:{by},scale={OW}:{half}[{uid}tb];"
                f"[{uid}ta][{uid}tb]vstack,{norm}[{out}]")
    bg = (f"[{uid}bg]scale={OW}:{OH}:force_original_aspect_ratio=increase,crop={OW}:{OH},"
          f"boxblur=30:4,eq=brightness=-0.12[{uid}blur];")
    if lay == "screen":
        screen_h = _even(OW * H / W)
        face_top = 260 + screen_h
        face_h = OH - face_top
        side = min(W, H, max(seg.get("fw", 0.08) * W * 3.2, H * 0.35))
        fw_, fh_, fx, fy = _crop_box(W, H, OW / face_h, seg["x"], seg["y"], side / H)
        return (f"[{src}]split=3[{uid}bg][{uid}s][{uid}f];" + bg +
                f"[{uid}s]scale={OW}:{screen_h}[{uid}sc];"
                f"[{uid}f]crop={fw_}:{fh_}:{fx}:{fy},scale={OW}:{face_h}[{uid}fc];"
                f"[{uid}blur][{uid}sc]overlay=0:260[{uid}o1];"
                f"[{uid}o1][{uid}fc]overlay=0:{face_top},{norm}[{out}]")
    # fit
    return (f"[{src}]split=2[{uid}bg][{uid}fg];" + bg +
            f"[{uid}fg]scale={OW}:-2[{uid}sc];"
            f"[{uid}blur][{uid}sc]overlay=0:(H-h)/2,{norm}[{out}]")


def render_clip(video: Path, W: int, H: int, ranges: list[tuple[float, float]], layouts: list[dict],
                words: list[dict], title: tuple[str, str] | None, out_dir: Path, preset: str = "ink") -> dict:
    """ranges: source (start, end) pieces played in order (e.g. cold open, then the clip).
    layouts: layout segments in source time covering every range. words: source-time words."""
    out_dir.mkdir(parents=True, exist_ok=True)
    inputs: list[str] = []
    filters: list[str] = []
    vlabels: list[str] = []
    out_words: list[dict] = []
    out_layouts: list[dict] = []
    offset = 0.0

    for k, (rs, re_) in enumerate(ranges):
        inputs += ["-ss", f"{rs:.3f}", "-t", f"{re_ - rs:.3f}", "-i", str(video)]
        segs = [s for s in layouts if s["t1"] > rs and s["t0"] < re_]
        if not segs:
            segs = [{"t0": rs, "t1": re_, "layout": "fit"}]
        filters.append(f"[{k}:v]split={len(segs)}" + "".join(f"[r{k}s{i}]" for i in range(len(segs))) if len(segs) > 1
                       else f"[{k}:v]null[r{k}s0]")
        for i, s in enumerate(segs):
            a, b = max(s["t0"], rs) - rs, min(s["t1"], re_) - rs
            filters.append(f"[r{k}s{i}]trim=start={a:.3f}:end={b:.3f},setpts=PTS-STARTPTS[r{k}t{i}]")
            filters.append(_layout_filter(f"r{k}t{i}", f"v{k}_{i}", s, W, H, f"u{k}_{i}"))
            vlabels.append(f"[v{k}_{i}]")
            out_layouts.append({**s, "t0": offset + a, "t1": offset + b})
        for w in words:
            if rs <= w["start"] < re_:
                out_words.append({**w, "start": w["start"] - rs + offset, "end": min(w["end"], re_) - rs + offset})
        offset += re_ - rs

    n = len(ranges)
    filters.append("".join(vlabels) + f"concat=n={len(vlabels)}:v=1:a=0[vcat]")
    filters.append("".join(f"[{k}:a]" for k in range(n)) + f"concat=n={n}:v=0:a=1[aout]")
    filters.append("[vcat]ass=captions.ass[vout]")

    (out_dir / "captions.ass").write_text(
        captions.build_ass(out_words, out_layouts, offset, title, preset), encoding="utf-8")
    (out_dir / "filter.txt").write_text(";\n".join(filters), encoding="utf-8")

    cmd = ["ffmpeg", "-v", "error", "-y", *inputs, "-/filter_complex", "filter.txt",
           "-map", "[vout]", "-map", "[aout]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
           "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", "clip.mp4"]
    proc = subprocess.run(cmd, cwd=out_dir, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {proc.stderr[-1500:]}")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{min(1.0, offset / 2):.2f}", "-i", "clip.mp4",
                    "-frames:v", "1", "-vf", "scale=540:-2", "thumb.jpg"], cwd=out_dir, check=True)
    return {"file": "clip.mp4", "thumb": "thumb.jpg", "duration": round(offset, 2), "layouts": out_layouts}
