from __future__ import annotations

import re

from .transcribe import Segment

_EXISTING = re.compile(r"[，。？！、；：,?!]")
_MARKS = "，。？！、；：,?!."
_FULLWIDTH = {".": "。", ",": "，", "?": "？", "!": "！"}
CHUNK_CHARS = 800


def _load_model():
    from funasr import AutoModel

    return AutoModel(model="ct-punc-c", disable_update=True)


def _punctuate_chunk(model, segs: list[Segment]) -> None:
    # Non-space characters of the chunk: (segment index, text offset after the char, char).
    flat: list[tuple[int, int, str]] = []
    for si, seg in enumerate(segs):
        seg.text = _EXISTING.sub("", seg.text)
        for pos, ch in enumerate(seg.text):
            if not ch.isspace():
                flat.append((si, pos + 1, ch))
    if not flat:
        return
    out = model.generate(input=" ".join(s.text.strip() for s in segs))[0]["text"]

    inserts: dict[tuple[int, int], str] = {}
    i = 0
    for ch in out:
        if ch.isspace():
            continue
        if i < len(flat) and ch == flat[i][2]:
            i += 1  # an original character (including a decimal point)
        elif ch in _MARKS and i > 0:
            key = flat[i - 1][:2]
            inserts[key] = inserts.get(key, "") + _FULLWIDTH.get(ch, ch)
        elif ch not in _MARKS and ch not in "…—":
            i += 1  # the model normalised a character; stay aligned

    for si, seg in enumerate(segs):
        marks = sorted((pos, p) for (sj, pos), p in inserts.items() if sj == si)
        parts, last = [], 0
        for pos, p in marks:
            parts.append(seg.text[last:pos] + p)
            last = pos
        parts.append(seg.text[last:])
        seg.text = "".join(parts)


def add_punctuation(segments: list[Segment]) -> list[Segment]:
    """Restore Chinese punctuation with FunASR's ct-punc-c model (CPU)."""
    model = _load_model()
    chunk: list[Segment] = []
    n = 0
    for seg in segments:
        chunk.append(seg)
        n += len(seg.text)
        if n >= CHUNK_CHARS:
            _punctuate_chunk(model, chunk)
            chunk, n = [], 0
    if chunk:
        _punctuate_chunk(model, chunk)
    return segments
