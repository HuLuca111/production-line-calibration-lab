"""Typeset the Markdown working paper. Run with reportlab 4.4.9."""

import html
import re
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.platypus import Image, PageBreak, Paragraph, SimpleDocTemplate, Spacer

DOCS = Path(__file__).resolve().parents[1] / "docs"
SOURCE = DOCS / "working-paper.md"
NAVY = colors.HexColor("#18384c")
TEAL = colors.HexColor("#206d68")


def inline(line: str) -> str:
    escaped = html.escape(line)
    escaped = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<a href="\2" color="#206d68">\1</a>', escaped)
    return re.sub(r"\*\*(.*?)\*\*", r"<b>\1</b>", escaped)


def page_footer(canvas, doc):
    width, height = A4
    canvas.saveState()
    canvas.setFont("Helvetica", 8)
    canvas.setFillColor(TEAL)
    canvas.drawString(48, height - 37, "PRODUCTION LINE CALIBRATION LAB   /   WORKING PAPER")
    canvas.setStrokeColor(colors.HexColor("#cdd7dc"))
    canvas.line(48, 42, width - 48, 42)
    canvas.drawString(48, 28, "Manufacturing simulation and operations analytics")
    canvas.drawRightString(width - 48, 28, str(doc.page))
    canvas.restoreState()


def main():
    doc = SimpleDocTemplate(str(DOCS / "working-paper.pdf"), pagesize=A4, leftMargin=48, rightMargin=48,
                            topMargin=56, bottomMargin=55, invariant=1, title="Forecasting production with late operation logs",
                            author="Production Line Calibration Lab")
    styles = {
        "#": ParagraphStyle("title", fontName="Helvetica-Bold", fontSize=24, leading=28,
                            textColor=NAVY, spaceAfter=12),
        "##": ParagraphStyle("section", fontName="Helvetica-Bold", fontSize=16, leading=19,
                             textColor=NAVY, spaceAfter=8, keepWithNext=True),
        "###": ParagraphStyle("sub", fontName="Helvetica-Bold", fontSize=11, leading=14,
                              textColor=TEAL, spaceBefore=4, spaceAfter=5, keepWithNext=True),
        "body": ParagraphStyle("body", fontName="Helvetica", fontSize=10.6, leading=15,
                               textColor=NAVY, spaceAfter=9),
    }
    story = []
    for block in re.split(r"\n\s*\n", SOURCE.read_text(encoding="utf-8").strip()):
        line = " ".join(block.splitlines()).strip()
        if line == "<!-- pagebreak -->":
            story.append(PageBreak())
        elif line.startswith("!["):
            relative = line.split("](", 1)[1].removesuffix(")")
            path = str(DOCS / relative)
            pixels_wide, pixels_high = ImageReader(path).getSize()
            width = doc.width - 12
            fig = Image(path, width=width, height=width * pixels_high / pixels_wide)
            story.extend([fig, Spacer(1, 6)])
        else:
            prefix, _, title = line.partition(" ")
            style = styles.get(prefix, styles["body"])
            story.append(Paragraph(inline(title if prefix in ("#", "##", "###") else line), style))
    doc.build(story, onFirstPage=page_footer, onLaterPages=page_footer)


if __name__ == "__main__":
    main()
