# Plan Mode Architecture Rules (Non-Obvious Only)

## Request Flow
Browser → Next.js catch-all proxy (`/api/[...path]`) → Express backend → FastAPI AI service

- Frontend never calls the backend or AI service directly from the browser.
- The proxy injects our JWT (`Authorization: Bearer <app_token>`) automatically from localStorage.

## Auth Architecture
Clerk (UI/session) is decoupled from all API authorization:
1. `POST /api/auth/sync` — verifies Clerk token, upserts `User` row, returns our JWT.
2. All subsequent requests carry only our JWT; `authenticate` middleware validates it via `jsonwebtoken`.
3. `clerkId` is stored in `User` table but never read after the sync step.

## LLM Provider Switching
Provider is controlled by `LLM_PROVIDER` env var in `ai-service/.env`:
- `"ollama"` (default): uses local Ollama; models configured per `OLLAMA_GENERATION_MODEL` / `OLLAMA_VALIDATION_MODEL`.
- `"watsonx"`: uses IBM Granite 3.3 8B Instruct via `ibm-watsonx-ai` (must be installed separately).
- Adding a new provider: subclass `BaseAgent`, implement `model_name`, `model_source`, `generate()`, register in `get_llm_agent()` factory in `llm_client.py`.

## Data Model Constraints
- `Generation.input` and `Generation.output` are JSON-encoded strings (not JSON columns) — always serialize with `JSON.stringify` / `json.dumps` before writing.
- `Generation.type` is a free string but only `"guide"` and `"validate"` are used.
- `cloudStorage` model has no foreign key to `User` (intentional — `userId` is a plain string field).

## Cloud Storage
Images are stored on Cloudflare R2 (not AWS S3, despite the AWS SDK). Public URL is assembled as `R2_PUBLIC_URL + "/" + key`.

## RAG Layer
- RAG only augments `GuidingAgent` (guide flow). `ValidationAgent` has no retrieval step.
- The guide prompt conditionally prepends a `context_block` only when `_RAG_ENABLED=True` AND ChromaDB returns non-empty chunks. The JSON output schema is unchanged regardless.
- `KB/ingest.py` must be run as a one-off script (`python KB/ingest.py`) to populate ChromaDB before the server starts. The FastAPI server itself is read-only with respect to the vector store.
- `_already_ingested()` checks by `source` metadata field — re-running ingest on the same CSV files is safe (upsert, not duplicate).
- `sentence-transformers` downloads `all-MiniLM-L6-v2` on first run; this requires internet access and ~90 MB of disk space. Factor this into environment setup.
