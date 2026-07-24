# Autonomous Document Agent

![Python](https://img.shields.io/badge/Python-3.10+-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-REST%20API-green)
![Groq](https://img.shields.io/badge/LLM-Groq-orange)
![License](https://img.shields.io/badge/License-MIT-blue)

An autonomous AI-powered document generation system built using a
Planner–Executor architecture, FastAPI, and Groq LLM.

The agent accepts a natural language request, autonomously generates an execution plan, creates structured business documents section-by-section, performs a self-reflection pass to improve quality, and exports the final output as a professionally formatted Microsoft Word (.docx) document.

---

## 1. Project Overview

Given a request like *"Create a project proposal for an AI customer support
chatbot"*, the agent:

1. Understands the request.
2. Decides what type of document is needed (proposal, report, meeting
   minutes, technical design, SOP, etc.) — this is **not hardcoded**, an LLM
   call decides it per request.
3. Generates its own step-by-step execution plan (a TODO list).
4. Executes that plan: Generates the document one section at a time, maintaining context from previously generated sections to reduce repetition and improve coherence.
5. Performs a Reflection / Self-Check pass that reviews the entire draft for:

• duplicated ideas
• inconsistent terminology
• unsupported facts
• repeated paragraphs
• formatting issues

before producing the final document.

6. Renders the final content into a professional `.docx` file.
7. Returns a structured JSON response with the plan, assumptions, execution
   status, and a link to download the document.

## Features

- Autonomous Planner–Executor architecture
- Dynamic execution planning
- Automatic document type detection
- Section-by-section document generation
- Reflection / Self-Check
- Professional Word (.docx) export
- Structured JSON API
- Error handling and fallback logic
- FastAPI REST API
- Swagger UI

---

## 2. Architecture

```
                 User Request
                      |
                      v
              +---------------+
              |  Planner LLM  |   <-- decides document type, reasoning,
              +---------------+       assumptions, task list, sections
                      |
                      v
                 Task List (TODO)
                      |
                      v
              +---------------+
              |    Executor   |   <-- generates section content (LLM)
              +---------------+       then reflects on & improves it (LLM)
                      |
                      v
            Reviewed / Improved Content
                      |
                      v
              +------------------+
              | Document Builder |  <-- python-docx
              +------------------+
                      |
                      v
                 generated_docs/*.docx
                      |
                      v
                API JSON Response
```

This is a **Planner -> Executor** design: the Planner LLM call is
responsible for *deciding what to do*, and never hardcodes a fixed workflow
per document type. The Executor is responsible for *doing it* and for
critiquing its own output before it becomes the final document.

---

## 3. Folder Structure

```
├── app.py                 # FastAPI app: routes, exception handling
├── config.py               # Environment-driven settings
├── llm.py                  # Reusable Groq API client wrapper
├── planner.py               # Planner: LLM-generated execution plan
├── executor.py              # Executor: content generation + reflection
├── document_generator.py    # python-docx document builder
├── prompts.py                # All LLM prompt templates
├── models.py                  # Pydantic request/response models
├── utils.py                    # Logging, IDs, filenames, retry/timing helpers
├── requirements.txt
├── README.md
├── .env.example
├── generated_docs/            # Output .docx files land here
└── agents/
    └── __init__.py             # run_agent() orchestration (Planner+Executor+Doc)
```

---

## 4. Installation

Requires Python 3.10+.

```bash
cd project
git clone https://github.com/chaitali-analytics/autonomous-document-agent.git

cd autonomous-document-agent/project

python -m venv venv
```

Activate the virtual environment:

```bash
# macOS / Linux
source venv/bin/activate

# Windows (PowerShell)
venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## Tech Stack

- Python 3.11.4
- FastAPI
- Groq API
- Llama 3.3 70B
- Pydantic
- python-docx
- Uvicorn
- REST API

---

## 5. Environment Variables

Copy the example file and add your own Groq API key (free tier available at
https://console.groq.com/keys):

```bash
cp .env.example .env
```

| Variable                | Required | Default                     | Description                                  |
|-------------------------|----------|------------------------------|-----------------------------------------------|
| `GROQ_API_KEY`           | Yes      | —                             | Your Groq API key                             |
| `GROQ_MODEL`             | No       | `llama-3.3-70b-versatile`     | Groq model to use                             |
| `GROQ_TIMEOUT_SECONDS`   | No       | `30`                          | Per-request timeout to Groq                   |
| `MAX_RETRIES`            | No       | `2`                           | Retry attempts on transient Groq errors       |
| `GENERATED_DOCS_DIR`     | No       | `generated_docs`              | Where generated `.docx` files are written     |
| `LOG_LEVEL`              | No       | `INFO`                        | Python logging level                          |

If `GROQ_API_KEY` is missing, the app still starts (so `/health` and
`/docs` work), but `POST /agent` returns a clear `500` error explaining the
missing key.

---

## 6. How to Run

```bash
uvicorn app:app --reload
```

The API will be available at `http://127.0.0.1:8000`.

- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`
- Health check: `http://127.0.0.1:8000/health`

---

## 7. API Example

### Standard business request

```bash
curl -X POST http://127.0.0.1:8000/agent \
  -H "Content-Type: application/json" \
  -d '{"request": "Create a project proposal for an AI customer support chatbot."}'
```

### Complex / ambiguous request

```bash
curl -X POST http://127.0.0.1:8000/agent \
  -H "Content-Type: application/json" \
  -d '{"request": "We need something for the leadership team about our new internal tool, cover the important stuff, keep it fairly short but make sure engineering and legal both feel represented."}'
```

Example response shape:

```json
{
  "request_id": "b3f1c2...",
  "original_request": "Create a project proposal for an AI customer support chatbot.",
  "document_type": "Project Proposal",
  "reasoning": "The user is asking for a formal proposal to justify building an AI chatbot for customer support...",
  "task_list": [
    {"step": 1, "title": "Understand request", "description": "...", "status": "completed"},
    {"step": 2, "title": "Identify document type", "description": "...", "status": "completed"}
  ],
  "assumptions": [
    "No specific budget was given, so a reasonable mid-size project budget is assumed."
  ],
  "execution_status": "success",
  "generated_file_path": "/absolute/path/generated_docs/project-proposal-ai-customer-support_20260101_101500.docx",
  "download_url": "/agent/download/project-proposal-ai-customer-support_20260101_101500.docx",
  "content_preview": "AI Customer Support Chatbot Proposal\n\nExecutive Summary\n...",
  "execution_time_seconds": 6.482,
  "timestamp": "2026-01-01T10:15:06.123456"
}
```

Download the generated file:

```bash
curl -O http://127.0.0.1:8000/agent/download/<filename-from-response>.docx
```

---

## 8. Swagger

Interactive API docs are auto-generated by FastAPI at `/docs` (Swagger UI)
and `/redoc` (ReDoc) — no extra setup required.

---

## 9. How Planning Works

`planner.py` sends the user's raw request to the Groq LLM with a system
prompt (`prompts.PLANNER_SYSTEM_PROMPT`) instructing it to return **JSON**
containing:

- `document_type` — decided per request, not hardcoded.
- `reasoning` — a short explanation of how the LLM interpreted the request.
- `assumptions` — reasonable assumptions made about missing/ambiguous info.
- `tasks` — a step-by-step TODO list specific to this request.
- `sections` — the section headings the final document should have.

`planner._validate_and_normalize` defensively fills in any missing fields
so a slightly malformed LLM response never crashes the pipeline, and
`planner._fallback_plan` provides a fully deterministic plan if the LLM is
completely unreachable, so the API can still degrade gracefully instead of
failing outright.

---

## 10. Engineering Improvement (Mandatory)

## Engineering Improvements

The agent combines three complementary engineering improvements:

### 1. Multi-Step Planning

The Planner first determines:

- document type
- assumptions
- execution tasks
- section structure

instead of directly generating the document.

---

### 2. Section-by-Section Generation

Instead of asking the LLM to generate an entire document in one request, the Executor generates each section individually.

Each section receives:

- original request
- assumptions
- previous section headings
- previous section context

This greatly reduces repetition and improves logical flow.

---

### 3. Reflection / Self-Check

Once all sections are assembled, the complete document is reviewed by the LLM.

The reflection stage checks for:

- duplicated content
- inconsistent terminology
- unsupported facts
- formatting issues
- weak transitions

before producing the final document.

**Why this combination:** planning alone tells the agent *what* to build,
but a single-pass LLM generation of business content is often uneven in
quality section-to-section. Adding a self-check pass meaningfully raises
output quality with only one extra LLM call, while keeping the system
single-agent and easy to reason about (vs. a more complex multi-agent
critique loop).

Both pieces degrade gracefully: if the LLM fails during planning, a
deterministic fallback plan is used; if it fails during content generation
or reflection, the pipeline keeps the best content it already has rather
than failing the whole request.

---

## 11. Error Handling

| Failure                         | Behavior                                                                 |
|----------------------------------|---------------------------------------------------------------------------|
| Empty / invalid request body     | `422` with a structured `ErrorResponse` JSON body                        |
| Missing `GROQ_API_KEY`           | `500` with a clear "server misconfiguration" message                     |
| Groq API timeout / connection error | Retried automatically (`MAX_RETRIES`); if still failing, `502` for planning-critical failures, or a graceful fallback plan/content for non-critical stages |
| Malformed LLM JSON output        | Caught, logged, and normalized/defaulted rather than crashing            |
| `.docx` generation failure       | Wrapped in `DocumentGenerationError`, reported as `500` with detail, and reflected in `execution_status: "failed"` |
| Unexpected exception             | Caught by a final safety-net handler in `app.py`, returns `500`          |

---

## 12. Deployment

This app is a standard ASGI application and can be deployed like any
FastAPI service:

- **Container**: wrap in a `Dockerfile` using `uvicorn app:app --host 0.0.0.0 --port 8000` (or `gunicorn -k uvicorn.workers.UvicornWorker`).
- **Platforms**: Render, Railway, Fly.io, AWS ECS/Fargate, Azure Container Apps, or a plain VM all work fine.
- **Storage**: `generated_docs/` is local disk — for multi-instance deployments, point `GENERATED_DOCS_DIR` at a shared volume or swap the download endpoint for object storage (S3/GCS).
- **Secrets**: set `GROQ_API_KEY` via the platform's secret manager rather than committing `.env`.

---

## 13. Future Improvements

- [ ] Retrieval-Augmented Generation (RAG)
- [ ] Conversation Memory
- [ ] PDF Export
- [ ] Multi-Agent Review
- [ ] Citations & References
- [ ] Streaming Responses
- [ ] Docker Support
- [ ] Cloud Deployment

---

## License

This project is released under the MIT License.

---

## Author

Chaitali Jadhav

M.Sc. Bioinformatics
Machine Learning Engineer
Data Science | AI | NLP | Autonomous AI Agents