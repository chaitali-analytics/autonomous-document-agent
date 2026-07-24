"""
models.py
Pydantic models describing the request/response contracts for the API.
"""
from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field, field_validator


class AgentRequest(BaseModel):
    """Incoming request body for POST /agent."""

    request: str = Field(..., min_length=1, description="Natural language request from the user")

    @field_validator("request")
    @classmethod
    def request_must_not_be_blank(cls, value: str) -> str:
        if not value or not value.strip():
            raise ValueError("`request` must not be empty or whitespace only.")
        return value.strip()


class TaskItem(BaseModel):
    """A single step in the agent's self-generated execution plan."""

    step: int
    title: str
    description: str = ""
    status: str = "pending"  # pending -> completed | failed


class AgentResponse(BaseModel):
    """Response returned by POST /agent."""

    request_id: str
    original_request: str
    document_type: str
    reasoning: str
    task_list: List[TaskItem]
    assumptions: List[str]
    execution_status: str
    generated_file_path: Optional[str] = None
    download_url: Optional[str] = None
    content_preview: Optional[str] = None
    execution_time_seconds: float
    timestamp: datetime


class ErrorResponse(BaseModel):
    """Standard error envelope returned for handled failures."""

    error: str
    detail: str
