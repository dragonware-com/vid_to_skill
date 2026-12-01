"""Chinese speech-to-text. Backends: mlx-whisper (Apple GPU) or faster-whisper (CPU)."""
from __future__ import annotations

import json
import platform
from dataclasses import asdict, dataclass
from pathlib import Path

BASE_PROMPT = "以下是普通话的句子，使用简体中文和标点符号。"  # nudges Simplified Chinese + punctuation


def apply_fixes(segments: list["Segment"], fixes: dict[str, str]) -> list["Segment"]:
    """Plain text replacements for systematic mis-hearings (e.g. 指引 -> 止盈)."""
    for seg in segments:
        for old, new in fixes.items():
            seg.text = seg.text.replace(old, new)
    return segments


def make_prompt(terms: list[str]) -> str:
    """Base prompt plus a vocabulary hint so names/jargon are spelled correctly."""
    return BASE_PROMPT + (f"词汇：{'、'.join(terms)}。" if terms else "")

MLX_MODELS = {
    "tiny": "mlx-community/whisper-tiny-mlx",
    "base": "mlx-community/whisper-base-mlx",
    "small": "mlx-community/whisper-small-mlx",
    "medium": "mlx-community/whisper-medium-mlx",
    "large-v3": "mlx-community/whisper-large-v3-mlx",
    "large-v3-turbo": "mlx-community/whisper-large-v3-turbo",
}


@dataclass
class Segment:
    start: float
    end: float
    text: str


def mlx_available() -> bool:
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        return False
    try:
        import mlx_whisper  # noqa: F401
        return True
    except ImportError:
        return False


def _load_audio(video: Path):
    """Decode the audio track to 16 kHz mono float32 using PyAV (no system ffmpeg needed)."""
    import av
    import numpy as np

    chunks = []
    with av.open(str(video)) as container:
        stream = container.streams.audio[0]
        resampler = av.AudioResampler(format="s16", layout="mono", rate=16000)
        bad = 0
        for packet in container.demux(stream):
            try:
                for frame in packet.decode():
                    for f in resampler.resample(frame):
                        chunks.append(f.to_ndarray().reshape(-1))
            except av.error.InvalidDataError:
                bad += 1  # corrupt/partial packet: skip it
        if bad:
            print(f"  skipped {bad} corrupt audio packets", flush=True)
        for f in resampler.resample(None) or []:
            chunks.append(f.to_ndarray().reshape(-1))
    return np.concatenate(chunks).astype(np.float32) / 32768.0


def _transcribe_mlx(video: Path, model_size: str, language: str, prompt: str) -> list[Segment]:
    import mlx_whisper

    repo = MLX_MODELS.get(model_size, model_size)  # allow a full HF repo id too
    print("  loading audio...", flush=True)
    audio = _load_audio(video)
    result = mlx_whisper.transcribe(
        audio,
        path_or_hf_repo=repo,
        language=language,
        initial_prompt=prompt,
        condition_on_previous_text=False,  # avoids repetition loops over long silences
        no_speech_threshold=0.6,
        verbose=None,
    )
    out = []
    for s in result["segments"]:
        text = s["text"].strip()
        if not text or s.get("no_speech_prob", 0) > 0.8:
            continue
        out.append(Segment(s["start"], s["end"], text))
        print(f"  [{s['start']:7.1f}s] {text}", flush=True)
    return out


def _transcribe_faster(video: Path, model_size: str, language: str, prompt: str) -> list[Segment]:
    from faster_whisper import WhisperModel

    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    segments, _ = model.transcribe(str(video), language=language, vad_filter=True,
                                   initial_prompt=prompt)
    out = []
    for s in segments:
        text = s.text.strip()
        if text:
            out.append(Segment(s.start, s.end, text))
            print(f"  [{s.start:7.1f}s] {text}", flush=True)
    return out


def transcribe(video: Path, model_size: str = "medium", cache: Path | None = None,
               language: str = "zh", backend: str = "auto",
               terms: list[str] | None = None) -> list[Segment]:
    if cache and cache.exists():
        return [Segment(**s) for s in json.loads(cache.read_text(encoding="utf-8"))]

    if backend == "auto":
        backend = "mlx" if mlx_available() else "faster-whisper"
    print(f"  backend: {backend}", flush=True)
    fn = _transcribe_mlx if backend == "mlx" else _transcribe_faster
    out = fn(video, model_size, language, make_prompt(terms or []))

    if cache:
        cache.write_text(json.dumps([asdict(s) for s in out], ensure_ascii=False, indent=1),
                         encoding="utf-8")
    return out
