# AI Creative Director — A Human-Centered Creative Assistant

> AI should amplify human creativity, not replace it.

Submission for the **July Challenge: Reimagine Creative Industries with AI**.

---

## 1. Problem Statement

Most AI creative tools generate finished content directly — images, captions, videos —
which saves time but takes creative ownership away from the creator. Creators don't
always want AI to make their content for them. Often what they actually need is:

1. Guidance on **what to create and how to structure it**, before they start.
2. Honest feedback on **whether the finished piece is ready to publish**, before they post it.

Existing tools solve neither of these well. They either generate content outright, or
say nothing at all until the user goes looking for tips elsewhere.

---

## 2. Solution Description

**AI Creative Director** is a two-phase creative assistant that sits *around* the
creative process instead of inside it.

- **Phase 1 — Creative Guide.** The user describes an idea (e.g. "I want to post a
  motivational fitness reel"). The AI classifies their intent, infers their creator type
  and goal, then returns a structured creative plan — visual style, shot list, hook ideas,
  story structure, music suggestions, and platform-specific notes. The AI never generates
  the actual image, video, or caption. The user creates the content themselves, using the
  plan as a brief.

- **Phase 2 — Creative Validation & Publishing Assistant.** The user uploads their
  finished draft (image or video). The AI reviews it like an experienced creative director —
  composition, lighting, hook effectiveness, pacing — and returns actionable feedback,
  caption options, hashtags, and posting-time suggestions. For videos, it analyses the
  content frame-by-frame before giving a holistic verdict.

At every step, the human makes the content and the final call. The AI's job is to make
that human better-informed, not to replace their decisions.

---

## 3. AI Approach

### Models & Infrastructure

| Component | Role |
|-----------|------|
| **IBM Granite (text)** | Powers the intent classifier, creative guide agent, and validation agent |
| **Meta llama** | Powers per-frame video analysis and image critique |
| **IBM Granite Embedding** | Powers the RAG knowledge layer (trend data, platform best practices) |
| **watsonx** | lets us access these models or we can also choose other hoasted models |
| **ChromaDB** | Local vector store for RAG retrieval |

### Agent Architecture

The system is built around four focused agents, each with a single responsibility:

1. **Context Classifier** (`agents/context_classifier.py`) — runs first on every request.
   Infers `creator_type`, `platform`, `goal`, and `tone` from the user's free-text input.
   Returns a context dict injected into every downstream agent prompt. Never asks the user
   to self-categorise — it detects it.

2. **Guiding Agent** (`agents/guiding_agent.py`) — generates the Phase 1 creative brief.
   Prompt adapts per content type (Video/Reel, Image, Carousel, Infographic, Interactive
   Story) and per creator type (filmmaker, AMV editor, photographer, brand, educator, etc.).

3. **Validation Agent** (`agents/validation_agent.py`) — runs Phase 2 critique.
   - *Image/text path*: single vision call with RAG-grounded posting strategy.
   - *Video path*: multi-frame sequential analysis (frame count scales with duration:
     4 frames for ≤15s up to 15 frames for long-form) followed by a holistic summary,
     then a standard scores/feedback/captions pass.

4. **Video Analyzer** (`agents/video_analyzer.py`) — pure cv2 utility. Extracts
   evenly-spaced key frames from a video file. No LLM logic — just file I/O and sampling.

### File Structure

```
ai-service/
├── main.py
├── agents/
│   ├── base.py                   BaseAgent ABC + parse_json_response
│   ├── llm_client.py             OllamaAgent, GraniteAgent, get_llm_agent()
│   ├── context_classifier.py     Intent classification + creator/platform guidance dicts
│   ├── video_analyzer.py         cv2 frame extraction (no LLM)
│   ├── guiding_agent.py          GuidingAgent orchestration only
│   ├── validation_agent.py       ValidationAgent orchestration only
│   └── prompts/
│       ├── guide_prompts.py      build_guide_prompt() + per-format instructions
│       ├── validate_prompts.py   build_critique_prompt() + build_video_review_prompt()
│       └── video_prompts.py      build_frame_prompt() + build_summary_prompt()
└── routes/
    ├── guide.py                  POST /guide
    ├── validate.py               POST /validate
    └── media.py                  get_image_base64(), download_video() shared utils
```

---

## 4. Selected Challenge Theme

Reimagine Creative Industries with AI — specifically the **personalized creative
assistant** / **AI creative partner** solution areas: using AI to help people create
faster and better while preserving their creative ownership, rather than generating
content on their behalf.

---

## 5. Links

- **Demo video: https://youtu.be/e1MI11TeYdg**
- **Project submission page:**
- **GitHub repo: https://github.com/anveshdandala/creative-director/tree/demo-clean** 
---

## 6. Running the Project

### First-Time Setup

Do these steps in order from a fresh clone. The project is split into 3 separate apps, so commands must be run inside the matching folder.

1. Install Node.js 22+ and Python 3.11+.
2. Create the env files by copying the examples:
   - `backend/.env.example` → `backend/.env`
   - `ai-service/.env.example` → `ai-service/.env`
   - create `frontend/.env.local` with the frontend keys from the table below
3. Fill in the real secrets and URLs for Clerk, Prisma/Postgres, R2, and watsonx/Ollama.
4. Install dependencies in each service folder:
   - `cd backend && npm install`
   - `cd frontend && npm install`
   - `cd ai-service && python -m venv venv`
   - `cd ai-service && .\venv\Scripts\Activate.ps1`
   - `cd ai-service && pip install -r requirements.txt`
5. Start the services from their own folders, not from the repo root.

### Prerequisites

- Node.js 22+
- Python 3.11+
- PostgreSQL (or a hosted Neon/Supabase instance)
- Ollama running locally **or** IBM watsonx credentials

### Start Order

Start the services in this order so each one can reach the next:

1. AI service on port `8000`
2. Backend on port `5000`
3. Frontend on port `3000`

### AI Service

```powershell
cd ai-service
python -m venv venv                  # first time only, if venv does not exist
.\venv\Scripts\Activate.ps1         # activate venv
pip install -r requirements.txt      # first time only
python KB/ingest.py                  # first time only — loads trend data into ChromaDB
python -m uvicorn main:app --reload  # start on :8000
```

### Backend

```bash
cd backend
npm install        # first time only
npm run build      # runs prisma generate
npm run dev        # start on :5000
```

Important backend notes:

- Run `npm run build` before the first `npm run dev` so Prisma generates its client.
- Use `backend/.env`, not `frontend/.env.local`, for `CLERK_PUBLISHABLE_KEY`, `DATABASE_URL`, `JWT_SECRET`, and the R2 values.
- If you see a Clerk token 401 after changing secrets, sign out and sign in again so the app stores a fresh JWT.

### Frontend

```bash
cd frontend
npm install        # first time only
npm run dev        # start on :3000
```

Important frontend notes:

- `next` is installed by `npm install`; if `next` is missing, reinstall dependencies inside `frontend/`.
- The frontend reads `NEXT_PUBLIC_BACKEND_URL` from `frontend/.env.local` and proxies all API calls through `/api/...`.

### Environment variables

| Service | File | Key vars |
|---------|------|----------|
| AI Service | `ai-service/.env` | `LLM_PROVIDER`, `WATSONX_MODEL_ID`, `WATSONX_GENERATION_MODEL_ID`, `WATSONX_VALIDATION_MODEL_ID`, `OLLAMA_HOST`, `OLLAMA_MODEL`, `OLLAMA_GENERATION_MODEL`, `OLLAMA_VALIDATION_MODEL`, `WATSONX_API_KEY`, `WATSONX_PROJECT_ID` |
| Backend | `backend/.env` | `CLERK_PUBLISHABLE_KEY`, `CLERK_SECRET_KEY`, `FRONTEND_URL`, `AI_SERVICE_URL`, `DATABASE_URL`, `JWT_SECRET`, `R2_ENDPOINT`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET_NAME`, `R2_PUBLIC_URL` |
| Frontend | `frontend/.env.local` | `NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY`, `CLERK_SECRET_KEY`, `NEXT_PUBLIC_BACKEND_URL` |

### Common Gotchas

- Do not run `npm run dev` from the repo root. Each app has its own `package.json`.
- If the backend fails with Prisma errors, run `cd backend && npm run build` once after `npm install`.
- If validate returns image/model errors, the AI service uses Ollama vision for image inputs and watsonx for text-only critique.
- If a service says an env variable is missing, confirm you copied the example file into the correct folder and restarted that service.
