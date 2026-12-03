"""Align transcript to slides and write Markdown / Word documents."""
from __future__ import annotations

import os
from pathlib import Path

from .slides import Slide
from .transcribe import Segment


def align(slides: list[Slide], segments: list[Segment]) -> list[list[Segment]]:
    """Assign each transcript segment to the slide on screen at its midpoint."""
    buckets: list[list[Segment]] = [[] for _ in slides]
    for seg in segments:
        mid = (seg.start + seg.end) / 2
        k = 0
        for i, sl in enumerate(slides):
            if sl.start <= mid:
                k = i
        buckets[k].append(seg)
    return buckets


def _join(segs: list[Segment]) -> str:
    # Chinese text needs no spaces between segments; keep a space if both sides are ASCII.
    text = ""
    for s in segs:
        if text and text[-1].isascii() and s.text[0].isascii():
            text += " "
        text += s.text
    return text


def _ts(sec: float) -> str:
    sec = int(sec)
    return f"{sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def write_markdown(path: Path, title: str, slides: list[Slide], buckets: list[list[Segment]]) -> None:
    lines = [f"# {title}", ""]
    for sl, segs in zip(slides, buckets):
        rel = Path(os.path.relpath(sl.image, path.parent)).as_posix()
        lines += [f"## 第 {sl.index} 页（{_ts(sl.start)}）", "", f"![第{sl.index}页]({rel})", "",
                  _join(segs) or "（本页无讲解）", ""]
    path.write_text("\n".join(lines), encoding="utf-8")


def write_docx(path: Path, title: str, slides: list[Slide], buckets: list[list[Segment]]) -> None:
    from docx import Document
    from docx.oxml.ns import qn
    from docx.shared import Inches

    doc = Document()
    for style in ("Normal", "Heading 1", "Heading 2"):
        st = doc.styles[style]
        st.font.name = st.font.name or "Calibri"  # ensures rPr/rFonts exist
        st.element.rPr.rFonts.set(qn("w:eastAsia"), "PingFang SC")  # CJK font
    doc.add_heading(title, level=1)
    for sl, segs in zip(slides, buckets):
        doc.add_heading(f"第 {sl.index} 页（{_ts(sl.start)}）", level=2)
        doc.add_picture(str(sl.image), width=Inches(6))
        doc.add_paragraph(_join(segs) or "（本页无讲解）")
    doc.save(path)


_CJK_FONTS = [
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",   # macOS, TrueType with CJK
    "/Library/Fonts/Arial Unicode.ttf",
]


def write_pdf(path: Path, title: str, slides: list[Slide], buckets: list[list[Segment]],
              font: str | None = None) -> None:
    from fpdf import FPDF

    font_path = font or next((f for f in _CJK_FONTS if Path(f).exists()), None)
    if not font_path:
        raise RuntimeError("No CJK TrueType font found; pass one with --font path/to/font.ttf")

    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_font("cjk", "", font_path)
    pdf.add_page()
    pdf.set_font("cjk", size=20)
    pdf.multi_cell(0, 12, title, wrapmode="CHAR", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    width = pdf.w - pdf.l_margin - pdf.r_margin
    for sl, segs in zip(slides, buckets):
        from PIL import Image
        with Image.open(sl.image) as im:
            img_h = width * im.height / im.width
        # keep heading + picture together on one page
        if pdf.get_y() + 10 + img_h > pdf.h - 15:
            pdf.add_page()
        pdf.set_font("cjk", size=13)
        pdf.cell(0, 8, f"第 {sl.index} 页（{_ts(sl.start)}）", new_x="LMARGIN", new_y="NEXT")
        pdf.image(str(sl.image), w=width)
        pdf.ln(2)
        pdf.set_font("cjk", size=10.5)
        pdf.multi_cell(0, 6, _join(segs) or "（本页无讲解）", wrapmode="CHAR",
                       new_x="LMARGIN", new_y="NEXT")
        pdf.ln(5)
    pdf.output(str(path))
