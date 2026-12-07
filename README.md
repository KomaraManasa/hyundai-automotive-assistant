# Hyundai AI Automotive Assistant (RAG-Powered)

A complete, beginner-friendly, full-stack **AI-Powered Hyundai Automotive Assistant** built with **FastAPI**, **MongoDB Atlas**, **FAISS + SentenceTransformers + PyPDF + LangChain + Google Gemini**, and a clean **HTML5 / CSS3 / Vanilla JavaScript** frontend.

---

## Features

- **Secure Authentication:** Registration & login with `bcrypt` password hashing and JWT bearer tokens.
- **Document Management (RAG Pipeline):** Upload Hyundai PDF brochures, automatically extract text page-by-page with `PyPDF`, split with `LangChain`, embed with Google Gemini Embeddings (`gemini-embedding-001`), and store vectors in `FAISS` with real-time status (`Uploaded`, `Processing`, `Completed`, `Failed`).
- **AI Chat Assistant:** Conversational RAG assistant grounded strictly in uploaded brochures, returning document name & page number citations. Never invents specifications.
- **Vehicle & Variant Comparison:** Structured side-by-side comparison tables (`Engine`, `Performance`, `Safety`, `Comfort`, `Technology`) for models (e.g., Alcazar vs Creta, i20 vs Aura) and variants (e.g., Alcazar Signature vs Prestige).
- **Personalized Recommendations:** Evaluates budget, passenger count, fuel preference, daily usage, performance, safety, and comfort/tech against uploaded brochures.
- **Chat History & Profile:** Persistent MongoDB Atlas chat sessions, conversation previews, resume chat, and profile management.

---

## Project Structure

```text
hyundai-assistant-app/
├── .gitignore
├── README.md
├── documents/                     # Place sample Hyundai PDF brochures here
├── backend/
│   ├── app/
│   │   ├── database/mongodb.py    # MongoDB Atlas connection & indexes
│   │   ├── models/schemas.py      # Pydantic request/response schemas
│   │   ├── rag/
│   │   │   ├── pdf_processor.py   # PDF validation, PyPDF extraction, LangChain chunking
│   │   │   ├── vector_store.py    # Persistent FAISS + SentenceTransformers index
│   │   │   └── llm_service.py     # Grounded Gemini LLM chat, compare, recommend
│   │   ├── routes/
│   │   │   ├── auth_router.py     # Register, login, profile endpoints
│   │   │   ├── documents_router.py# Upload, list, status, reprocess, delete, stats
│   │   │   └── assistant_router.py# Chat, history sessions, compare, recommend
│   │   ├── services/auth_service.py # bcrypt & JWT utilities
│   │   ├── config.py
│   │   └── main.py
│   ├── uploads/                   # Stored uploaded PDFs
│   ├── vector_store/              # Persisted FAISS index & metadata.json
│   ├── requirements.txt
│   ├── .env.example
│   └── .env                       # Local secrets (gitignored)
└── frontend/
    ├── index.html
    ├── css/style.css
    ├── js/
    │   ├── api.js                 # Fetch wrapper, JWT storage, Markdown renderer
    │   ├── layout.js              # Sidebar navigation & responsive topbar
    │   ├── auth.js
    │   ├── dashboard.js
    │   ├── documents.js
    │   ├── chat.js
    │   ├── compare.js
    │   ├── recommend.js
    │   ├── history.js
    │   └── profile.js
    └── pages/
        ├── login.html
        ├── register.html
        ├── dashboard.html
        ├── documents.html
        ├── chat.html
        ├── compare.html
        ├── recommend.html
        ├── history.html
        └── profile.html
```

---

## Local Setup & Run Instructions (Windows PowerShell)

### 1. Configure Environment Variables (`backend/.env`)
Copy `backend/.env.example` to `backend/.env` and fill in:
- `MONGODB_URI`: Your MongoDB Atlas connection string
- `JWT_SECRET_KEY`: A long random secret string
- `GEMINI_API_KEY`: Your Google Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey)
- `GEMINI_MODEL`: `gemini-3.5-flash-lite`

### 2. Install Backend Dependencies
```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 3. Start the Backend (Serves Both API & Frontend)
```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```
Open your browser to:
- App UI: **http://127.0.0.1:8000/**
- API Swagger Docs: **http://127.0.0.1:8000/docs**

*(Optional)* You can also open `frontend/index.html` with VS Code **Live Server** (`http://127.0.0.1:5500`)—`frontend/js/api.js` automatically connects to `http://127.0.0.1:8000`.

---

## Testing the RAG Pipeline

1. Register a new account at `/pages/register.html`.
2. Open **Documents (PDFs)**, enter a vehicle model (e.g., `Alcazar`, `Creta`, `i20`, `Aura`), and upload official Hyundai PDF brochures.
3. Wait a few seconds until the status changes from **Uploaded** → **Processing** → **Completed**.
4. Test **AI Chat Assistant** with questions like:
   - *"What are the features of Hyundai Alcazar?"*
   - *"Compare Hyundai Alcazar and Hyundai Creta."*
   - *"Compare Alcazar Signature and Prestige variants."*
   - *"What is the price of a rocket booster on Creta?"* *(Should clearly report that information is unavailable in the uploaded brochures!)*
5. Test **Vehicle Comparison**, **Recommendations**, and **Chat History**.

---

## GitHub Setup

```powershell
git init
git add .
git status   # Confirm backend/.env is NOT listed!
git commit -m "Initial commit: Hyundai AI Automotive Assistant"
git branch -M main
git remote add origin https://github.com/<your-username>/hyundai-automotive-assistant.git
git push -u origin main
```

---

## Deployment Guide

### Backend (Render / Railway)
1. Push repository to GitHub (ensure `backend/.env` is excluded via `.gitignore`).
2. Create a new **Web Service** pointing to the `backend` root directory.
3. Build command: `pip install -r requirements.txt`
4. Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
5. Add Environment Variables in the hosting dashboard: `MONGODB_URI`, `MONGODB_DB_NAME`, `JWT_SECRET_KEY`, `GEMINI_API_KEY`, `GEMINI_MODEL`.
6. In MongoDB Atlas → **Network Access**, allow your backend host IP (or `0.0.0.0/0` for dynamic cloud IPs).

### Frontend (Vercel / Netlify or Unified FastAPI)
- **Option A (Simplest):** FastAPI already serves `frontend/` automatically on the deployed backend URL!
- **Option B (Separate Static Host):** Deploy `frontend/` to Netlify or Vercel, and update `API_BASE` in `frontend/js/api.js` to point to your deployed backend URL.

---

## Demo Video Recording Checklist (2–4 Minutes)

1. **Login / Registration:** Show registering a user and signing in.
2. **Dashboard:** Show stats and empty/populated state.
3. **Document Upload & RAG Status:** Upload 2 Hyundai PDF brochures (e.g., Alcazar & Creta) and show status moving to `Completed`.
4. **AI Chat & Citations:** Ask feature & engine questions and highlight source document + page citations.
5. **Vehicle & Variant Comparison:** Run `Alcazar vs Creta` and `Alcazar Signature vs Prestige` and show the structured table.
6. **Personalized Recommendation:** Fill out budget/passengers/fuel preferences and show grounded output.
7. **Chat History & Logout:** Reopen a past session from History and demonstrate Logout.
