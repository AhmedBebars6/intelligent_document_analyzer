"""Save generated answers and analyses as plain text or PDF files."""
from __future__ import annotations

import html
import os
import re
from datetime import datetime
from pathlib import Path

from app import config


def _safe_stem(title: str) -> str:
    stem = re.sub(r"[^\w.-]+", "_", title.strip(), flags=re.UNICODE).strip("_.-")
    return (stem[:60] or "result").lower()


def _font_names():
    """Register a Unicode font when one is available on the current system."""
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    windir = Path(os.environ.get("WINDIR", r"C:\Windows"))
    candidates = (
        (windir / "Fonts" / "arial.ttf", windir / "Fonts" / "arialbd.ttf"),
        (Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
         Path("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf")),
    )
    for regular, bold in candidates:
        if regular.is_file():
            pdfmetrics.registerFont(TTFont("AnalyzerUnicode", str(regular)))
            bold_name = "AnalyzerUnicode"
            if bold.is_file():
                pdfmetrics.registerFont(TTFont("AnalyzerUnicodeBold", str(bold)))
                bold_name = "AnalyzerUnicodeBold"
            return "AnalyzerUnicode", bold_name
    return "Helvetica", "Helvetica-Bold"


def _write_pdf(path: Path, title: str, text: str) -> None:
    try:
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
        from reportlab.lib.units import mm
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
    except ImportError as exc:
        raise RuntimeError("PDF export needs ReportLab. Install it with: pip install reportlab") from exc

    regular_font, bold_font = _font_names()
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "AnalyzerTitle",
        parent=styles["Title"],
        fontName=bold_font,
        fontSize=17,
        leading=22,
        textColor=colors.HexColor("#18324B"),
        alignment=TA_CENTER,
        spaceAfter=8 * mm,
    )
    body_style = ParagraphStyle(
        "AnalyzerBody",
        parent=styles["BodyText"],
        fontName=regular_font,
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#202A33"),
        spaceAfter=3,
        splitLongWords=1,
    )
    heading_style = ParagraphStyle(
        "AnalyzerHeading",
        parent=body_style,
        fontName=bold_font,
        fontSize=12,
        leading=16,
        textColor=colors.HexColor("#18324B"),
        spaceBefore=7,
        spaceAfter=4,
    )

    story = [Paragraph(html.escape(title), title_style)]
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        stripped = line.strip()
        if not stripped:
            story.append(Spacer(1, 3))
        elif stripped.startswith("### ") or stripped.startswith("## ") or stripped.startswith("# "):
            heading = re.sub(r"^#{1,3}\s+", "", stripped)
            story.append(Paragraph(html.escape(heading), heading_style))
        elif stripped.startswith(("- ", "* ")):
            story.append(Paragraph("- " + html.escape(stripped[2:]), body_style))
        else:
            story.append(Paragraph(html.escape(line), body_style))

    def draw_page_number(canvas, document):
        canvas.saveState()
        canvas.setFont(regular_font, 8)
        canvas.setFillColor(colors.HexColor("#66717A"))
        canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"Page {document.page}")
        canvas.restoreState()

    document = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=title,
        author="Intelligent Document Analyzer",
    )
    document.build(story, onFirstPage=draw_page_number, onLaterPages=draw_page_number)


def save_result(text: str, title: str, export_format: str) -> list[Path]:
    """Write a result to reports/ in the requested format and return its paths."""
    formats = {"txt": ("txt",), "pdf": ("pdf",), "both": ("txt", "pdf")}
    try:
        extensions = formats[export_format.lower()]
    except (KeyError, AttributeError) as exc:
        raise ValueError("export_format must be 'txt', 'pdf', or 'both'") from exc

    config.REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    stem = f"{timestamp}_{_safe_stem(title)}"
    paths = []
    for extension in extensions:
        path = config.REPORTS_DIR / f"{stem}.{extension}"
        if extension == "txt":
            path.write_text(text, encoding="utf-8")
        else:
            _write_pdf(path, title, text)
        paths.append(path)
    return paths
