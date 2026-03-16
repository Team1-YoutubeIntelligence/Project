# 📝 Project TODO List
---

# Invoke guide:
- `invoke` is a Python build tool that abstracts and simplifies CLI operations.
- Run `invoke help` for a summary.

### Setup & Running

| Command | Description |
|---|---|
| `invoke setup` | Creates `venv-invoke` in the project root and installs all dependencies. **Do not run inside an existing venv MAY NOT SHOW PROGRESS BAR, ATTEMPT TO WAIT.** |
| `invoke install-reqs` | Installs/updates requirements into the currently active environment. |
| `invoke run` | Runs backend and frontend concurrently in separate terminal windows. **Windows only.** |
| `invoke backend` | Runs only the Flask backend server. |
| `invoke frontend` | Runs only the React frontend dev server. |
| `invoke help` | Displays a summary of available commands. |

### Data Collection

| Command | Description |
|---|---|
| `invoke collect -l n` | **Full pipeline:** channels → videos → transcripts → claims → narratives → comments. Fetches `n` most recent videos per channel (default: 1). |
| `invoke collect-claims-only` | Extracts claims from transcripts that haven't been processed yet. Uses LLM with sentiment/toxicity scoring. |
| `invoke collect-narratives-only` | Generates narratives from videos that haven't been processed yet. Clusters claims via ChromaDB + LLM. |
| `invoke collect-comments-only` | Fetches top YouTube comments for videos that don't have comments yet. |
| `invoke backfill-comments --limit n` | Backfills comments for existing videos. Use `--limit` to process in batches (0 = all). |

### Sentiment Analysis

| Command | Description |
|---|---|
| `invoke analyze-comments` | Runs LLM sentiment analysis on pending comments and computes per-video aggregate scores. |
| `invoke analyze-comments --limit n` | Process only `n` comments this run. Useful for staying within Groq free-tier daily token limits (~200 comments/day). Resumable — run repeatedly to process all. |

### Database Management

| Command | Description |
|---|---|
| `invoke migrate-db` | Runs database migrations (safe to run multiple times). Required after schema changes. |
| `invoke reset-db` | Clears **all** data from the database. Prompts for confirmation. |

### Manual CLI Commands (from `backend/` directory)

| Command | Description |
|---|---|
| `python3 -u -m collection.Collection collect n` | Full pipeline with `n` videos per channel |
| `python3 -u -m collection.Collection collect_claims_only` | Extract claims only |
| `python3 -u -m collection.Collection collect_narratives_only` | Extract narratives only |
| `python3 -u -m collection.Collection collect_comments_only` | Fetch comments only |
| `python3 -u -m collection.Collection backfill_comments n` | Backfill comments (optional batch limit) |
| `python3 -u -m collection.Collection analyze_comments n` | Analyze comment sentiment (optional batch limit) |
| `python3 -u -m collection.Collection reset` | Reset all data |
| `python3 -u -m app.databases.migrate_add_comments` | Run database migrations |

> **Note:** Invoke converts underscores to hyphens in task names — use `invoke reset-db`, not `invoke reset_db`.


# HOW TO RUN:

## Quick setup (recommended)
From the project root, outside any venv:
```
invoke setup
```
This creates `venv-invoke/` in the project root and installs all dependencies into it.

Then activate it:
- **Git Bash / Linux / Mac:** `source venv-invoke/bin/activate`
- **Git Bash on Windows:** `source venv-invoke/Scripts/activate`
- **cmd:** `venv-invoke\Scripts\activate`
- **PowerShell:** `venv-invoke\Scripts\Activate.ps1`

## Manual setup (alternative)
```
python3 -m venv venv
source venv/bin/activate        # Linux/Mac
venv\Scripts\activate           # Windows
python3 -m pip install -r backend/app/requirements.txt
```

## Environment variables
Set before running the app:

| Variable | Required For | Set on Windows (PowerShell) | Set on Linux/Mac |
|---|---|---|---|
| `YOUTUBE_API` | Channel/video/comment fetching | `$env:YOUTUBE_API="key"` | `export YOUTUBE_API=key` |
| `GROQ_API_KEY` | Claim extraction, narratives, comment sentiment | `$env:GROQ_API_KEY="key"` | `export GROQ_API_KEY=key` |
| `GEMINI_API_KEY` | Gemini interface (optional) | `$env:GEMINI_API_KEY="key"` | `export GEMINI_API_KEY=key` |
| `CORS_ORIGINS` | Frontend URL whitelist (optional) | `$env:CORS_ORIGINS="http://localhost:5173"` | `export CORS_ORIGINS=http://localhost:5173` |

Or create a `.env` file in the project root with these values.

## Running the app
Use invoke (recommended):
```
invoke backend    # terminal 1
invoke frontend   # terminal 2
```
Or manually — from `backend/`:
```
python3 -m app.app
```
And from `frontend/`:
```
npm install
npm run dev
```

## Database setup
If running for the first time or after a schema change:
```
invoke migrate-db
```

## Database population
Typical first-run workflow:
```
invoke collect -l 5                  # fetch channels, videos, transcripts, claims, narratives, comments
invoke analyze-comments --limit 200  # score comments (run daily on free tier)
```

Re-extract claims after prompt changes:
```
# From backend/ directory:
python3 -c "import sqlite3; conn = sqlite3.connect('app/databases/yip.db'); conn.execute('DELETE FROM claim_narrative_map'); conn.execute('DELETE FROM narratives'); conn.execute('DELETE FROM claims'); conn.execute('UPDATE transcripts SET are_claims_extracted = 0, are_narratives_extracted = 0'); conn.commit(); print('Reset')"
invoke collect-claims-only
invoke collect-narratives-only
```

> **Note:** The sentence-transformers embedding model (`all-MiniLM-L6-v2`) is downloaded from HuggingFace on first use and cached locally. Subsequent runs load from cache only — no network access required.

> **Note:** Groq free tier has a 200K tokens/day limit. Comment sentiment analysis processes ~200 comments/day. The analyzer is resumable — run `invoke analyze-comments --limit 200` daily until all comments are scored.

> *If collection breaks and won't populate claims, delete the database, create a new one, and run `app/databases/schema.sql`.*

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/query` | Query channel data (nested JSON: channel → videos → claims → narratives → comments) |
| POST | `/api/query/narrative_search` | Search narratives with fuzzy matching and semantic search |
| GET | `/api/channels` | List all channels |
| GET | `/api/videos` | List all videos |
| GET | `/api/video/<id>` | Detailed video with claims, transcripts, channel |
| GET | `/api/claims` | List all claims |
| GET | `/api/narratives` | List all narratives |
| GET | `/api/transcripts` | List all transcripts |
| GET | `/api/comments` | List comments (filterable by `?video_id=` and `?status=`) |
| GET | `/api/video/<id>/comments` | Comments for a specific video |
| GET | `/api/video/<id>/comment_sentiment` | Aggregate comment sentiment for a video |
| GET | `/api/comments/stats` | Overall comment collection statistics |
| GET | `/api/health` | Health check |


## 🧭 Project Status
- **Current Phase:** Active Development
- **Last Updated:** 03/09/2026

---

## Testing

- Run tests via project directory, use syntax:
  "python3 -m app.tests.EmbeddingTest"

## ✅ Completed Tasks

- [x] Research and determine project proposal
- [x] Submit project proposal for review
- [x] Initialize backend Python server
  - Accepting TCP communications on port 31337
  - Base service operational and ready for API expansion
- [x] Dashboard shell with header, sidebar, footer navigation
- [x] Live YouTube API integration for channel queries
- [x] Claims extraction with sentiment and toxicity scoring
- [x] Narrative generation and semantic search (ChromaDB + rapidfuzz)
- [x] Comment ingestion service with rate limiting and backfill
- [x] Comment sentiment analysis via LLM
- [x] Frontend: Video Claims & Sentiment Analysis view
- [x] Frontend: Narrative Search with fuzzy matching and highlighting
- [x] Frontend: Audience Insights with collapsible comment panels
- [x] CI/CD pipeline (GitHub Actions → dev server)
---

## 🚧 In Progress

- [ ] Develop and refine core product idea
- [ ] Mock up initial front-end framework in Figma

- [ ] Product Design & Architecture Documentation
  - [ ] Database ER diagram (entities, relationships, keys)
  - [ ] System sequence diagrams (frontend ↔ backend ↔ RAG pipeline)
  - [ ] Application state diagram (ingestion, indexing, query, response)
  - [ ] Dependency mapping (frameworks, libraries, external services)