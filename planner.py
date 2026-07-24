"""
planner.py
The Planner half of the Planner -> Executor architecture.

Given a raw natural-language request, the Planner calls the LLM to:
  - classify the document type
  - reason about the request
  - list assumptions it needs to make
  - produce a concrete, request-specific execution plan (task list)
  - decide the section headings for the final document

Nothing here is hardcoded per-request: the LLM decides all of the above,
this module only validates and normalizes its output, and provides a
deterministic fallback if the LLM is completely unreachable.
"""
from __future__ import annotations

from typing import Any, Dict, List

from llm import LLMError, chat_completion_json
from models import TaskItem
from prompts import build_planner_messages
from utils import logger, timed

_FALLBACK_SECTIONS = [
    "Executive Summary",
    "Objectives",
    "Scope",
    "Requirements",
    "Implementation Plan",
    "Timeline",
    "Risks",
    "Conclusion",
]


@timed
def generate_plan(user_request: str) -> Dict[str, Any]:
    """
    Ask the LLM to autonomously generate a document type, reasoning,
    assumptions, task list, and section structure for the given request.

    Returns a dict with keys: document_type, reasoning, assumptions, tasks, sections.
    Falls back to a safe default plan if the LLM call fails, so the overall
    pipeline can still produce a document rather than hard-failing.
    """
    logger.info("Planner: generating execution plan for request: %.80s", user_request)
    messages = build_planner_messages(user_request)

    try:
        raw_plan = chat_completion_json(messages, temperature=0.3, max_tokens=1500)
    except LLMError as exc:
        logger.error("Planner: LLM planning failed, using fallback plan. Error: %s", exc)
        return _fallback_plan()

    return _validate_and_normalize(raw_plan)


def _validate_and_normalize(raw_plan: Dict[str, Any]) -> Dict[str, Any]:
    """Ensure the LLM's JSON plan has all required fields, filling gaps defensively."""
    document_type = str(raw_plan.get("document_type") or "Business Report").strip()
    reasoning = str(raw_plan.get("reasoning") or "").strip() or (
        f"Interpreting the request as needing a {document_type}."
    )

    assumptions = raw_plan.get("assumptions") or []
    if not isinstance(assumptions, list):
        assumptions = [str(assumptions)]

    raw_tasks = raw_plan.get("tasks") or []
    tasks: List[Dict[str, Any]] = []
    for i, t in enumerate(raw_tasks, start=1):
        if isinstance(t, dict):
            tasks.append(
                {
                    "step": t.get("step", i),
                    "title": str(t.get("title") or f"Task {i}"),
                    "description": str(t.get("description") or ""),
                }
            )
    if not tasks:
        tasks = _default_tasks()

    sections = raw_plan.get("sections") or _FALLBACK_SECTIONS
    if not isinstance(sections, list) or not sections:
        sections = _FALLBACK_SECTIONS

    return {
        "document_type": document_type,
        "reasoning": reasoning,
        "assumptions": [str(a) for a in assumptions],
        "tasks": tasks,
        "sections": [str(s) for s in sections],
    }


def _default_tasks() -> List[Dict[str, Any]]:
    titles = [
        "Understand request",
        "Identify document type",
        "Decide required sections",
        "Make reasonable assumptions",
        "Generate structured content",
        "Review output",
        "Generate DOCX",
        "Return response",
    ]
    return [{"step": i, "title": title, "description": ""} for i, title in enumerate(titles, start=1)]


def _fallback_plan() -> Dict[str, Any]:
    """Deterministic fallback used only when the LLM is completely unavailable."""
    return {
        "document_type": "Business Report",
        "reasoning": (
            "The planning LLM call failed, so a generic business report structure "
            "is being used as a safe fallback so the pipeline can still complete."
        ),
        "assumptions": [
            "No specific document type could be inferred due to an LLM failure; "
            "defaulting to a general business report structure."
        ],
        "tasks": _default_tasks(),
        "sections": _FALLBACK_SECTIONS,
    }


def plan_to_task_items(plan: Dict[str, Any]) -> List[TaskItem]:
    """Convert the raw plan dict into typed TaskItem models for the API response."""
    return [
        TaskItem(
            step=t["step"],
            title=t["title"],
            description=t.get("description", ""),
            status="pending",
        )
        for t in plan["tasks"]
    ]
