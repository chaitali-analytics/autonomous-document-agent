"""
app.py
FastAPI application entrypoint.

Endpoints:
  POST /agent                       - run the autonomous agent end-to-end
  GET  /agent/download/{filename}   - download a previously generated .docx
  GET  /health                      - health check

Run with:
    uvicorn app:app --reload
"""
from __future__ import annotations

import os

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse

from agents import run_agent
from config import settings
from document_generator import DocumentGenerationError
from llm import LLMError, MissingAPIKeyError
from models import AgentRequest, AgentResponse, ErrorResponse
from utils import logger

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "An autonomous AI agent that plans, executes, and produces a "
        "professional Word (.docx) document from a natural language request. "
        "Architecture: Planner LLM -> Task List -> Executor "
        "(content generation + reflection/self-check) -> DOCX -> API response."
    ),
)


@app.get("/health", tags=["Monitoring"], summary="Liveness/readiness check")
def health_check() -> dict:
    """Simple health check. Also reports whether GROQ_API_KEY is configured."""
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "model": settings.groq_model,
        "groq_api_key_configured": bool(settings.groq_api_key),
    }


@app.post(
    "/agent",
    response_model=AgentResponse,
    responses={
        422: {"model": ErrorResponse, "description": "Invalid or empty request body"},
        500: {"model": ErrorResponse, "description": "Server misconfiguration or internal error"},
        502: {"model": ErrorResponse, "description": "The LLM provider failed"},
    },
    tags=["Agent"],
    summary="Run the autonomous document-generation agent",
)
def run_agent_endpoint(payload: AgentRequest) -> AgentResponse:
    """
    Accept a natural language request, autonomously plan and execute the
    steps required to satisfy it, and return the generated task list,
    assumptions, execution status, and a link to the generated .docx file.
    """
    try:
        return run_agent(payload.request)
    except MissingAPIKeyError as exc:
        logger.error("Missing Groq API key: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Server misconfiguration: {exc}",
        ) from exc
    except LLMError as exc:
        logger.error("LLM error while running agent: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"The language model service failed: {exc}",
        ) from exc
    except DocumentGenerationError as exc:
        logger.error("Document generation error: %s", exc)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Document generation failed: {exc}",
        ) from exc
    except Exception as exc:  # noqa: BLE001 - final safety net
        logger.exception("Unexpected error while running agent")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Unexpected server error: {exc}",
        ) from exc


@app.get(
    "/agent/download/{filename}",
    tags=["Agent"],
    summary="Download a previously generated .docx file",
)
def download_document(filename: str):
    """Download a previously generated .docx file by filename."""
    safe_name = os.path.basename(filename)  # prevent path traversal
    filepath = os.path.join(settings.generated_docs_dir, safe_name)
    if not os.path.isfile(filepath):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found.")
    return FileResponse(
        filepath,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename=safe_name,
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Return a clean JSON error envelope for invalid/empty requests instead of FastAPI's default."""
    logger.warning("Request validation failed: %s", exc.errors())
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={"error": "ValidationError", "detail": str(exc.errors())},
    )
