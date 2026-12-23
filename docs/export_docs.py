"""Export docs/report_draft.md -> DOCX & PDF, and docs/user_manual_draft.md -> PDF.

Usage:
    python3 docs/export_docs.py
"""

from __future__ import annotations

import html
import re
from pathlib import Path
from typing import List, Tuple

from docx import Document
from docx.shared import Inches
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

DOCS_DIR = Path(__file__).resolve().parent
ROOT = DOCS_DIR.parent


def _clean_inline_md(text: str) -> str:
    text = re.sub(r"\$\$(.*?)\$\$", r"[\1]", text)
    text = re.sub(r"\$([^$]+)\$", r"\1", text)
    text = text.replace("`", "")
    text = text.replace("**", "")
    text = text.replace("*", "")
    return text.strip()


def _md_to_html_inline(text: str) -> str:
    escaped = html.escape(text)
    escaped = re.sub(r"\$\$(.*?)\$\$", r"<i>\1</i>", escaped)
    escaped = re.sub(r"\$([^$]+)\$", r"<i>\1</i>", escaped)
    escaped = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<a href="\2" color="#1d4ed8">\1</a>', escaped)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escaped)
    escaped = re.sub(r"(?<!\*)\*(?!\*)(.+?)(?<!\*)\*(?!\*)", r"<i>\1</i>", escaped)
    escaped = re.sub(r"`([^`]+)`", r"<font name='Courier'>\1</font>", escaped)
    return escaped


def _parse_blocks(md_text: str) -> List[Tuple[str, object]]:
    """Lightweight Markdown block parser supporting headings, tables, images, bullets, paragraphs."""
    lines = md_text.splitlines()
    blocks: List[Tuple[str, object]] = []
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        if not line.strip() or line.strip() == "---":
            i += 1
            continue
        m_img = re.match(r"^!\[(.*?)\]\((.*?)\)$", line.strip())
        if m_img:
            blocks.append(("image", (m_img.group(1), m_img.group(2))))
            i += 1
            continue
        m_h = re.match(r"^(#{1,4})\s+(.*)$", line)
        if m_h:
            blocks.append(("heading", (len(m_h.group(1)), m_h.group(2).strip())))
            i += 1
            continue
        if line.strip().startswith("|") and i + 1 < len(lines) and "---" in lines[i + 1]:
            tbl: List[List[str]] = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                row = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(set(c) <= {"-", ":", " "} for c in row):
                    tbl.append(row)
                i += 1
            blocks.append(("table", tbl))
            continue
        if re.match(r"^(\-|\*|\d+\.)\s+", line.strip()):
            blocks.append(("bullet", re.sub(r"^(\-|\*|\d+\.)\s+", "", line.strip())))
            i += 1
            continue
        para = [line.strip()]
        i += 1
        while i < len(lines) and lines[i].strip() and not lines[i].strip().startswith(("#", "|", "![", "---")) and not re.match(r"^(\-|\*|\d+\.)\s+", lines[i].strip()):
            para.append(lines[i].strip())
            i += 1
        blocks.append(("para", " ".join(para)))
    return blocks


def export_docx(md_path: Path, out_docx: Path) -> None:
    doc = Document()
    blocks = _parse_blocks(md_path.read_text(encoding="utf-8"))
    for kind, payload in blocks:
        if kind == "heading":
            lvl, txt = payload  # type: ignore[misc]
            doc.add_heading(_clean_inline_md(str(txt)), level=min(int(lvl), 4))
        elif kind == "para":
            doc.add_paragraph(_clean_inline_md(str(payload)))
        elif kind == "bullet":
            doc.add_paragraph(_clean_inline_md(str(payload)), style="List Bullet")
        elif kind == "image":
            caption, rel = payload  # type: ignore[misc]
            img_path = (md_path.parent / str(rel)).resolve()
            if img_path.exists():
                doc.add_picture(str(img_path), width=Inches(6.0))
                p = doc.add_paragraph(str(caption))
                p.italic = True
        elif kind == "table":
            rows = payload  # type: ignore[assignment]
            if rows:
                t = doc.add_table(rows=len(rows), cols=len(rows[0]))
                t.style = "Table Grid"
                for r_idx, row in enumerate(rows):
                    for c_idx, val in enumerate(row):
                        if c_idx < len(rows[0]):
                            t.cell(r_idx, c_idx).text = _clean_inline_md(val)
    doc.save(out_docx)


def export_pdf(md_path: Path, out_pdf: Path, doc_title: str) -> None:
    doc = SimpleDocTemplate(
        str(out_pdf),
        pagesize=A4,
        leftMargin=1.6 * cm,
        rightMargin=1.6 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
        title=doc_title,
    )
    styles = getSampleStyleSheet()
    h_styles = {
        1: ParagraphStyle("H1", parent=styles["Heading1"], fontSize=15, textColor=colors.HexColor("#0f172a"), spaceAfter=6),
        2: ParagraphStyle("H2", parent=styles["Heading2"], fontSize=11.5, textColor=colors.HexColor("#1e3a8a"), spaceBefore=10, spaceAfter=4),
        3: ParagraphStyle("H3", parent=styles["Heading3"], fontSize=9.8, textColor=colors.HexColor("#334155"), spaceBefore=6, spaceAfter=3),
        4: ParagraphStyle("H4", parent=styles["Heading4"], fontSize=9.0, spaceBefore=4, spaceAfter=2),
    }
    body_s = ParagraphStyle("Body", parent=styles["BodyText"], fontSize=8.6, leading=11.5, spaceAfter=4)
    bul_s = ParagraphStyle("Bul", parent=body_s, leftIndent=14, bulletIndent=5, spaceAfter=2)
    cap_s = ParagraphStyle("Cap", parent=body_s, fontSize=7.8, textColor=colors.HexColor("#475569"), alignment=1, spaceAfter=6)
    cell_s = ParagraphStyle("Cell", parent=body_s, fontSize=7.0, leading=9.0, spaceAfter=0)

    story = []
    usable_w = A4[0] - 3.2 * cm
    blocks = _parse_blocks(md_path.read_text(encoding="utf-8"))
    for kind, payload in blocks:
        if kind == "heading":
            lvl, txt = payload  # type: ignore[misc]
            story.append(Paragraph(_md_to_html_inline(str(txt)), h_styles.get(int(lvl), h_styles[3])))
        elif kind == "para":
            story.append(Paragraph(_md_to_html_inline(str(payload)), body_s))
        elif kind == "bullet":
            story.append(Paragraph(f"• {_md_to_html_inline(str(payload))}", bul_s))
        elif kind == "image":
            caption, rel = payload  # type: ignore[misc]
            img_path = (md_path.parent / str(rel)).resolve()
            if img_path.exists():
                img = Image(str(img_path))
                scale = min(1.0, (usable_w * 0.92) / img.imageWidth)
                img.drawWidth = img.imageWidth * scale
                img.drawHeight = img.imageHeight * scale
                story.append(Spacer(1, 0.15 * cm))
                story.append(img)
                story.append(Paragraph(html.escape(str(caption)), cap_s))
        elif kind == "table":
            rows = payload  # type: ignore[assignment]
            if rows:
                ncols = max(len(r) for r in rows)
                col_w = usable_w / ncols
                tdata = []
                for r_idx, row in enumerate(rows):
                    padded = row + [""] * (ncols - len(row))
                    tdata.append([
                        Paragraph(f"<b>{_md_to_html_inline(c)}</b>" if r_idx == 0 else _md_to_html_inline(c), cell_s)
                        for c in padded
                    ])
                tbl = Table(tdata, colWidths=[col_w] * ncols, repeatRows=1)
                tbl.setStyle(TableStyle([
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e2e8f0")),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#cbd5e1")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                ]))
                story.append(tbl)
                story.append(Spacer(1, 0.2 * cm))

    doc.build(story)


def main() -> None:
    report_md = DOCS_DIR / "report_draft.md"
    manual_md = DOCS_DIR / "user_manual_draft.md"

    export_docx(report_md, DOCS_DIR / "report_draft.docx")
    export_pdf(report_md, DOCS_DIR / "report_draft.pdf", "MME-429(L) Group 4 Report")
    export_pdf(manual_md, DOCS_DIR / "user_manual_draft.pdf", "Stainless Steel Filler Selector User Manual")

    for name in ["report_draft.docx", "report_draft.pdf", "user_manual_draft.pdf"]:
        p = DOCS_DIR / name
        print(f"Exported {p.relative_to(ROOT)} ({p.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
