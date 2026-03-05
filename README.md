# 📝 Project TODO List
---

# HOW TO RUN:
- create a venv inside backend folder
"python3 -m venv venv"

- activate it
"source venv/bin/activate"
"venv/Scripts/activate"

- install dependecies INSIDE backend folder
"python3 -m pip install -r requirements.txt"

- set "YOUTUBE_API" & "GEMINI_API_KEY"
on windows: "setx YOUTUBE_API ?"
on linux: "export YOUTUBE_API=?"

# Run from backend folder via
"python3 -m app.app"
- also run in frontend folder
"npm install"
"npm run dev"


# To populate the database call from backend folder
- replace n with number of recent videos per channel you wish to fetch
"python3 -m collection.Collection collect n"
- to reset the database you can run this
"python3 -m collection.Collection reset" 

*note collection may break, if it wont populate claims then
delete it, create a new one and run "app/databases/schema.sql"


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
