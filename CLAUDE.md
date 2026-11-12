# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

ChatHRMS is an internal HR chatbot: a FastAPI backend (SQLite + ChromaDB + MinIO, LangChain/OpenAI-compatible LLM) and a Next.js frontend. User-facing text, LLM prompts and tool docstrings are in Vietnamese; chat answers are rendered bilingual (VI + EN).

## Commands

Backend (run from `backend/`, Python 3.11; conda env defined in `backend/environment.yml`, name `chathrms`):

```bash
cp backend/.env.example backend/.env           # once; Settings also reads a root .env
uvicorn app.main:app --reload --port 8000       # dev server, docs at /docs
pytest tests/ --ignore=tests/test_admin_guardrails.py && pytest tests/test_admin_guardrails.py   # full suite
pytest tests/test_ticket_analytics.py::test_name   # single test
python -m compileall backend                    # syntax check (from repo root)
python scripts/seed_demo_data.py --reset        # wipe DB and load the fixed tester dataset
python scripts/restore_admin.py                 # recreate ADMIN01 and set its password if locked out
```

- `tests/test_admin_guardrails.py` stubs `app.services.ingest_service` in `sys.modules` at import time, so running it in the same session as the agent tests breaks their collection — run it separately as above.
- Run `pytest tests/`, not bare `pytest`: the `backend/test_*.py` files at the backend root are manual scripts that hit the real LLM/DB (and `test_agent.py` imports a name that no longer exists).
- `pytest`, `pytest-asyncio` and `httpx` are only in `environment.yml`, not `requirements.txt` (the Docker image doesn't have them).
- Tests use in-memory SQLite (`sqlite+aiosqlite:///:memory:`) with `Base.metadata.create_all` and seed their own ORM rows; LLM calls are monkeypatched on `app.agent.agent`.

Frontend (run from `frontend/`):

```bash
# .env.local: copy the frontend block of the root .env_example (README's .env.local.example isn't in the repo).
# NEXT_PUBLIC_* vars are baked in at build time.
npm run dev       # next dev --webpack
npm run build     # production build check
npm run lint
```

Full stack: `docker compose up -d --build` (frontend :3000, backend :8000, MinIO :9000/:9001). Ports are overridable via a root `.env` (`FRONTEND_PORT`, `BACKEND_PORT`). `./run_all_server [--backend-only|--frontend-only]` starts both on a host without Docker.

The remote is the private GitHub repo `HoangTechCS-AIE/TTDN`. There is no CI: nothing builds, tests or deploys on push. Deploy by running `deploy/server/deploy.sh` on the server (README "Deploy lên server").

## Architecture

### Chat request flow

`POST /api/chat` (`app/routers/chat.py`, multipart form; an optional `.docx` attachment is parsed to text and appended to the message) → `process_chat` in `app/agent/agent.py`. `process_chat` runs in this order and returns on the first match:

1. **Pending-workflow handling** — confirm/decline of a ticket draft from the previous turn.
2. **Rule-based shortcuts** (`app/agent/intents.py`, keyword sets): salary questions are refused, contract questions, leave/missing-check-in ticket requests, and employee self-info — all answered without the tool-calling LLM.
3. **LLM tool-calling loop** (max `MAX_TOOL_CALL_ROUNDS`) over `ALL_TOOLS` in `app/agent/tools.py`.
4. **Fallbacks** when the LLM is unreachable, times out, or returns empty: lexical policy search, summarizing the last tool result, or a canned "AI unavailable" response. The endpoint is probed before the first call.

`process_chat` also fills a `trace` out-param: every exit sets `trace["route"]` (`rule:*`, `llm`, `tool`, `fallback:*`) and every LLM tool call is appended to `trace["tools"]`. `trace["context"]` collects every policy search result of the request (through the `retrieved_context` ContextVar in `rag_service.py`, so fallbacks are covered too); the eval portal judges Groundedness against it. The router adds `duration_ms` and returns it as `ChatResponse.trace`, which the external tester tool (private repo https://github.com/MyDuyen1111/chatbot-test-tool, whose README documents this contract) uses for its metrics — keep the two in sync when changing routes or tools. A new exit from `process_chat` must set a route; `tests/test_chat_trace.py` covers this.

The response is `{"response": str, "tool_call": dict | None}`; `tool_call` drives generative UI in the frontend (`type: "form"` → `TicketForm`, chart payloads → `InlinePieChart`), see `ToolCall` in `frontend/src/lib/api.ts`.

### Tools return plans, not data

Most LangChain tools do **not** query the database. They normalize the LLM's arguments into a typed plan and return it as a sentinel-prefixed string (e.g. `__TICKET_ANALYTICS_QUERY__…`, `__TICKET_WORKFLOW__…`). `process_chat` parses each tool result with the matching `parse_*_result` and, on a hit, short-circuits to an async service in `app/services/` that runs the query with `requester_employee_id` / `requester_role`. **Access control is enforced in those services**, not in the tool or prompt — non-admins are limited to their own data.

Each capability is a pair:
- `app/agent/<feature>.py` — sentinel, plan dataclass, `normalize_*_payload`, `build_*_result`, `parse_*_result`
- `app/services/<feature>_service.py` — `run_*_query(db, requester_employee_id, requester_role, plan)` returning the chat response dict

Adding a capability means: a plan module, a service, a `@tool` in `tools.py` added to `ALL_TOOLS`, and a parse/dispatch branch in `process_chat`. Tool docstrings are the LLM's instructions — keep valid enum values and scope rules in them.

Only `search_hr_policy` (RAG) and `inspect_hrms_schema` return content directly to the LLM.

### Ticket workflows across turns

Leave and missing-check-in requests are two-step: the agent replies with a confirmation message that embeds `[[PENDING_TICKET:<base64 json>]]` (`app/agent/ticket_workflows.py`). That text is persisted in chat history; on the next turn `extract_pending_ticket_workflow` reads it back, and a confirmation returns the form `tool_call`. The marker is stripped before history is sent to the LLM. The form is submitted to `POST /api/tickets/`; admins review via `PATCH /api/tickets/{id}/status`.

### Policy RAG

- On startup (`lifespan` in `app/main.py`) `ensure_policy_index_synced()` indexes `.docx` files from `publics/` plus admin uploads (`backend/data/uploaded_docs`, mirrored to MinIO when configured) into Chroma.
- Re-indexing is skipped when `policy_index_state.json` in the Chroma dir (file list + embedding backend signature) matches; change the embedding provider and it rebuilds.
- `EMBEDDING_PROVIDER=local` uses Chroma's built-in ONNX MiniLM (no API needed); `openai` uses the `OPENAI_EMBEDDING_*` vars.
- `search_policies` in `rag_service.py` is hybrid: vector + accent-insensitive lexical scoring merged with RRF; the lexical path alone is the offline fallback.

### Auth and data

- Login (`POST /api/auth/login`) takes `employee_code` + `password` and issues a JWT whose `sub` is the employee code. Passwords are PBKDF2 hashes from `app/auth/passwords.py` (stdlib only, so scripts can import it); `employees.password_hash IS NULL` means the account cannot log in until an admin sets one. `get_current_user` / `require_admin` in `app/auth/middleware.py` are the FastAPI dependencies.
- Schema is created with `create_all` on startup; there are no migrations — new columns on existing tables must be added by hand in `add_missing_columns` (`app/models/database.py`). The only seed is `scripts/seed_demo_data.py`: deterministic, fixed dates in Sep–Nov 2026, so tester test cases can assert exact answers — keep it that way when editing it. Otherwise employees are created through the admin API, which refuses to delete your own account or to delete/downgrade the last admin (`tests/test_admin_guardrails.py`).
- `app/models/schemas.py` holds both SQLAlchemy ORM models and Pydantic request/response schemas.

### Frontend

Next.js App Router with three pages: `/` (login), `/chat`, `/admin` (tabbed: `components/admin/*`). All backend calls go through `src/lib/api.ts`, which derives the API base from `NEXT_PUBLIC_API_URL` or, if blank, `<current hostname>:NEXT_PUBLIC_API_PORT`. The JWT lives in `localStorage` (`chathrms_token`). Shared enums/labels (roles, ticket types/statuses) are in `src/lib/hrms-domain.ts` and must match backend `RoleEnum` / `TicketTypeEnum` / `TicketStatusEnum`.

`frontend/CLAUDE.md` applies inside `frontend/`: this is Next.js 16 with breaking changes — read the relevant guide in `frontend/node_modules/next/dist/docs/` before writing Next.js code.
