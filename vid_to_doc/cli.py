from __future__ import annotations

import argparse
from pathlib import Path

from .render import align, write_docx, write_markdown, write_pdf
from .slides import extract_slides
from .transcribe import apply_fixes, transcribe


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="vid_to_doc",
                                description="Convert a slide-recording video into a document "
                                            "(slide screenshots + Chinese transcript).")
    p.add_argument("video", type=Path)
    p.add_argument("-o", "--output", type=Path, help="output folder (default: output/<video name>)")
    p.add_argument("--model", default="medium",
                   help="Whisper model: tiny/base/small/medium/large-v3 (default: medium; "
                        "larger = more accurate but slower)")
    p.add_argument("--backend", choices=["auto", "mlx", "faster-whisper"], default="auto",
                   help="mlx = Apple Silicon GPU (fast); faster-whisper = CPU. auto picks mlx if available")
    p.add_argument("--format", choices=["md", "docx", "pdf", "both"], default="both")
    p.add_argument("--min-change", type=float, default=0.02,
                   help="fraction of pixels that must change to count as a new slide (default 0.02; "
                        "raise it if animations create duplicate slides)")
    p.add_argument("--stable-for", type=float, default=1.0,
                   help="seconds the picture must stay still before it is captured (default 1.0)")
    p.add_argument("--sample-every", type=float, default=0.5, help="frame sampling interval, seconds")
    p.add_argument("--crop", default="0,0,0,0",
                   help="top,bottom,left,right fractions to trim from each frame, e.g. 0.13,0.13,0,0 "
                        "to drop black bars / player overlays (default: none)")
    p.add_argument("--start", type=float, default=0.0,
                   help="skip the first N seconds (e.g. recording-software/browser intro); applies to "
                        "slides and transcript")
    p.add_argument("--terms", default="",
                   help="comma-separated names/jargon to help the transcriber spell them correctly, "
                        "e.g. '视野环球财经,CAPM,FOMO'")
    p.add_argument("--fix", action="append", default=[], metavar="OLD=NEW",
                   help="text replacement applied to the transcript (repeatable), for words Whisper "
                        "systematically mishears, e.g. --fix 指引=止盈. Works on a cached transcript too.")
    p.add_argument("--punct", action="store_true",
                   help="restore Chinese punctuation with FunASR's ct-punc model (needs funasr; "
                        "downloads the model on first use). Whisper drops punctuation after the first 30 s.")
    p.add_argument("--title", help="document title (default: video file name)")
    a = p.parse_args(argv)

    if not a.video.is_file():
        p.error(f"video not found: {a.video}")
    out = a.output or Path("output") / a.video.stem
    out.mkdir(parents=True, exist_ok=True)
    title = a.title or a.video.stem

    print("1/3 Detecting slides...")
    slides = extract_slides(a.video, out / "images", a.sample_every, a.min_change, a.stable_for,
                           tuple(float(x) for x in a.crop.split(",")), a.start)
    print(f"    found {len(slides)} slides")

    print(f"2/3 Transcribing (model={a.model}; first run downloads the model)...")
    segments = transcribe(a.video, a.model, cache=out / "transcript.json",
                          backend=a.backend,
                          terms=[t.strip() for t in a.terms.replace("，", ",").split(",") if t.strip()])
    segments = [s for s in segments if s.end > a.start]
    segments = apply_fixes(segments, dict(f.split("=", 1) for f in a.fix))
    if a.punct:
        from .punct import add_punctuation

        print("  adding punctuation...")
        segments = add_punctuation(segments)

    print("3/3 Writing document...")
    buckets = align(slides, segments)
    if a.format in ("md", "both"):
        write_markdown(out / "document.md", title, slides, buckets)
    if a.format in ("pdf", "both"):
        write_pdf(out / "document.pdf", title, slides, buckets)
    if a.format in ("docx", "both"):
        write_docx(out / "document.docx", title, slides, buckets)
    print(f"Done: {out.resolve()}")
    return 0
