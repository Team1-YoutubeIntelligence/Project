# 📝 Project TODO List
---

# Invoke guide:
- `invoke` is a Python build tool that abstracts and simplifies CLI operations.
- Run `invoke --list` to see all available commands, or `invoke help` for a summary.

| Command | Description |
|---|---|
| `invoke setup` | Creates `venv-invoke` in the project root and installs all dependencies. **Do not run inside an existing venv.** |
| `invoke install-reqs` | Installs/updates requirements into the currently active environment. |
| `invoke run` | Runs backend and frontend concurrently in separate terminal windows. **Windows only.** |
| `invoke backend` | Runs only the Flask backend server. |
| `invoke frontend` | Runs only the React frontend dev server. |
| `invoke collect -l n` | Runs the full data collection process, fetching `n` most recent videos per channel (default: 1). |
| `invoke collect-claims-only` | Extracts claims only for transcripts that don't have any yet. |
| `invoke reset-db` | Clears all data from the database. |
| `invoke help` | Displays a summary of available commands. |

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
- **Windows:** `setx YOUTUBE_API "your_key"` and `setx GEMINI_API_KEY "your_key"`
- **Linux/Mac:** `export YOUTUBE_API=your_key` and `export GEMINI_API_KEY=your_key`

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

## Database population
```
invoke collect -l n     # fetch n most recent videos per channel
invoke reset-db         # clear all data
```
Or manually from `backend/`:
```
python3 -m collection.Collection collect n
python3 -m collection.Collection reset
```

> **Note:** The sentence-transformers embedding model (`all-MiniLM-L6-v2`) is downloaded from HuggingFace on first use and cached locally. Subsequent runs load from cache only — no network access required.

> *If collection breaks and won't populate claims, delete the database, create a new one, and run `app/databases/schema.sql`.*


## 🧭 Project Status
- **Current Phase:** Early Development
- **Last Updated:** 02/20/2026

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
---

## 🚧 In Progress

- [ ] Develop and refine core product idea
- [ ] Mock up initial front-end framework in Figma

- [ ] Product Design & Architecture Documentation
  - [ ] Database ER diagram (entities, relationships, keys)
  - [ ] System sequence diagrams (frontend ↔ backend ↔ RAG pipeline)
  - [ ] Application state diagram (ingestion, indexing, query, response)
  - [ ] Dependency mapping (frameworks, libraries, external services)
