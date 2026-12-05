"""Combine several episode documents (the .md files written by --split) into one series document.

    python -m vid_to_doc.combine -o output/series/逃顶系列 --title "何时逃顶？见顶K线技术形态" ep1.md ep2.md ...

Each episode becomes a chapter (its own title as the chapter heading); pages keep their screenshots and narration.
Writes <output>.md, <output>.pdf and <output>.docx.
"""
from __future__ import annotations

import argparse
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from .render import _CJK_FONTS


@dataclass
class Page:
    heading: str
    image: Path | None
    text: str


@dataclass
class Chapter:
    title: str
    pages: list[Page] = field(default_factory=list)


def read_episode(md: Path) -> Chapter:
    """Parse a document.md / episode .md written by vid_to_doc back into pages."""
    lines = md.read_text(encoding="utf-8").splitlines()
    ch = Chapter(title=md.stem)
    page: Page | None = None
    for line in lines:
        if line.startswith("# "):
            ch.title = line[2:].strip()
        elif line.startswith("## "):
            page = Page(line[3:].strip(), None, "")
            ch.pages.append(page)
        elif page is not None and (m := re.match(r"!\[[^\]]*\]\(([^)]+)\)", line)):
            page.image = (md.parent / m.group(1)).resolve()
        elif page is not None and line.strip():
            page.text = (page.text + line.strip()) if page.text else line.strip()
    return ch


def write_markdown(path: Path, title: str, chapters: list[Chapter]) -> None:
    out = [f"# {title}", "", "## 目录", ""]
    out += [f"{i}. {ch.title}" for i, ch in enumerate(chapters, 1)] + [""]
    for ch in chapters:
        out += [f"## {ch.title}", ""]
        for p in ch.pages:
            out += [f"### {p.heading}", ""]
            if p.image:
                out += [f"![{p.heading}]({Path(os.path.relpath(p.image, path.parent)).as_posix()})", ""]
            out += [p.text, ""]
    path.write_text("\n".join(out), encoding="utf-8")


def write_docx(path: Path, title: str, chapters: list[Chapter]) -> None:
    from docx import Document
    from docx.enum.text import WD_BREAK
    from docx.oxml.ns import qn
    from docx.shared import Inches

    doc = Document()
    for style in ("Normal", "Title", "Heading 1", "Heading 2"):
        st = doc.styles[style]
        st.font.name = st.font.name or "Calibri"
        st.element.rPr.rFonts.set(qn("w:eastAsia"), "PingFang SC")
    doc.add_heading(title, level=0)
    for i, ch in enumerate(chapters, 1):
        doc.add_paragraph(f"{i}. {ch.title}")
    for ch in chapters:
        doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)
        doc.add_heading(ch.title, level=1)
        for p in ch.pages:
            doc.add_heading(p.heading, level=2)
            if p.image and p.image.exists():
                doc.add_picture(str(p.image), width=Inches(6))
            doc.add_paragraph(p.text)
    doc.save(path)


def write_pdf(path: Path, title: str, chapters: list[Chapter], font: str | None = None) -> None:
    from fpdf import FPDF
    from PIL import Image

    font_path = font or next((f for f in _CJK_FONTS if Path(f).exists()), None)
    if not font_path:
        raise RuntimeError("No CJK TrueType font found")
    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_font("cjk", "", font_path)
    width = pdf.w - pdf.l_margin - pdf.r_margin

    # cover + table of contents (chapter list with links)
    pdf.add_page()
    pdf.set_font("cjk", size=22)
    pdf.multi_cell(0, 13, title, wrapmode="CHAR", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(6)
    pdf.set_font("cjk", size=12)
    links = []
    for i, ch in enumerate(chapters, 1):
        link = pdf.add_link()
        links.append(link)
        pdf.multi_cell(0, 8, f"{i}. {ch.title}", wrapmode="CHAR", link=link, new_x="LMARGIN", new_y="NEXT")

    for ch, link in zip(chapters, links):
        pdf.add_page()
        pdf.set_link(link)
        pdf.start_section(ch.title, level=0)  # PDF bookmark
        pdf.set_font("cjk", size=17)
        pdf.multi_cell(0, 10, ch.title, wrapmode="CHAR", new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)
        for p in ch.pages:
            img_h = 0.0
            if p.image and p.image.exists():
                with Image.open(p.image) as im:
                    img_h = width * im.height / im.width
            if pdf.get_y() + 10 + img_h > pdf.h - 15:  # keep heading + picture together
                pdf.add_page()
            pdf.set_font("cjk", size=13)
            pdf.cell(0, 8, p.heading, new_x="LMARGIN", new_y="NEXT")
            if img_h:
                pdf.image(str(p.image), w=width)
            pdf.ln(2)
            pdf.set_font("cjk", size=10.5)
            pdf.multi_cell(0, 6, p.text, wrapmode="CHAR", new_x="LMARGIN", new_y="NEXT")
            pdf.ln(5)
    pdf.output(str(path))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="vid_to_doc.combine",
                                 description="Combine episode .md files into one series document (md/pdf/docx).")
    ap.add_argument("episodes", nargs="+", type=Path, help="episode .md files, in chapter order")
    ap.add_argument("-o", "--output", type=Path, required=True,
                    help="output path without extension, e.g. output/series/1_逃顶系列")
    ap.add_argument("--title", required=True, help="series title")
    ap.add_argument("--format", choices=["md", "docx", "pdf", "both"], default="both")
    a = ap.parse_args(argv)

    for e in a.episodes:
        if not e.is_file():
            ap.error(f"not found: {e}")
    chapters = [read_episode(e) for e in a.episodes]
    a.output.parent.mkdir(parents=True, exist_ok=True)
    base = a.output
    if a.format in ("md", "both"):
        write_markdown(base.with_name(base.name + ".md"), a.title, chapters)
    if a.format in ("pdf", "both"):
        write_pdf(base.with_name(base.name + ".pdf"), a.title, chapters)
    if a.format in ("docx", "both"):
        write_docx(base.with_name(base.name + ".docx"), a.title, chapters)
    print(f"{a.title}: {len(chapters)} episodes, {sum(len(c.pages) for c in chapters)} pages -> {base}.*")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
