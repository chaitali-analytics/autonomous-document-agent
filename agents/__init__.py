"""
agents package
Exposes the high-level `run_agent` orchestration function that ties the
Planner, Executor, and Document Generator together into a single
end-to-end autonomous pipeline:

    User Request
        -> Planner LLM (execution plan, no hardcoded workflow)
        -> Executor (content generation + reflection/self-check)
        -> Document Generator (.docx)
        -> Structured API response
"""
from __future__ import annotations

import os
import time
from datetime import datetime
from typing import Any, Dict

import planner
import executor

from document_generator import DocumentGenerationError, build_docx
from models import AgentResponse
from utils import logger, new_request_id

__all__ = ["run_agent"]


def run_agent(user_request: str) -> AgentResponse:
    """
    Run the full autonomous agent pipeline for a single user request.

    1. Planner generates a request-specific execution plan (task list,
       document type, assumptions, section structure) - no fixed template.
    2. Executor generates content for each section, then runs a
       Reflection / Self-Check pass that critiques and improves the draft.
    3. Document Generator writes the final, professionally formatted .docx.
    4. The structured API response is assembled and returned.

    Failures at any stage are caught and reflected in `execution_status`
    and the task list rather than crashing the whole pipeline; the caller
    (app.py) is still responsible for translating unexpected exceptions
    into HTTP error responses.
    """
    request_id = new_request_id()
    start_time = time.perf_counter()
    logger.info("[%s] New agent run for request: %.80s", request_id, user_request)

    plan: Dict[str, Any] = planner.generate_plan(user_request)
    task_items = planner.plan_to_task_items(plan)

    execution_status = "success"
    generated_path = None
    download_url = None
    content_preview = None

    try:
        content = executor.generate_content(user_request, plan)
        generated_path = build_docx(content, plan["document_type"], user_request)
        task_items = executor.mark_tasks_completed(task_items)
        content_preview = _build_preview(content)
        download_url = f"/agent/download/{os.path.basename(generated_path)}"
    except DocumentGenerationError as exc:
        logger.error("[%s] Document generation failed: %s", request_id, exc)
        execution_status = "failed"
        task_items = executor.mark_tasks_failed(task_items)
        content_preview = f"Execution failed during document generation: {exc}"

    elapsed = time.perf_counter() - start_time

    return AgentResponse(
        request_id=request_id,
        original_request=user_request,
        document_type=plan["document_type"],
        reasoning=plan["reasoning"],
        task_list=task_items,
        assumptions=plan["assumptions"],
        execution_status=execution_status,
        generated_file_path=generated_path,
        download_url=download_url,
        content_preview=content_preview,
        execution_time_seconds=round(elapsed, 3),
        timestamp=datetime.now(),
    )


def _build_preview(content: Dict[str, Any], max_chars: int = 600) -> str:
    """Build a short human-readable preview of the generated content."""
    parts = [content.get("title", "")]
    for section in content.get("sections", [])[:3]:
        heading = section.get("heading", "")
        snippet = section.get("content", "")[:200]
        parts.append(f"\n\n{heading}\n{snippet}")
    preview = "".join(parts)
    return preview[:max_chars] + ("..." if len(preview) > max_chars else "")
