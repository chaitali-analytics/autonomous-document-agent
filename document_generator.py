"""
document_generator.py
Turns generated content (title + sections) into a polished .docx file
using python-docx.
"""
from __future__ import annotations

import os
from datetime import datetime
from typing import Any, Dict, List

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor

from config import settings
from utils import generate_filename, logger, timed

_ACCENT_COLOR = RGBColor(0x1F, 0x4E, 0x79)
_MUTED_COLOR = RGBColor(0x66, 0x66, 0x66)
_FOOTER_COLOR = RGBColor(0x99, 0x99, 0x99)


class DocumentGenerationError(Exception):
    """Raised when the .docx file cannot be created."""


@timed
def build_docx(content: Dict[str, Any], document_type: str, original_request: str) -> str:
    """
    Build a professional .docx file from generated content.

    Returns the absolute file path of the generated document.
    Raises DocumentGenerationError on any failure (disk, permissions, python-docx).
    """
    try:
        os.makedirs(settings.generated_docs_dir, exist_ok=True)
        filename = generate_filename(document_type, original_request)
        filepath = os.path.join(settings.generated_docs_dir, filename)

        doc = Document()
        _apply_base_styles(doc)
        _add_title_page(doc, content.get("title", document_type), document_type)
        _add_sections(doc, content.get("sections", []))
        _add_footer_note(doc)

        doc.save(filepath)
        logger.info("Document saved to %s", filepath)
        return os.path.abspath(filepath)
    except Exception as exc:  # noqa: BLE001 - wrap any docx/OS failure uniformly
        logger.exception("Failed to generate document")
        raise DocumentGenerationError(f"Could not generate .docx file: {exc}") from exc


def _apply_base_styles(doc: Document) -> None:
    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)


def _add_title_page(doc: Document, title: str, document_type: str) -> None:
    heading = doc.add_heading(title, level=0)
    heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for run in heading.runs:
        run.font.color.rgb = _ACCENT_COLOR

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub_run = subtitle.add_run(document_type)
    sub_run.italic = True
    sub_run.font.size = Pt(13)

    meta = doc.add_paragraph()
    meta.alignment = WD_ALIGN_PARAGRAPH.CENTER
    meta_run = meta.add_run(f"Generated on {datetime.now().strftime('%B %d, %Y at %H:%M')}")
    meta_run.font.size = Pt(9)
    meta_run.font.color.rgb = _MUTED_COLOR

    doc.add_page_break()


def _add_sections(doc: Document, sections: List[Dict[str, str]]) -> None:
    for section in sections:
        heading = str(section.get("heading", "")).strip()
        body = str(section.get("content", "")).strip()
        if not heading:
            continue

        h = doc.add_heading(heading, level=1)
        for run in h.runs:
            run.font.color.rgb = _ACCENT_COLOR

        if not body:
            body = "No content was generated for this section."

        for paragraph_text in body.split("\n"):
            paragraph_text = paragraph_text.strip()
            if not paragraph_text:
                continue
            if paragraph_text.lstrip().startswith(("-", "*", "\u2022")):
                p = doc.add_paragraph(paragraph_text.lstrip("-*\u2022 ").strip(), style="List Bullet")
            else:
                p = doc.add_paragraph(paragraph_text)
            p.paragraph_format.space_after = Pt(6)


def _add_footer_note(doc: Document) -> None:
    doc.add_page_break()
    note = doc.add_paragraph()
    note.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = note.add_run("Generated automatically by the Autonomous Document Agent.")
    run.font.size = Pt(8)
    run.italic = True
    run.font.color.rgb = _FOOTER_COLOR
