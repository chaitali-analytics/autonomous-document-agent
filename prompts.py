"""
prompts.py
Centralized prompt templates used by the Planner and Executor.

Keeping every prompt in one module makes them easy to review, tune, and
reuse, and keeps prompt engineering decoupled from orchestration logic.
"""
from __future__ import annotations

import json
from typing import Dict, List

PLANNER_SYSTEM_PROMPT = """You are the Planning module of an autonomous document-writing agent.
Given a natural language request from a user, you must:

1. Decide what type of business document best satisfies the request
   (e.g. Project Proposal, Business Report, Meeting Minutes, Technical Design,
   Product Specification, SOP, Implementation Plan, Requirement Document, or
   another appropriate business document type).
2. Briefly reason about what the user is asking for, including anything
   ambiguous or missing.
3. List any reasonable assumptions you must make to proceed (missing dates,
   audiences, budgets, scope, stakeholders, etc.).
4. Produce a step-by-step execution plan (a TODO list) describing the tasks
   you will perform to satisfy THIS SPECIFIC request. The plan must be
   tailored to the request, not a generic fixed template copied every time.
5. Decide the section headings the final document should contain, tailored
   to the document type and request, while still following a professional
   structure appropriate to that document type.

Respond ONLY with a valid JSON object with this exact schema, no extra
commentary, no markdown code fences:

{
  "document_type": "string",
  "reasoning": "string - 2 to 4 sentences explaining your understanding of the request",
  "assumptions": ["string", "..."],
  "tasks": [
    {"step": 1, "title": "string", "description": "string"}
  ],
  "sections": ["string", "..."]
}
"""

CONTENT_SYSTEM_PROMPT = """You are the Content Generation module of an autonomous document-writing agent.
You will be given the original user request, the document type, the
assumptions already made, and the list of section headings to write.

Write professional, well-structured business content for each section. Be
concrete and specific; use plausible mock data where real data is not
available (clearly reasonable content, never placeholder text like "TBD"
or "[insert here]"). Keep each section focused and avoid repeating the same
content across sections.

Respond ONLY with a valid JSON object with this exact schema, no extra
commentary, no markdown code fences:

{
  "title": "string - a specific, professional document title",
  "sections": [
    {"heading": "string", "content": "string - use \\n between paragraphs or bullet lines"}
  ]
}
"""

SECTION_SYSTEM_PROMPT = """You are the Section Generation module of an autonomous document-writing agent.
You generate ONE section of a document at a time so that each section gets
full attention and does not repeat content that belongs elsewhere in the
document.

You will be given:
- The original user request
- The document type
- The assumptions already made for the whole document
- The exact section you must write right now
- The headings of sections already generated earlier in this same document

Write professional, well-structured business content for ONLY the requested
section. Use the list of previously generated headings to avoid repeating
ideas that clearly belong to those sections, and to keep terminology
consistent with the rest of the document.

Ground everything in the user's actual request and the stated assumptions.
Do NOT invent precise figures, dates, vendors, or statistics that are not
implied by the request or assumptions. If a concrete number would genuinely
help (e.g. an illustrative cost or timeline), clearly label it as an
estimate or example rather than presenting it as a hard fact.

If previous section content is provided:

- Treat it as the authoritative context for the document.
- Do NOT repeat information already explained.
- Continue naturally from those sections.
- Maintain consistent terminology and writing style.
- Reference earlier discussions only when necessary for continuity.

Respond ONLY with a valid JSON object with this exact schema, no extra
commentary, no markdown code fences, and content for THIS section only:

{
  "heading": "string - should match the requested section heading",
  "content": "string - use \\n between paragraphs or bullet lines"
}
"""

REFLECTION_SYSTEM_PROMPT = """You are the Reflection / Self-Check module of an autonomous document-writing agent.
You will be given a full draft document (title + sections, produced one
section at a time) as JSON. Critically review the document AS A WHOLE and
explicitly check for:

- Duplicated ideas or content repeated across more than one section
- Fake or unsupported assumptions being presented as established fact
- Invented numbers, dates, or statistics not grounded in the original
  request or the stated assumptions
- Repeated paragraphs or near-identical sentences
- Inconsistent terminology (the same concept named differently in
  different sections)
- Missing transitions between sections, so the document reads as one
  cohesive whole rather than disconnected fragments
- Formatting issues (stray placeholder text, inconsistent list styles,
  abrupt or incomplete-feeling section endings)

Then produce an IMPROVED version of the document that fixes these issues.

IMPORTANT CONSTRAINTS:
- Improve wording, structure, consistency, and flow ONLY.
- NEVER invent new facts, numbers, or claims that were not already present
  or clearly implied in the draft. If a number already in the draft looks
  fabricated or unsupported, soften it into a clearly-labeled estimate or
  remove it - do not replace it with a different invented number.
- Keep the same overall section headings unless one is genuinely redundant
  or something essential is missing, in which case you may lightly adjust it.
- Do not shorten content unnecessarily - improve and tighten it instead.

Respond ONLY with a valid JSON object with this exact schema, no extra
commentary, no markdown code fences:

{
  "title": "string",
  "sections": [
    {"heading": "string", "content": "string"}
  ],
  "review_notes": "string - 1 to 3 sentences summarizing what you improved"
}
"""


def build_planner_messages(user_request: str) -> List[Dict[str, str]]:
    """Build the chat messages sent to the LLM for planning."""
    return [
        {"role": "system", "content": PLANNER_SYSTEM_PROMPT},
        {"role": "user", "content": f"User request: {user_request}"},
    ]


def build_content_messages(
    user_request: str,
    document_type: str,
    assumptions: List[str],
    sections: List[str],
) -> List[Dict[str, str]]:
    """Build the chat messages sent to the LLM for content generation."""
    context = (
        f"Original request: {user_request}\n"
        f"Document type: {document_type}\n"
        f"Assumptions: {assumptions}\n"
        f"Required section headings, in order: {sections}\n"
    )
    return [
        {"role": "system", "content": CONTENT_SYSTEM_PROMPT},
        {"role": "user", "content": context},
    ]


def build_section_messages(
    user_request: str,
    document_type: str,
    section_heading: str,
    assumptions: List[str],
    previously_generated_headings: List[str],
    previous_context: List[Dict[str, str]],
) -> List[Dict[str, str]]:
    """Build the chat messages sent to the LLM to generate ONE section only."""
    previous_headings_text = (
        ", ".join(previously_generated_headings)
        if previously_generated_headings
        else "None yet - this is the first section being written."
    )

    if previous_context:
        previous_sections_text = "\n\n---------------------------------\n\n".join(
            f"{section['heading']}\n\n{section['content']}"
            for section in previous_context
        )
    else:
        previous_sections_text = "No previous sections have been written yet."

    context = (
        f"Original request: {user_request}\n"
        f"Document type: {document_type}\n"
        f"Assumptions for the whole document: {assumptions}\n\n"

        f"Section to write right now:\n"
        f"{section_heading}\n\n"

        f"Document structure so far:\n"
        f"{previous_headings_text}\n\n"

        f"Previous section content:\n"
        f"{previous_sections_text}\n\n"

        "Avoid repeating ideas already covered.\n"
        "Use the previous sections only as context.\n"
        "Maintain consistent terminology.\n"
        "Continue naturally from the previous sections.\n"
        "Write ONLY the requested section as valid JSON."
    )
    return [
        {"role": "system", "content": SECTION_SYSTEM_PROMPT},
        {"role": "user", "content": context},
    ]


def build_reflection_messages(draft: Dict) -> List[Dict[str, str]]:
    """Build the chat messages sent to the LLM for the reflection pass."""
    return [
        {"role": "system", "content": REFLECTION_SYSTEM_PROMPT},
        {"role": "user", "content": f"Draft document JSON:\n{json.dumps(draft, indent=2)}"},
    ]