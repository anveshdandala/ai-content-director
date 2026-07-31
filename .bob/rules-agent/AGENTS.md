# Agent Coding Rules (Non-Obvious Only)

- **Always run commands from the service subdirectory** — no root scripts exist.
- AI service venv must be active before running uvicorn: `.\venv\Scripts\Activate.ps1` (PowerShell).
- `ibm-watsonx-ai` is NOT in `requirements.txt` — install manually only when switching to watsonx provider.
- Never call `json.loads()` on raw LLM output — always use `parse_json_response()` from `ai-service/agents/base.py`; it handles markdown fences and brace-extraction fallbacks.
- `OllamaAgent.generate()` silently falls back to the default model on HTTP 404/400/timeout — don't mistake silent fallback for successful model use.
- Backend is ESM (`"type": "module"`) — imports must use `.js` extension even when the file is `.js`.
- The canonical Prisma singleton is `backend/src/config/prisma.js`. `backend/lib/prisma.ts` is an unused duplicate — do not import from it.
- `Generation.userId` is our internal `User.id` (cuid), never Clerk's `sub`. Do not store `clerkId` in `Generation`.
- Frontend proxy (`app/api/[...path]/route.ts`) requires `await context.params` before use — params is a Promise in Next.js 16.
- Clerk middleware file is named `proxy.ts`, not `middleware.ts` — do not create a `middleware.ts`.
- Our JWT key in localStorage is `app_token` (`APP_TOKEN_KEY` in `frontend/lib/auth.ts`) — use that constant, not a hardcoded string.
- `POST /api/auth/sync` is the only endpoint that accepts a Clerk token; all other endpoints require our own JWT.
- Upload endpoint (`POST /api/get-upload-url`) supports two modes: `{ fileName, fileType }` for presigned URL or `{ imageBase64, mimeType }` for direct server-side R2 upload.
- Backend error responses must follow `{ error: true, message: "..." }` — never use a different shape.
- Python Pydantic models: use `Field(alias="camelCase")` + `model_config = {"populate_by_name": True}` for JSON fields that arrive in camelCase.
- RAG import in `guiding_agent.py` is wrapped in `try/except` — adding new KB imports must follow the same pattern so the server starts without ChromaDB installed.
- To add a new CSV dataset to the KB: add a handler function in `KB/ingest.py` and register it in `REPORT_HANDLERS`. Re-run `python KB/ingest.py`; already-ingested files are skipped via `_already_ingested()` (upsert-safe).
- Do not rename the ChromaDB collection `"report"` — it is hardcoded in both `KB/ingest.py` and `KB/retriever.py` and in the `get_relevant_context()` call in `guiding_agent.py`.
