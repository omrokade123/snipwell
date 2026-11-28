"""Step 4 — decide how each moment of a clip is framed in 9:16.

For every sampled frame we find faces (MediaPipe Face Landmarker) and how much each mouth is
moving (jawOpen blendshape). From that, per shot, we choose a layout:

  crop    one subject (or the active speaker) filling the vertical frame
  split   two people talking in turn, stacked top / bottom
  screen  screen-share or slides with a small webcam face: screen on top, face below
  fit     nobody to follow: whole frame over a blurred copy of itself

The result is a list of layout segments in source-time seconds that render.py turns into FFmpeg.
"""
from __future__ import annotations

import logging
import subprocess
from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np

from .config import settings

log = logging.getLogger(__name__)

SAMPLE_FPS = 5
SAMPLE_W = 480
MIN_SEG = 1.0        # seconds; shorter layout changes are merged away
SPEAKER_HOLD = 1.2   # seconds the active speaker must hold before we switch to them


@dataclass
class Face:
    cx: float  # normalized centre
    cy: float
    w: float   # normalized width
    jaw: float


@dataclass
class Sample:
    t: float
    faces: list[Face]
    hist: np.ndarray
    thumb: np.ndarray  # 64x36 grayscale, for cut detection on dark footage
    persons: list = field(default_factory=list)  # (cx, w) of whole people, when no face was found


@dataclass
class Segment:
    t0: float
    t1: float
    layout: str  # crop | split | screen | fit
    x: float = 0.5
    y: float = 0.45
    x2: float = 0.5
    y2: float = 0.45
    fw: float = 0.1
    extra: dict = field(default_factory=dict)

    def as_dict(self) -> dict:
        return {k: (round(v, 3) if isinstance(v, float) else v) for k, v in self.__dict__.items()}


# ---------------------------------------------------------------- sampling
@lru_cache(maxsize=1)
def _landmarker():
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions
    from mediapipe.tasks.python.vision import FaceLandmarker, FaceLandmarkerOptions, RunningMode

    opts = FaceLandmarkerOptions(
        base_options=BaseOptions(model_asset_path=str(settings.models_dir / "face_landmarker.task")),
        running_mode=RunningMode.IMAGE, num_faces=4, output_face_blendshapes=True,
        min_face_detection_confidence=0.5, min_face_presence_confidence=0.5)
    return FaceLandmarker.create_from_options(opts), mp


def _frames(video: str, start: float, dur: float, src_w: int, src_h: int):
    h = int(round(SAMPLE_W * src_h / src_w / 2) * 2)
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", video,
           "-vf", f"fps={SAMPLE_FPS},scale={SAMPLE_W}:{h}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    size = SAMPLE_W * h * 3
    i = 0
    try:
        while True:
            buf = proc.stdout.read(size)
            if len(buf) < size:
                break
            yield start + i / SAMPLE_FPS, np.frombuffer(buf, np.uint8).reshape(h, SAMPLE_W, 3)
            i += 1
    finally:
        proc.stdout.close()
        proc.wait()


@lru_cache(maxsize=1)
def _people():
    from mediapipe.tasks.python import BaseOptions
    from mediapipe.tasks.python.vision import ObjectDetector, ObjectDetectorOptions, RunningMode

    opts = ObjectDetectorOptions(
        base_options=BaseOptions(model_asset_path=str(settings.models_dir / "efficientdet_lite0.tflite")),
        running_mode=RunningMode.IMAGE, category_allowlist=["person"], score_threshold=0.35, max_results=4)
    return ObjectDetector.create_from_options(opts)


def _find_people(rgb: np.ndarray) -> list[tuple[float, float]]:
    """Whole-person boxes for wide shots (stage talks) where faces are too small for the face model."""
    _, mp = _landmarker()
    res = _people().detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb)))
    W = rgb.shape[1]
    return [((d.bounding_box.origin_x + d.bounding_box.width / 2) / W, d.bounding_box.width / W) for d in res.detections]


def sample(video: str, start: float, end: float, src_w: int, src_h: int) -> list[Sample]:
    import cv2

    lm, mp = _landmarker()
    out = []
    for i, (t, rgb) in enumerate(_frames(video, start, end - start, src_w, src_h)):
        res = lm.detect(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb)))
        faces = []
        for i, pts in enumerate(res.face_landmarks or []):
            xs = [p.x for p in pts]
            ys = [p.y for p in pts]
            jaw = 0.0
            if res.face_blendshapes:
                jaw = next((b.score for b in res.face_blendshapes[i] if b.category_name == "jawOpen"), 0.0)
            faces.append(Face(cx=(min(xs) + max(xs)) / 2, cy=(min(ys) + max(ys)) / 2, w=max(xs) - min(xs), jaw=jaw))
        hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
        hist = cv2.calcHist([hsv], [0, 1], None, [16, 16], [0, 180, 0, 256])
        cv2.normalize(hist, hist)
        thumb = cv2.resize(cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY), (64, 36), interpolation=cv2.INTER_AREA)
        persons = _find_people(rgb) if not faces and i % SAMPLE_FPS == 0 else []  # ~1 check per second
        out.append(Sample(t=t, faces=faces, hist=hist, thumb=thumb.astype(np.int16), persons=persons))
    return out


# ---------------------------------------------------------------- analysis
def _shots(samples: list[Sample]) -> list[list[Sample]]:
    import cv2

    # A cut changes the colour mix or the picture layout far more than normal motion does.
    # Dark sets barely move the histogram, so also compare against this video's own typical motion.
    diffs = [float(np.abs(a.thumb - b.thumb).mean()) for a, b in zip(samples, samples[1:])]
    cut_at = max(5.0, 3.5 * float(np.median(diffs))) if diffs else 1e9
    shots, cur = [], []
    for k, s in enumerate(samples):
        if cur and (cv2.compareHist(cur[-1].hist, s.hist, cv2.HISTCMP_CORREL) < 0.55 or diffs[k - 1] > cut_at):
            shots.append(cur)
            cur = []
        cur.append(s)
    if cur:
        shots.append(cur)
    return shots


def _tracks(shot: list[Sample]) -> list[list[tuple[int, Face]]]:
    """Greedy left/right tracking: faces in a locked-off shot barely move horizontally."""
    tracks: list[list[tuple[int, Face]]] = []
    for i, s in enumerate(shot):
        for f in s.faces:
            best = min(tracks, key=lambda tr: abs(tr[-1][1].cx - f.cx), default=None)
            if best is not None and abs(best[-1][1].cx - f.cx) < 0.12 and best[-1][0] != i:
                best.append((i, f))
            else:
                tracks.append([(i, f)])
    return sorted([t for t in tracks if len(t) >= max(2, 0.4 * len(shot))], key=lambda t: -np.mean([f.w for _, f in t]))


def _activity(track: list[tuple[int, Face]], n: int) -> np.ndarray:
    """Per-sample mouth activity: rolling std of jawOpen over ~1.6 s."""
    jaw = np.full(n, np.nan)
    for i, f in track:
        jaw[i] = f.jaw
    act = np.zeros(n)
    half = int(0.8 * SAMPLE_FPS)
    for i in range(n):
        win = jaw[max(0, i - half): i + half + 1]
        win = win[~np.isnan(win)]
        act[i] = win.std() if len(win) >= 3 else 0.0
    return act


def _median(track, key):
    return float(np.median([getattr(f, key) for _, f in track]))


def _shot_segments(shot: list[Sample], crop_wn: float, t_end: float) -> list[Segment]:
    t0 = shot[0].t
    t1 = t_end
    tracks = _tracks(shot)
    if not tracks:
        # No readable face (wide stage shot): follow the person if we can see one, else show the whole frame.
        checked = [s for i, s in enumerate(shot) if i % SAMPLE_FPS == 0]
        seen = [max(s.persons, key=lambda p: p[1]) for s in checked if s.persons]
        if checked and len(seen) >= 0.4 * len(checked):
            return [Segment(t0, t1, "crop", x=float(np.median([p[0] for p in seen])), y=0.5)]
        return [Segment(t0, t1, "fit")]

    main = tracks[0]
    # Small face, no other subject: webcam over a screen share / slides.
    if len(tracks) == 1 and _median(main, "w") < 0.09:
        return [Segment(t0, t1, "screen", x=_median(main, "cx"), y=_median(main, "cy"), fw=_median(main, "w"))]

    if len(tracks) == 1:
        return [Segment(t0, t1, "crop", x=_median(main, "cx"), y=_median(main, "cy"), fw=_median(main, "w"))]

    a, b = sorted(tracks[:2], key=lambda tr: _median(tr, "cx"))
    ax, bx = _median(a, "cx"), _median(b, "cx")
    if bx - ax < crop_wn * 0.7:  # both fit in one vertical crop
        return [Segment(t0, t1, "crop", x=(ax + bx) / 2, y=(_median(a, "cy") + _median(b, "cy")) / 2)]

    n = len(shot)
    act_a, act_b = _activity(a, n), _activity(b, n)
    who = []
    for i in range(n):
        hi, lo = max(act_a[i], act_b[i]), min(act_a[i], act_b[i])
        who.append(("a" if act_a[i] >= act_b[i] else "b") if hi > 0.02 and hi > 1.5 * lo else None)

    # Hold-based switching so the camera doesn't flicker between speakers.
    hold = int(SPEAKER_HOLD * SAMPLE_FPS)
    state, run_start, segs = None, 0, []
    i = 0
    while i < n:
        cand = who[i]
        if cand != state:
            window = who[i:i + hold]
            if cand is None or window.count(cand) >= 0.7 * len(window):
                if i > run_start:
                    segs.append((run_start, i, state))
                state, run_start = cand, i
        i += 1
    segs.append((run_start, n, state))

    out = []
    for s_i, e_i, st in segs:
        ts = shot[s_i].t
        te = shot[e_i].t if e_i < n else t1
        if st == "a":
            out.append(Segment(ts, te, "crop", x=ax, y=_median(a, "cy"), fw=_median(a, "w")))
        elif st == "b":
            out.append(Segment(ts, te, "crop", x=bx, y=_median(b, "cy"), fw=_median(b, "w")))
        else:  # nobody clearly talking, or crosstalk: show both
            out.append(Segment(ts, te, "split", x=ax, y=_median(a, "cy"), x2=bx, y2=_median(b, "cy")))
    return out


def _merge(segs: list[Segment]) -> list[Segment]:
    out: list[Segment] = []
    for s in segs:
        if out and out[-1].layout == s.layout and abs(out[-1].x - s.x) < 0.04 and abs(out[-1].x2 - s.x2) < 0.04:
            out[-1].t1 = s.t1
        elif out and s.t1 - s.t0 < MIN_SEG:
            out[-1].t1 = s.t1
        else:
            out.append(s)
    if len(out) > 1 and out[0].t1 - out[0].t0 < MIN_SEG:
        out[1].t0 = out[0].t0
        out.pop(0)
    return out


def plan(video: str, start: float, end: float, src_w: int, src_h: int) -> list[dict]:
    """Layout segments covering [start, end] in source seconds."""
    if src_w / src_h <= 0.6:  # already vertical: just fill the frame
        return [Segment(start, end, "crop").as_dict()]
    crop_wn = min(1.0, (src_h * 9 / 16) / src_w)
    samples = sample(video, start, end, src_w, src_h)
    if not samples:
        return [Segment(start, end, "fit").as_dict()]
    shots = _shots(samples)
    segs: list[Segment] = []
    for k, shot in enumerate(shots):
        t_end = shots[k + 1][0].t if k + 1 < len(shots) else end
        segs += _shot_segments(shot, crop_wn, t_end)
    segs[0].t0 = start
    segs[-1].t1 = end
    return [s.as_dict() for s in _merge(segs)]
