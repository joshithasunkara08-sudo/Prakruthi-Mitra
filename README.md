# 🌱 Prakruthi Mitra

**Prakruthi Mitra** is a decoupled, voice-first natural farming AI assistant built around Zero Budget Natural Farming (ZBNF) guidance, Retrieval-Augmented Generation (RAG), live weather spray advisories, scheduled background voice reminders, and a **SQLite-backed farmer authentication system**.

The backend runs as a **FastAPI** API server (`server.py` + `auth.py`) with **React (Vite)** as a separate frontend client, supporting browser `MediaRecorder` capture with RMS silence detection, personalized greeting handling, and Telugu (`te-IN`), Hindi (`hi-IN`), and English (`en-IN`) voice responses.

---

## How It Works

1. **Farmer Registration & Login (`auth.py`, `src/AuthScreen.jsx`)**
   - Farmers register with full name, mobile number, village/mandal, preferred language (`te-IN`, `hi-IN`, or `en-IN`), and password.
   - Passwords are stored in SQLite (`farmers.db`) using PBKDF2-SHA256 with per-user salts, and sessions use HMAC-SHA256-signed Bearer tokens verified via `get_current_farmer`.
2. **Direct Browser Voice Capture (`src/App.jsx`)**
   - Clicking **Speak Now** opens the microphone via `MediaRecorder` and monitors RMS volume using the Web Audio API.
   - After speech is detected, a 1.6-second silence pause auto-stops recording (or the user can click **Stop & Send**) and uploads `live_query.webm` to `POST /voice-query` with the `Authorization: Bearer <token>` header.
3. **Speech-to-Text & Greeting Short-Circuit (`server.py`)**
   - FastAPI saves the upload in `uploads/` and transcribes it with Sarvam AI (`saaras:v4`).
   - Greetings (`hi`, `hello`, `namaste`, `namaskaram`, `నమస్కారం`, `नमस्ते`, etc.) return a concise, personalized welcome in the farmer's language without dumping ZBNF recipes or running an extra RAG lookup.
4. **RAG Retrieval & Tool Calling (`knowledge_base.py`, `tools.py`, `server.py`)**
   - Non-greeting queries retrieve ZBNF notes from ChromaDB (`./chroma_agri_db`) using `embeddinggemma-2` embeddings and pass them to `sarvam-105b` with tools:
     - `get_weather_intelligence(location)`: Queries Open-Meteo geocoding and forecast APIs for foliar spray advisories.
     - `set_smart_voice_reminder(task, delay_minutes, lang_code)`: Schedules a background reminder in APScheduler (`BackgroundScheduler`) scoped to the authenticated farmer.
5. **Neural Speech Synthesis & Playback (`server.py`, `voice_speakers.py`, `src/App.jsx`)**
   - Synthesizes replies into `outputs/out_<uid>.wav` using `bulbul:v4-flash` and plays them in the **AI Reply** audio bar.
   - Background reminder alerts generate `outputs/alert_<id>.wav` (with an `en-IN` retry fallback) and surface in the **Reminder Alert** tray via 3-second polling against `GET /reminders`.

---

## Architecture

```text
React Frontend (Vite @ http://localhost:5173)
  ├── AuthScreen.jsx ──────────────▶ POST /auth/register, /auth/login, GET /auth/me
  ├── MediaRecorder + RMS VAD ─────▶ POST /voice-query (Bearer token + audio)
  └── 3s reminder polling ─────────▶ GET  /reminders (Bearer token)

FastAPI Backend (server.py @ http://127.0.0.1:8000, --workers 1)
  ├── auth.py ─────────────────────▶ SQLite (farmers.db, PBKDF2-SHA256 + HMAC Bearer)
  ├── /outputs (StaticFiles) ──────▶ out_*.wav, alert_*.wav
  ├── SarvamAI SDK ────────────────▶ saaras:v4, sarvam-105b, bulbul:v4-flash
  ├── knowledge_base.py ───────────▶ embeddinggemma-2 + ChromaDB (./chroma_agri_db)
  └── tools.py ────────────────────▶ Open-Meteo API + APScheduler BackgroundScheduler
```

---

## Tech Stack & Project Structure

* **Backend:** FastAPI, Uvicorn, Pydantic, `python-dotenv`, `requests`, SQLite (`sqlite3`)
* **AI & Voice:** Sarvam AI (`saaras:v4` STT, `sarvam-105b` chat/tools, `bulbul:v4-flash` TTS, `embeddinggemma-2` embeddings)
* **RAG & Scheduling:** ChromaDB (`PersistentClient`), APScheduler (`BackgroundScheduler`), Open-Meteo APIs
* **Frontend:** React (Vite), custom light-mode CSS (`src/styles.css`)

```text
project-root/
├── server.py              # FastAPI app, auth endpoints, /voice-query, /reminders, /outputs mount
├── auth.py                # SQLite farmers.db schema, PBKDF2 hashing, HMAC Bearer tokens
├── knowledge_base.py      # ChromaDB RAG wrapper and ZBNF notes
├── tools.py               # Open-Meteo weather advisory & APScheduler reminder engine
├── voice_speakers.py      # Language-to-speaker mapping for TTS
├── farmers.db             # Auto-created SQLite database (gitignored)
├── uploads/               # Temporary uploaded audio (gitignored)
├── outputs/               # Generated reply & reminder WAV files (gitignored)
└── prakruthi-web/         # React + Vite frontend
    └── src/
        ├── main.jsx
        ├── App.jsx
        ├── AuthScreen.jsx
        ├── api.js
        └── styles.css
```

---

## Installation

### 1. Backend Setup

```bash
# From the backend repository root
python -m venv .venv

# Windows (PowerShell)
.\.venv\Scripts\Activate.ps1
# macOS / Linux
source .venv/bin/activate

pip install fastapi uvicorn python-dotenv requests chromadb apscheduler sarvamai openai
```

Create a `.env` file in the backend root:

```env
SARVAM_API_KEY=your_sarvam_api_key_here
AUTH_DB_PATH=farmers.db
AUTH_SECRET=replace-with-a-long-random-secret
```

### 2. Frontend Setup

```bash
cd prakruthi-web
npm install
```

Optional: create `prakruthi-web/.env` if your backend is not on the default URL:

```env
VITE_API_BASE=http://127.0.0.1:8000
```

---

## Running the App

Run **both** processes in separate terminals:

### Terminal 1 — Backend (Single Worker Required)

```bash
uvicorn server:app --host 127.0.0.1 --port 8000 --workers 1
```

> Keep `--workers 1` so APScheduler does not duplicate background reminder jobs across worker processes.

### Terminal 2 — Frontend (React + Vite)

```bash
cd prakruthi-web
npm run dev
```

Open **`http://localhost:5173`** in a Chromium-based browser, register a farmer account (or log in), allow microphone access, and start speaking.

---

## Operational Notes

* **CORS:** `server.py` allows `http://localhost:5173`, `http://127.0.0.1:5173`, `http://localhost:3000`, and `http://127.0.0.1:3000`. Update `allow_origins` if you deploy to another domain.
* **Browser Autoplay:** Browsers require a user gesture (such as clicking **Speak Now**) before audio elements can autoplay reliably.
* **State & Cleanup:** `farmers.db` persists farmer accounts across restarts, while `ACTIVE_REMINDERS` is kept in memory. Clear `uploads/` and `outputs/` before a fresh demo if needed.
