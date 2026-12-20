# Andaaz Se

> Recipes aren't just measured. They're felt, seen, and passed down.

Record or upload a family cooking session (Hindi, English or Hinglish) and get a structured,
beginner-friendly recipe, with every step tied back to the moment in the recording.

## Run it

**Backend** (Python 3.11+)
```
cd backend
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # macOS/Linux: cp .env.example .env
uvicorn app.main:app --reload --port 8000
```
API docs: http://localhost:8000/docs

**Frontend** (Node 18+)
```
cd frontend
npm install
npm run dev
```
Open the URL it prints (usually http://localhost:5173). Vite proxies `/api` to port 8000.

**Tests** (no keys or network needed): from `backend`, run
`python -m tests.test_agents` and `python -m tests.test_substitutions`.

## Processing modes

The Processing page shows which mode ran.

| Mode | When | What happens |
|---|---|---|
| `live_strands` | `OPENAI_API_KEY` set and the Strands SDK installed | Five Strands agents run |
| `hybrid_openai` | key set, Strands unavailable | same agents through the OpenAI SDK |
| `demo` | no key | grounded fallback: real frames and metadata, no invented quantities |

Set `OPENAI_API_KEY` in `backend/.env` for real Whisper transcription and LLM extraction.
MongoDB and S3 are optional; without them recipes use `backend/data/store` and uploads use `backend/data/uploads`.

## The five agents (`backend/app/agents`)

1. **Transcription**: Whisper plus Hinglish rendering, English gloss, speaker and chatter flags. Original text is never altered.
2. **Cooking action recognition**: a vision model reads sampled OpenCV keyframes.
3. **Timeline alignment**: matches speech to frames; timing caps the confidence, weak matches are flagged.
4. **Recipe extraction**: ingredients and quantities. Numbers the cook never said are downgraded to "needs confirmation".
5. **Recipe generation**: writes the steps. Ingredients are copied from agent 4, and every quote is checked against the transcript.

`agent_logic.py` holds the deterministic checks that verify what the models return.

## Features

| Feature | Where |
|---|---|
| Record (camera or mic), upload video/audio, preview, pause/resume | `pages/Record.tsx` |
| Timestamped Hindi/English/Hinglish transcript with language toggle | `Recipe.tsx`, Agent 1 |
| Ingredient and quantity detection, four certainty labels, guided confirmation | Agent 4, `CertaintyBadge`, `ConfirmPanel` |
| Cooking action recognition and visual cues | Agent 2 |
| Speech-to-video alignment with uncertainty warnings | Agent 3 |
| Recipe generation with tips, mistakes and Dadi's quotes | Agent 5 |
| Interactive timeline: click a step to replay, frame, spoken sentence | `TimelineBar`, step cards |
| Edit, save, search, sort and filter recipes | `Recipes.tsx`, `Recipe.tsx` |
| PDF export and read-only family share links (`/share/<token>`) | `pdf_export.py`, `get_shared_recipe` |
| Smart ingredient substitution by region and diet | `services/substitutions.py`, `SubstitutePanel` |

## Known limits

- There is no user login. Anyone who can reach the API can edit or delete recipes, and share links are unguessable but not authenticated. Add auth before putting this on the public internet.
- Live agents were developed against stubbed models. Run a real clip and check the backend log for fallbacks.
- Substitution advice is curated by hand; have a cook review `services/substitutions.py`.
- Speaker labels come from the language model reading text, since Whisper does not separate speakers.
