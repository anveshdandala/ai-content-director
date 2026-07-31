## Agent Coding Rules (Non-Obvious Only)

- **Always run commands from the service subdirectory** — no root scripts exist.
- AI service venv must be active before running uvicorn: `.\venv\Scripts\Activate.ps1` (PowerShell).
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

# AGENTS.md

This file provides guidance to agents when working with code in this repository.

## Stack

Three separate services — each must be started independently:

| Service | Dir | Language | Run command |
|---------|-----|----------|-------------|
| Frontend | `frontend/` | Next.js 16 / TypeScript | `npm run dev` (or `pnpm`) |
| Backend | `backend/` | Node.js / Express 5 / ESM | `npm run dev` |
| AI Service | `ai-service/` | Python / FastAPI | `python -m uvicorn main:app --reload` |

> **Always run commands from the service subdirectory**, not the repo root. There is no root-level package.json or Makefile.

## AI Service

- **Activate venv first** (PowerShell): `.\venv\Scripts\Activate.ps1`
- Start: `python -m uvicorn main:app --reload` (from `ai-service/`)
- No test suite — no `pytest` or equivalent configured.
- Default LLM provider is `ollama` (local Granite model). Set `LLM_PROVIDER=watsonx` in `ai-service/.env` to switch to IBM watsonx. Requires `ibm-watsonx-ai` installed separately (not in `requirements.txt`).
- `OllamaAgent` silently falls back to `config.OLLAMA_MODEL` when a named model (e.g. `llava`) returns HTTP 404 or 400 — do not interpret silent fallback as success.
- All LLM JSON parsing goes through `parse_json_response()` in [`agents/base.py`](ai-service/agents/base.py) — never use `json.loads()` directly on model output.
- Separate models can be configured per purpose: `OLLAMA_GENERATION_MODEL` vs `OLLAMA_VALIDATION_MODEL`.

## Agent Architecture

The AI service is structured so each file has one responsibility:

```
ai-service/
├── main.py                       Registers routers, nothing else
├── agents/
│   ├── base.py                   BaseAgent ABC + parse_json_response()
│   ├── llm_client.py             OllamaAgent, GraniteAgent, get_llm_agent() factory
│   ├── context_classifier.py     classify_intent() — infers creator type/platform/goal
│   │                             CREATOR_GUIDANCE + PLATFORM_GUIDANCE + GOAL_GUIDANCE dicts
│   │                             build_context_block() — renders context into prompt block
│   ├── video_analyzer.py         get_frame_count(), extract_key_frames() — pure cv2, no LLM
│   ├── guiding_agent.py          GuidingAgent class only — delegates prompt to prompts/
│   ├── validation_agent.py       ValidationAgent class only — delegates to prompts/ + video_analyzer
│   └── prompts/
│       ├── guide_prompts.py      build_guide_prompt() — format instructions per content type
│       ├── validate_prompts.py   build_critique_prompt(), build_video_review_prompt()
│       └── video_prompts.py      build_frame_prompt(), build_summary_prompt()
└── routes/
    ├── guide.py                  POST /guide — schema + endpoint only
    ├── validate.py               POST /validate — schema + endpoint only
    └── media.py                  get_image_base64(), download_video() — shared I/O utils
```

### Context Classifier

Every request runs `classify_intent()` before any agent. It makes one cheap LLM call and returns:

```python
{
  "creator_type": "filmmaker" | "amv_editor" | "photographer" | "content_creator" | "musician" | "brand" | "educator" | "gamer",
  "content_type": "video_edit" | "original_video" | "photo" | "reel" | "short_film" | "music_video" | "tutorial" | "review",
  "platform":     "tiktok" | "instagram" | "youtube" | "twitter" | "linkedin" | "general",
  "goal":         "grow_audience" | "promote_product" | "artistic_expression" | "educate" | "entertain",
  "tone":         "cinematic" | "casual" | "professional" | "energetic" | "emotional" | "humorous"
}
```

This context is passed to every agent and injected at the top of every prompt via `build_context_block()`. Never ask the user to self-categorise — the classifier detects it from their description.

- `CREATOR_GUIDANCE`, `PLATFORM_GUIDANCE`, `GOAL_GUIDANCE` in `context_classifier.py` are the primary levers for output quality — expand bullet points there, not inside agent files.
- Classifier failures are non-fatal — returns `DEFAULT_CONTEXT` so downstream agents are never blocked.

### Video Analysis

- `video_analyzer.py` handles all cv2 frame extraction. Frame count scales with duration: 4 (≤15s) → 6 (≤30s) → 8 (≤60s) → 12 (≤180s) → 15 (longer).
- `ValidationAgent.run_video()` does three sequential LLM passes: per-frame analysis (with rolling context from prior frames) → holistic summary → standard review shape.
- `opencv-python-headless` is in `requirements.txt`. If not installed, `extract_key_frames()` raises `RuntimeError` immediately with a clear install message.
- Video files are downloaded to a named temp file in `routes/validate.py` and deleted in a `finally` block regardless of outcome.

### Validate endpoint (`POST /validate`)

Accepts three input modes — detected automatically, no UI change needed:

| Payload field | Path taken |
|---------------|------------|
| `videoUrl` present | Downloads video → `run_video()` |
| `imageBase64` present | Decodes/fetches image → `run()` with vision |
| Neither, `draftDescription` only | Text-only critique → `run()` without vision |

Response shape is always the same. Video responses include two extra optional fields: `videoAnalysis` and `frameAnalysis`.

## RAG / Knowledge Base

- `ai-service/KB/` contains a ChromaDB-backed RAG layer used by `GuidingAgent` and `ValidationAgent`.
- **Ingest first**: run `python KB/ingest.py` (from `ai-service/`) before starting the server if trend data should be available. Data CSVs go in `ai-service/KB/data/reports/`.
- Supported CSV formats have named handlers in `REPORT_HANDLERS` in [`KB/ingest.py`](ai-service/KB/ingest.py); unknown CSVs are skipped.
- RAG is **optional and fail-safe** — if `KB/retriever.py` is missing or ChromaDB fails to import, `_RAG_ENABLED` is set to `False` and prompts are sent without context. Retrieval errors at query time are also silently swallowed.
- The ChromaDB collection is named `"report"` and persisted at `ai-service/KB/chroma_db/`. Do not rename the collection without updating both `ingest.py` and `retriever.py`.
- Embeddings use `sentence-transformers` model `all-MiniLM-L6-v2` (downloaded on first run). `pypdf`, `chromadb`, and `sentence-transformers` are now in `requirements.txt`.

## Backend

- ESM modules (`"type": "module"`) — always use `.js` extensions in imports even for `.js` source files.
- Prisma 7 with `@prisma/adapter-pg` (driver adapter pattern) — the `prisma` singleton lives in [`src/config/prisma.js`](backend/src/config/prisma.js), **not** `backend/lib/prisma.ts` (that file is an unused duplicate).
- `npm run build` runs `prisma generate`, not a TypeScript compile.
- Auth uses a **dual-token pattern**: Clerk token → `POST /api/auth/sync` → exchange for our own JWT → all subsequent requests use only our JWT. Clerk is never referenced after sync.
- `Generation.userId` is our internal `User.id` (cuid), NOT the Clerk `clerkId`. `clerkId` is stored only in `User.clerkId` and never forwarded to other tables.
- Cloud storage uses Cloudflare R2 (S3-compatible). Required env vars: `R2_ENDPOINT`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME`, `R2_PUBLIC_URL`.
- `validate.controller.js` forwards `videoUrl`, `platform`, and `contentType` to the AI service — all three are now part of the request body. The 400 guard checks for any of `draftDescription`, `imageBase64`, or `videoUrl`.

## Frontend

- **Read `frontend/AGENTS.md`** — warns that Next.js 16 has breaking API changes vs training data. Check `node_modules/next/dist/docs/` before writing Next.js code.
- `app/api/[...path]/route.ts` is a catch-all proxy to the backend. All browser API calls go through `/api/...` (same origin) — there is no direct browser→backend connection.
- `context.params` in Route Handlers is a `Promise` and must be `await`ed before use (Next.js 16 change).
- Our JWT is stored in `localStorage` under key `app_token` (see `APP_TOKEN_KEY` in [`lib/auth.ts`](frontend/lib/auth.ts)). Server-side Route Handlers read it from the `Authorization` header, not a cookie.
- Clerk middleware is in `frontend/proxy.ts` (not the standard `middleware.ts` name).
- `@/*` path alias maps to `frontend/` root.
- No tests configured.
- Phase 2 upload zone accepts both images (`image/*`) and videos (`video/*`). The component tracks two separate state slots: `p2Image` (URL/base64) for images and `p2VideoUrl` for videos. Only one is ever set at a time.
- `DirectorReview` type in `app/types.ts` includes optional `videoAnalysis` and `frameAnalysis` fields — present only on video validation responses.

## Code Style

**Python (ai-service):**
- Pydantic v2 models for request/response; use `Field(alias=...)` + `model_config = {"populate_by_name": True}` for camelCase→snake_case aliasing.
- Prompt strings live in `agents/prompts/` — never inline prompts in agent class files or route files.
- Agent class files contain orchestration only: call prompt builder → call model → parse response.
- Route files contain HTTP schema and endpoint only: validate → classify → call agent → respond.
- All new agents must extend `BaseAgent` from `agents/base.py` and implement `model_name`, `model_source`, and `generate()`.

**JavaScript (backend):**
- CommonJS is forbidden — ESM only. Never use `require()`.
- Error responses always use shape `{ error: true, message: "..." }`.

**TypeScript (frontend):**
- `strict: true` in tsconfig. No `any` unless unavoidable.
- Tailwind CSS v4 (PostCSS plugin variant) — class syntax may differ from v3.
