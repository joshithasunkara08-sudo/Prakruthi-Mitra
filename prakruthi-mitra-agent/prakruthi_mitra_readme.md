# 🌱 Prakruthi Mitra

**Prakruthi Mitra** is a voice-first natural farming AI agent built around Zero Budget Natural Farming (ZBNF) guidance, retrieval-augmented generation (RAG), live weather spray advisories, and scheduled background voice reminders. It runs as a **single-server FastAPI + mounted Gradio** application on port `8000`, supporting direct browser microphone capture with auto-stop on silence and Telugu, Hindi, and English voice responses.

---

## How It Works

1. **Direct Live Mic Capture (`app.py`)**
   - Clicking **Speak Now** opens the browser microphone via `MediaRecorder` and monitors RMS volume with the Web Audio API.
   - After speech is detected, a 1.6-second pause automatically stops recording (or you can click **Stop & Send**) and uploads `live_query.webm` to `POST /voice-query`.
2. **Speech-to-Text (`server.py`)**
   - FastAPI saves the upload under `uploads/` and transcribes it using Sarvam AI (`saaras:v4`), returning both the transcript and detected language code (such as `te-IN`, `hi-IN`, or `en-IN`).
3. **RAG Retrieval (`knowledge_base.py`)**
   - Embeds the query with Sarvam AI (`embeddinggemma-2`) and queries a persistent ChromaDB collection (`./chroma_agri_db`, `natural_farming`) seeded with ZBNF notes (Jeevamrutham, Beejamrutham, Neemastra, Agniastra, and Acchadana/Mulching).
4. **Reasoning & Tool Calling (`server.py`, `tools.py`)**
   - Sends the query and retrieved notes to `sarvam-105b` with function tools for:
     - `get_weather_intelligence(location)`: Queries Open-Meteo geocoding and forecast APIs to advise whether foliar spraying should be postponed due to rain probability.
     - `set_smart_voice_reminder(task, delay_minutes, lang_code)`: Schedules a one-shot job in APScheduler (`BackgroundScheduler`).
5. **Text-to-Speech & Chat Sync (`server.py`, `app.py`, `voice_speakers.py`)**
   - Synthesizes the reply WAV into `outputs/` using `bulbul:v4-flash` and language-mapped speakers from `voice_speakers.py`.
   - Passes the transcript, reply, and audio path through a hidden `#pm-payload-bridge` textbox into Gradio's messages-format `Chatbot` and auto-plays `reply_audio`.
6. **Background Reminder Alerts (`tools.py`, `app.py`)**
   - When an APScheduler timer fires, `_execute_voice_alert` generates `outputs/alert_<id>.wav` (with a retry fallback to `en-IN` if the primary language TTS fails) and marks the reminder `TRIGGERED` in `ACTIVE_REMINDERS`.
   - Gradio polls `GET /reminders` every 3 seconds via `gr.Timer(3)` to update the status bar and play newly triggered alerts in `alert_audio`.

---

## Architecture

```text
Browser (Gradio UI @ http://127.0.0.1:8000/)
  ├── MediaRecorder + Web Audio VAD ──▶ POST /voice-query
  └── gr.Timer(3) polling ──────────▶ GET  /reminders

FastAPI Single Server (server.py, --workers 1)
  ├── /outputs (StaticFiles) ───────▶ out_*.wav, alert_*.wav
  ├── SarvamAI SDK ─────────────────▶ saaras:v4, sarvam-105b, bulbul:v4-flash
  ├── AgriKnowledgeBase ────────────▶ embeddinggemma-2 + ChromaDB (./chroma_agri_db)
  └── tools.py ─────────────────────▶ Open-Meteo API + APScheduler BackgroundScheduler
```

---

## Tech Stack & Project Files

* **Backend & UI Hosting:** FastAPI, Uvicorn, Gradio (mounted at `/` via `gr.mount_gradio_app`), `python-dotenv`, `requests`
* **AI & Voice (Sarvam AI):** `sarvamai` SDK (`saaras:v4` STT, `sarvam-105b` chat/tool calling, `bulbul:v4-flash` TTS), OpenAI-compatible client (`embeddinggemma-2` embeddings)
* **Vector Store & Scheduling:** ChromaDB (`PersistentClient`), APScheduler (`BackgroundScheduler`)
* **Weather Data:** Open-Meteo Geocoding & Forecast APIs
* **Repository Layout:**
  * `server.py` — FastAPI app, `/voice-query`, `/reminders`, `/outputs` static mount, and Gradio mount
  * `app.py` — Gradio Blocks UI, custom CSS, VAD mic JS, payload bridge, and reminder timer
  * `knowledge_base.py` — ChromaDB RAG wrapper and default ZBNF ingestion
  * `tools.py` — Open-Meteo weather advisory tool and APScheduler voice reminder engine
  * `voice_speakers.py` — Language-to-speaker mapping for Indic and English TTS

---

## Installation

1. **Enter the project directory**
   ```bash
   cd prakruthi-mitra-agent
   ```

2. **Create and activate a virtual environment**
   ```bash
   python -m venv venv
   # Windows (PowerShell)
   .\venv\Scripts\Activate.ps1
   # macOS / Linux
   source venv/bin/activate
   ```

3. **Install dependencies**
   ```bash
   pip install fastapi uvicorn gradio python-dotenv requests chromadb apscheduler sarvamai openai
   ```

4. **Configure environment variables**
   Create a `.env` file in the project root:
   ```env
   SARVAM_API_KEY=your_sarvam_api_key_here
   ```

---

## Running the App

Start the unified single-server process with **one worker** (required so APScheduler does not duplicate reminder jobs):

```bash
uvicorn server:app --host 127.0.0.1 --port 8000 --workers 1
```

Then open **`http://127.0.0.1:8000/`** in a Chromium-based browser, allow microphone access, and do a hard refresh (`Ctrl+Shift+R` / `Cmd+Shift+R`) after UI changes.

### Demo Notes
* **Autoplay:** Browsers require at least one user interaction (such as clicking **Speak Now**) before audio elements can autoplay reliably.
* **Clean slate:** Clear old files in `outputs/` and `uploads/` before a live demo if you want `Reminders` to start empty.
* **State scope:** `ACTIVE_REMINDERS` is kept in memory, so restarting `uvicorn` clears scheduled and triggered reminder history.