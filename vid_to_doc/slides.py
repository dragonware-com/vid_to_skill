"""Detect distinct slides in a screen recording and save a screenshot of each."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np


@dataclass
class Slide:
    index: int          # 1-based
    start: float        # seconds, when the slide first appeared
    end: float          # seconds, filled in once the next slide appears
    image: Path         # saved screenshot


def _thumb(frame: np.ndarray) -> np.ndarray:
    small = cv2.resize(frame, (320, int(frame.shape[0] * 320 / frame.shape[1])))
    return cv2.GaussianBlur(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY), (3, 3), 0)


def _diff(a: np.ndarray, b: np.ndarray) -> float:
    """Fraction of pixels that changed noticeably between two thumbnails."""
    return float((cv2.absdiff(a, b) > 30).mean())


def extract_slides(
    video: Path,
    out_dir: Path,
    sample_every: float = 0.5,
    min_change: float = 0.02,
    stable_for: float = 1.0,
    crop: tuple[float, float, float, float] = (0, 0, 0, 0),
    start: float = 0.0,
) -> list[Slide]:
    """Walk the video and save one screenshot per distinct slide.

    A new slide is recorded when the picture differs from the previous slide by
    more than `min_change` (fraction of pixels) and then stays still for
    `stable_for` seconds, so mid-transition frames and cursor movement are ignored.
    `start` skips the first N seconds (e.g. recording-software or browser intro).
    `crop` = (top, bottom, left, right) fractions trimmed from every frame, used to
    cut black bars and player overlays (titles, controls) out of detection and output.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise RuntimeError(f"Cannot open video: {video}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    duration = total / fps if total > 0 else 0.0
    step = max(1, round(sample_every * fps))
    need_stable = max(1, round(stable_for / sample_every))

    slides: list[Slide] = []
    ref: np.ndarray | None = None        # thumbnail of last accepted slide
    prev: np.ndarray | None = None       # thumbnail of previous sample
    pending_start = 0.0                  # time the pending change began
    pending_frame: np.ndarray | None = None
    stable = 0
    pending = False

    def cut(frame: np.ndarray) -> np.ndarray:
        h, w = frame.shape[:2]
        t, b, l, r = crop
        return frame[int(h * t):h - int(h * b), int(w * l):w - int(w * r)]

    def save(frame: np.ndarray, start: float) -> None:
        nonlocal ref
        idx = len(slides) + 1
        path = out_dir / f"slide_{idx:03d}.jpg"
        cv2.imwrite(str(path), frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
        if slides:
            slides[-1].end = start
        slides.append(Slide(idx, start, duration or start, path))
        ref = _thumb(frame)

    n = int(start * fps)
    if n:
        cap.set(cv2.CAP_PROP_POS_FRAMES, n)
    while True:
        if not cap.grab():
            break
        if (n - int(start * fps)) % step == 0:
            ok, frame = cap.retrieve()
            if not ok:
                break
            t = n / fps
            frame = cut(frame)
            th = _thumb(frame)
            if ref is None:
                save(frame, t)
            elif pending:
                if prev is not None and _diff(th, prev) < min_change / 2:
                    stable += 1
                else:
                    stable = 0
                    pending_start, pending_frame = t, frame
                if stable >= need_stable:
                    if _diff(th, ref) > min_change:
                        save(pending_frame, pending_start)
                    pending = False
            elif _diff(th, ref) > min_change:
                pending, stable = True, 0
                pending_start, pending_frame = t, frame
            prev = th
        n += 1
    cap.release()

    if pending and pending_frame is not None and ref is not None and _diff(prev, ref) > min_change:
        save(pending_frame, pending_start)
    if slides:
        slides[-1].end = duration or slides[-1].start
    return slides
