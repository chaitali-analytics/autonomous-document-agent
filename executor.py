"""
executor.py
The Executor half of the Planner -> Executor architecture.

Takes the plan produced by planner.py and executes it:
  1. Generates the document content SECTION-BY-SECTION via the LLM. Each
     section gets its own focused prompt and is told which section
     headings have already been generated earlier in the document, so it
     can avoid repeating itself and stay consistent with what came before.
     This replaces the previous single-call "generate everything at once"
     approach, which tended to produce generic, repetitive sections and
     occasionally hallucinated figures.
  2. Performs a Reflection / Self-Check pass over the FULL assembled
     document - checking for duplicated ideas, invented facts, repeated
     paragraphs, inconsistent terminology, missing transitions, and
     formatting issues - before it is handed off to the document
     generator. Reflection only ever improves existing content; it is
     explicitly instructed to never invent new facts.

The Groq client itself is a module-level singleton (see llm.py), so calling
the LLM once per section does not create a new client per call.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional

from llm import LLMError, chat_completion_json
from models import TaskItem
from prompts import build_reflection_messages, build_section_messages
from utils import logger, timed


@timed
def generate_content(user_request: str, plan: Dict[str, Any]) -> Dict[str, Any]:
    """
    Execute the plan section-by-section, then reflect on and improve the
    assembled draft.

    Returns: {"title": str, "sections": [{"heading", "content"}], "review_notes": str}
    """
    document_type = plan["document_type"]
    assumptions = plan["assumptions"]
    sections = plan["sections"]

    logger.info(
        "Executor: generating content for document_type=%s (%d sections)",
        document_type,
        len(sections),
    )
    draft = _generate_draft(user_request, document_type, assumptions, sections)

    logger.info("Running Reflection")
    improved = _reflect_and_improve(draft)
    logger.info("Reflection Complete")

    return improved


def _generate_draft(
    user_request: str,
    document_type: str,
    assumptions: List[str],
    sections: List[str],
) -> Dict[str, Any]:
    """
    Generate the document one section at a time.

    Each section's prompt includes the headings of sections already
    generated so the model has context and avoids repeating itself. If a
    section fails or comes back empty, it is regenerated once; if it still
    fails, a fallback placeholder is inserted for THAT section only and
    generation continues with the remaining sections - a single bad
    section never discards the whole document.
    """
    total = len(sections)
    generated_sections: List[Dict[str, str]] = []

    for idx, heading in enumerate(sections, start=1):
        logger.info("Generating section %d/%d", idx, total)
        logger.info("Generating %s", heading)

        section = _generate_section_with_recovery(
            user_request=user_request,
            document_type=document_type,
            section_heading=heading,
            assumptions=assumptions,
            generated_sections_so_far=generated_sections,
        )
        generated_sections.append(section)

        logger.info("Finished %s", heading)

    title = _derive_title(document_type, user_request)
    return _validate_content({"title": title, "sections": generated_sections}, document_type, sections)


def _generate_section_with_recovery(
    user_request: str,
    document_type: str,
    section_heading: str,
    assumptions: List[str],
    generated_sections_so_far: List[Dict[str, str]],
) -> Dict[str, str]:
    """
    Generate a single section, regenerating once if the first attempt fails
    or comes back empty. Only after a second failed/empty attempt is
    fallback placeholder text inserted for this section, so the rest of the
    document can still be produced.
    """
    section = _try_generate_section(
        user_request, document_type, section_heading, assumptions, generated_sections_so_far
    )

    if section is None or not section["content"].strip():
        logger.warning("Section '%s' was empty or failed - regenerating once", section_heading)
        section = _try_generate_section(
            user_request, document_type, section_heading, assumptions, generated_sections_so_far
        )

    if section is None or not section["content"].strip():
        logger.error(
            "Section '%s' failed twice - inserting fallback text and continuing", section_heading
        )
        section = {"heading": section_heading, "content": _fallback_section_text(section_heading)}

    return section


def _try_generate_section(
    user_request: str,
    document_type: str,
    section_heading: str,
    assumptions: List[str],
    generated_sections_so_far: List[Dict[str, str]],
) -> Optional[Dict[str, str]]:
    """Attempt a single LLM call for one section. Returns None on any LLM error."""
    try:
        return _generate_section(
            user_request, document_type, section_heading, assumptions, generated_sections_so_far
        )
    except LLMError as exc:
        logger.warning("Section '%s' generation attempt failed: %s", section_heading, exc)
        return None


def _generate_section(
    user_request: str,
    document_type: str,
    section_heading: str,
    assumptions: List[str],
    generated_sections_so_far: List[Dict[str, str]],
) -> Dict[str, str]:
    """
    Call the LLM exactly once to generate a single section, passing the
    headings of sections already produced earlier in the document so the
    model has context and stays consistent without repeating itself.
    """
    previous_headings = [s["heading"] for s in generated_sections_so_far]

    previous_context = [
        {
            "heading": s["heading"],
            "content": s["content"][:800]
        }
        for s in generated_sections_so_far[-2:]   # last 2 sections only
    ]

    messages = build_section_messages(
        user_request=user_request,
        document_type=document_type,
        section_heading=section_heading,
        assumptions=assumptions,
        previously_generated_headings=previous_headings,
        previous_context=previous_context,
    )
    raw = chat_completion_json(messages, temperature=0.5, max_tokens=1200)

    heading = str(raw.get("heading") or section_heading).strip() or section_heading
    content = str(raw.get("content") or "").strip()
    return {"heading": heading, "content": content}


def _reflect_and_improve(draft: Dict[str, Any]) -> Dict[str, Any]:
    """
    Ask the LLM to critique and improve the full assembled draft
    (Reflection / Self-Check): checks for duplication across sections,
    invented facts, repeated paragraphs, inconsistent terminology, missing
    transitions, and formatting issues. Falls back to the original draft
    unchanged if the reflection call itself fails.
    """
    messages = build_reflection_messages(draft)
    try:
        improved = chat_completion_json(messages, temperature=0.4, max_tokens=3000)
    except LLMError as exc:
        logger.warning("Executor: reflection pass failed, keeping original draft. Error: %s", exc)
        draft.setdefault(
            "review_notes",
            "Reflection pass skipped due to an LLM error; original draft was kept as-is.",
        )
        return draft

    fallback_headings = [s["heading"] for s in draft["sections"]]
    validated = _validate_content(improved, draft.get("title", "Document"), fallback_headings)
    validated["review_notes"] = str(
        improved.get("review_notes")
        or "Content reviewed and refined for clarity, consistency, and professionalism."
    )
    return validated


def _validate_content(
    content: Dict[str, Any],
    fallback_title: str,
    fallback_sections: List[str],
) -> Dict[str, Any]:
    """Defensively normalize LLM JSON output into the expected shape."""
    title = str(content.get("title") or fallback_title).strip()
    raw_sections = content.get("sections") or []

    sections: List[Dict[str, str]] = []
    for s in raw_sections:
        if isinstance(s, dict) and s.get("heading"):
            sections.append({"heading": str(s["heading"]), "content": str(s.get("content") or "")})

    if not sections:
        sections = [{"heading": h, "content": ""} for h in fallback_sections]

    return {"title": title, "sections": sections}


def _derive_title(document_type: str, user_request: str) -> str:
    """
    Build a simple, readable working title from the document type and the
    request before reflection runs. The reflection pass (which sees the
    full assembled draft) may further refine this title.
    """
    trimmed = user_request.strip().rstrip(".")
    if len(trimmed) > 80:
        trimmed = trimmed[:77].rsplit(" ", 1)[0] + "..."
    return f"{document_type}: {trimmed}" if trimmed else document_type


def _fallback_section_text(section_heading: str) -> str:
    """Placeholder text used only when a section fails to generate twice in a row."""
    return (
        f"Content for the '{section_heading}' section could not be generated "
        "automatically due to a temporary LLM service issue. Please retry "
        "the request or edit this section manually."
    )


def mark_tasks_completed(tasks: List[TaskItem]) -> List[TaskItem]:
    """Mark all plan tasks as completed after a successful pipeline run."""
    for t in tasks:
        t.status = "completed"
    return tasks


def mark_tasks_failed(tasks: List[TaskItem]) -> List[TaskItem]:
    """Mark any still-pending tasks as failed after an unrecoverable error."""
    for t in tasks:
        if t.status == "pending":
            t.status = "failed"
    return tasks