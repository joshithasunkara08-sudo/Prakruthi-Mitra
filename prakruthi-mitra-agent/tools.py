import os
from datetime import datetime, timedelta
import requests
from apscheduler.schedulers.background import BackgroundScheduler
from dotenv import load_dotenv
from sarvamai import SarvamAI
from sarvamai.play import save
from voice_speakers import get_speaker

load_dotenv()

os.makedirs("outputs", exist_ok=True)

scheduler = BackgroundScheduler(timezone=datetime.now().astimezone().tzinfo)
scheduler.start()

api_key = os.getenv("SARVAM_API_KEY")
if not api_key:
    raise RuntimeError("SARVAM_API_KEY is missing. Add it to .env or your environment.")

sarvam_client = SarvamAI(api_subscription_key=api_key)

# In-memory log for hackathon demo visibility
ACTIVE_REMINDERS = []


def get_weather_intelligence(location: str) -> str:
    """Fetches real-time weather and provides natural farming spray/irrigation advisories."""
    geo = requests.get(
        f"https://geocoding-api.open-meteo.com/v1/search?name={location}&count=1",
        timeout=5,
    ).json()
    if not geo.get("results"):
        return f"Location '{location}' not found."

    lat, lon = geo["results"][0]["latitude"], geo["results"][0]["longitude"]
    weather = requests.get(
        f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}"
        "&current=temperature_2m,relative_humidity_2m,wind_speed_10m"
        "&daily=precipitation_probability_max&timezone=auto",
        timeout=5,
    ).json()

    curr = weather["current"]
    rain_prob = weather["daily"]["precipitation_probability_max"][0]
    advisory = (
        "High rain probability—postpone foliar sprays like Neemastra."
        if rain_prob > 50
        else "Favorable dry conditions for foliar spraying and field preparation."
    )
    return (
        f"Weather in {location}: Temp {curr['temperature_2m']}°C, "
        f"Humidity {curr['relative_humidity_2m']}%, Wind {curr['wind_speed_10m']} km/h, "
        f"Rain Chance {rain_prob}%. Advisory: {advisory}"
    )


def _execute_voice_alert(reminder_id: str, spoken_message: str, lang_code: str):
    """Generates a voice alert WAV in ./outputs when the timer fires."""
    audio_path = os.path.join("outputs", f"alert_{reminder_id}.wav")
    audio_url = f"/outputs/alert_{reminder_id}.wav"

    status = "FAILED"
    langs = [lang_code] if lang_code == "en-IN" else [lang_code or "te-IN", "en-IN"]
    for attempt_lang in langs:
        try:
            tts = sarvam_client.text_to_speech.convert(
                text=spoken_message,
                language_code=attempt_lang,
                model="bulbul:v4-flash",
                speaker=get_speaker(attempt_lang),
                pace=0.95,
            )
            save(tts, audio_path)
            status = "TRIGGERED"
            print(f"[REMINDER TRIGGERED {reminder_id} ({attempt_lang})]: saved {audio_path}")
            break
        except Exception as exc:
            print(f"[REMINDER TTS ERROR {reminder_id} ({attempt_lang})]: {exc}")

    if status != "TRIGGERED":
        audio_path = None
        audio_url = None

    for item in ACTIVE_REMINDERS:
        if item["id"] == reminder_id:
            item["status"] = status
            item["audio_file"] = audio_path
            item["audio_url"] = audio_url
            item["triggered_at"] = datetime.now().strftime("%H:%M:%S")


def set_smart_voice_reminder(task: str, delay_minutes: float, lang_code: str = "te-IN") -> str:
    """Schedules a voice reminder (uses minutes so judges can test live in 1-2 mins)."""
    now = datetime.now().astimezone()
    rem_id = now.strftime("%H%M%S")
    delay_seconds = max(5, float(delay_minutes) * 60)
    run_at = now + timedelta(seconds=delay_seconds)
    reminder_text = f"Namaskaram! Reminder for your farm task: {task}."

    scheduler.add_job(
        _execute_voice_alert,
        trigger="date",
        run_date=run_at,
        args=[rem_id, reminder_text, lang_code],
        misfire_grace_time=30,
        id=f"rem_{rem_id}",
        replace_existing=True,
    )

    ACTIVE_REMINDERS.append({
        "id": rem_id,
        "task": task,
        "scheduled_for": run_at.strftime("%H:%M:%S"),
        "status": "SCHEDULED",
        "audio_file": None,
        "audio_url": None,
        "triggered_at": None,
    })
    return f"Voice reminder scheduled for '{task}' in {delay_minutes} minutes (at {run_at.strftime('%I:%M %p')})."