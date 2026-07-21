"""
Document Generator Tool — Converts structured sections into a styled Word (.docx) file.
Uses python-docx to build a professional-looking document.
"""

from pathlib import Path
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH

from schemas import DocumentSection
from utils import logger, get_output_dir, generate_filename


# ── Styling Helpers ──────────────────────────────────────────────────────────

def _style_heading(paragraph, level: int):
    """Apply custom styling to headings."""
    run = paragraph.runs[0] if paragraph.runs else paragraph.add_run()
    run.bold = True
    if level == 1:
        run.font.size = Pt(16)
        run.font.color.rgb = RGBColor(0x1A, 0x1A, 0x2E)  # Dark navy
    elif level == 2:
        run.font.size = Pt(13)
        run.font.color.rgb = RGBColor(0x2D, 0x3A, 0x4A)


def _add_separator(doc: Document):
    """Add a thin horizontal separator line."""
    paragraph = doc.add_paragraph()
    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = paragraph.add_run("─" * 60)
    run.font.size = Pt(8)
    run.font.color.rgb = RGBColor(0xCC, 0xCC, 0xCC)


# ── Main Generator ───────────────────────────────────────────────────────────

def create_document(title: str, sections: list[DocumentSection]) -> str:
    """
    Build a Word document from structured sections.

    Args:
        title: Document title for the cover heading
        sections: List of DocumentSection objects

    Returns:
        Absolute path to the generated .docx file
    """
    logger.info("═" * 50)
    logger.info("DOCUMENT GENERATOR  │  Building .docx...")
    logger.info("═" * 50)

    doc = Document()

    # ── Set default font ──
    style = doc.styles['Normal']
    font = style.font
    font.name = 'Calibri'
    font.size = Pt(11)
    font.color.rgb = RGBColor(0x33, 0x33, 0x33)

    # ── Title Page ──
    title_para = doc.add_heading(title, level=0)
    title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _add_separator(doc)
    doc.add_paragraph()  # spacing

    # ── Sections ──
    for section in sections:
        # Heading
        heading_level = min(section.level, 3)
        heading_para = doc.add_heading(section.heading, level=heading_level)
        _style_heading(heading_para, heading_level)

        # Content paragraphs
        if section.content:
            # Split by double newlines for multi-paragraph content
            paragraphs = section.content.split("\n\n")
            for para_text in paragraphs:
                para_text = para_text.strip()
                if para_text:
                    p = doc.add_paragraph(para_text)
                    p.paragraph_format.space_after = Pt(6)

        # Bullet points
        if section.bullet_points:
            for point in section.bullet_points:
                doc.add_paragraph(point, style='List Bullet')

        doc.add_paragraph()  # spacing between sections

    # ── Save ──
    output_dir = get_output_dir()
    filename = generate_filename(title)
    filepath = output_dir / filename

    doc.save(str(filepath))
    logger.info("  ✓ Document saved: %s", filepath)

    return str(filepath)
