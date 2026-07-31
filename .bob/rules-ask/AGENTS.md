# Ask Mode Context (Non-Obvious Only)

- The AI service does **not** use LangChain despite the README mentioning it — orchestration is hand-rolled in `agents/guiding_agent.py` and `agents/validation_agent.py`.
- `backend/lib/prisma.ts` exists but is never imported — the real singleton used by all controllers is `backend/src/config/prisma.js`.
- Authentication has two layers: Clerk (sign-in UI only) and our own JWT (all API calls). After `POST /api/auth/sync`, Clerk is never referenced again in any request flow.
- `frontend/proxy.ts` is the Clerk middleware (confusingly named — it is not an HTTP proxy). The actual HTTP proxy to the backend is `frontend/app/api/[...path]/route.ts`.
- `OLLAMA_GENERATION_MODEL` and `OLLAMA_VALIDATION_MODEL` allow different Ollama models per task; they both fall back to `OLLAMA_MODEL` if unset.
- The watsonx `GraniteAgent` uses dynamic imports (`from ibm_watsonx_ai...` inside methods) to avoid import errors when running with Ollama.
- No test suite exists in any of the three services.
- `GuidingAgent` has RAG augmentation that is entirely optional — when `KB/retriever.py` is importable and ChromaDB has data, the guide prompt is prefixed with retrieved trend chunks. When unavailable or empty, it silently falls back to the unaugmented prompt. `ValidationAgent` has no RAG layer.
- `ai-service/KB/chroma_db/` is the persisted vector store; it is populated by running `python KB/ingest.py` separately before the server starts. The server itself never writes to it.
