import json
import os
import shutil
import uuid
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sarvamai import SarvamAI
from sarvamai.play import save

from auth import (
    LoginRequest,
    RegisterRequest,
    get_current_farmer,
    init_auth_db,
    login_farmer,
    register_farmer,
)
from knowledge_base import search_knowledge
from tools import ACTIVE_REMINDERS, get_weather_intelligence, set_smart_voice_reminder
from voice_speakers import get_speaker

load_dotenv()

os.makedirs("outputs", exist_ok=True)
os.makedirs("uploads", exist_ok=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_auth_db()
    yield


app = FastAPI(title="Prakruthi Mitra API", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/outputs", StaticFiles(directory="outputs"), name="outputs")

api_key = os.getenv("SARVAM_API_KEY")
if not api_key:
    raise RuntimeError("SARVAM_API_KEY is missing. Add it to .env or your environment.")

sarvam = SarvamAI(api_subscription_key=api_key)

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_weather_intelligence",
            "description": "Get live weather and natural farming spray advisories for a location.",
            "parameters": {
                "type": "object",
                "properties": {"location": {"type": "string"}},
                "required": ["location"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "set_smart_voice_reminder",
            "description": "Schedule a voice reminder for a farming task in N minutes.",
            "parameters": {
                "type": "object",
                "properties": {
                    "task": {"type": "string"},
                    "delay_minutes": {"type": "number"},
                    "lang_code": {"type": "string"},
                },
                "required": ["task", "delay_minutes"],
            },
        },
    },
]

GREETINGS = {
    "hi", "hi.", "hello", "hello.", "hey", "hey.",
    "namaste", "namaskaram", "vanakkam",
    "నమస్కారం", "హలో", "नमस्ते",
}


def _speak_to_file(text: str, lang_code: str, out_path: str, pace: float = 0.95):
    clean = (text or "").strip() or "Namaskaram. Please repeat your question."
    tts = sarvam.text_to_speech.convert(
        text=clean,
        language_code=lang_code or "te-IN",
        model="bulbul:v4-flash",
        speaker=get_speaker(lang_code),
        pace=pace,
    )
    save(tts, out_path)


@app.post("/auth/register")
def auth_register(req: RegisterRequest):
    return register_farmer(req)


@app.post("/auth/login")
def auth_login(req: LoginRequest):
    return login_farmer(req)


@app.get("/auth/me")
def auth_me(farmer: dict = Depends(get_current_farmer)):
    return {"farmer": farmer}


@app.get("/reminders")
def list_reminders(farmer: dict = Depends(get_current_farmer)):
    user_reminders = [r for r in ACTIVE_REMINDERS if r.get("farmer_id") == farmer["id"]]
    return {"reminders": user_reminders}


@app.post("/voice-query")
async def process_farmer_voice(
    audio: UploadFile = File(...),
    farmer: dict = Depends(get_current_farmer),
):
    uid = uuid.uuid4().hex[:8]
    ext = os.path.splitext(audio.filename or "query.webm")[1] or ".webm"
    in_path = os.path.join("uploads", f"in_{uid}{ext}")
    out_path = os.path.join("outputs", f"out_{uid}.wav")

    with open(in_path, "wb") as f:
        shutil.copyfileobj(audio.file, f)

    # 1. STT (Saaras v4)
    with open(in_path, "rb") as af:
        stt = sarvam.speech_to_text.transcribe(file=af, model="saaras:v4")

    transcript = (getattr(stt, "transcript", "") or "").strip()
    lang_code = getattr(stt, "language_code", None) or farmer.get("preferred_lang") or "te-IN"

    cleaned_q = transcript.lower().strip()
    is_greeting = cleaned_q in GREETINGS

    if is_greeting:
        greeting_replies = {
            "te-IN": f"నమస్కారం {farmer['full_name']}! నేను ప్రకృతి మిత్ర. ఈ రోజు మీ పంటకు ఏ సహాయం కావాలి—వాతావరణం, కషాయాలు, లేదా రిమైండర్?",
            "hi-IN": f"नमस्ते {farmer['full_name']}! मैं प्रकृति मित्र हूँ। आज खेती में क्या मदद चाहिए—मौसम, प्राकृतिक स्प्रे या रिमाइंडर?",
            "en-IN": f"Namaskaram {farmer['full_name']}! I'm Prakruthi Mitra. How can I help on your farm today—weather, natural sprays, or a reminder?",
        }
        reply_text = greeting_replies.get(lang_code, greeting_replies["en-IN"])
    else:
        # 2. RAG (ChromaDB + Sarvam EmbeddingGemma 2)
        rag_context = search_knowledge(transcript or "Zero Budget Natural Farming")

        # 3. Reasoning + Tool Calling (Sarvam 105B)
        messages = [
            {
                "role": "system",
                "content": (
                    "You are Prakruthi Mitra, a warm, voice-first natural farming assistant. "
                    "Reply concisely in the farmer's language using plain spoken phrasing (avoid acronyms like ZBNF unless asked). "
                    "Use tools for weather or voice reminders."
                ),
            },
            {
                "role": "user",
                "content": (
                    f"Farmer: {farmer['full_name']} ({farmer.get('village') or 'India'})\n"
                    f"Farmer query: {transcript}\n\nReference ZBNF notes:\n{rag_context}"
                ),
            },
        ]

        first = sarvam.chat.completions(
            model="sarvam-105b",
            messages=messages,
            tools=TOOLS,
            temperature=0.3,
        )
        msg = first.choices[0].message

        if getattr(msg, "tool_calls", None):
            messages.append(msg)
            before_count = len(ACTIVE_REMINDERS)
            for tc in msg.tool_calls:
                fn_name = tc.function.name
                args = json.loads(tc.function.arguments or "{}")
                if fn_name == "get_weather_intelligence":
                    tool_out = get_weather_intelligence(**args)
                elif fn_name == "set_smart_voice_reminder":
                    args.setdefault("lang_code", lang_code)
                    tool_out = set_smart_voice_reminder(**args)
                    for item in ACTIVE_REMINDERS[before_count:]:
                        item.setdefault("farmer_id", farmer["id"])
                else:
                    tool_out = "Unknown tool."
                messages.append({"role": "tool", "tool_call_id": tc.id, "content": str(tool_out)})

            second = sarvam.chat.completions(
                model="sarvam-105b",
                messages=messages,
                tools=TOOLS,
                tool_choice="none",
                temperature=0.3,
            )
            reply_text = (second.choices[0].message.content or "").strip()
        else:
            reply_text = (msg.content or "").strip()

        if not reply_text:
            reply_text = "Could you please tell me which farming task and how many minutes from now you want the reminder?"

    # 4. TTS (Bulbul v4 Flash)
    _speak_to_file(reply_text, lang_code, out_path, pace=0.95)

    user_reminders = [r for r in ACTIVE_REMINDERS if r.get("farmer_id") == farmer["id"]]
    return {
        "language": lang_code,
        "farmer_transcript": transcript,
        "agent_response": reply_text,
        "audio_url": f"/outputs/out_{uid}.wav",
        "audio_file": out_path,
        "reminders": user_reminders,
    }