import os
from pathlib import Path


def _load_env() -> None:
    candidates = [
        Path(".env"),
        Path(__file__).resolve().parent / ".env",
        Path(__file__).resolve().parent.parent / ".env",
    ]
    for path in candidates:
        if path.exists():
            for raw in path.read_text(encoding="utf-8").splitlines():
                line = raw.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                os.environ[key.strip()] = value.strip().strip("\"'") 
            break


_load_env()

PORT = int(os.environ.get("PORT", "3001"))
SARVAM_API_KEY = os.environ.get("SARVAM_API_KEY", "")
SARVAM_STT_URL = (
    "wss://api.sarvam.ai/speech-to-text-realtime/ws"
    "?language_code=en-IN"
    "&model=saaras:v3-realtime"
    "&stream_type=fast"
    "&endpointing=manual"  # Sarvam's VAD is off: Silero (pipeline/vad.py) sends speech_start and speech_end
)
STT_QUEUE_MAX = 50
# Sarvam closes a socket after 60 s with no audio; so ping before that.
STT_KEEPALIVE_S = 20
VAD_THRESHOLD = float(os.environ.get("VAD_THRESHOLD", "0.5"))
VAD_MIN_SPEECH_MS = 250  # shorter voiced bursts (clicks, bangs) never start speech
VAD_PREROLL_MS = 300  # audio before the start that is sent too, so the first word is not cut off
# Silence that ends speech. An interview candidate pauses to think, so fewer, longer segments.
# Starting guesses from the plan (Sarvam's old default was 500), not yet measured with Silero.
VAD_SILENCE_MS = 500
VAD_INTERVIEW_SILENCE_MS = 1000
# An interview ends after this long, at the next candidate answer. Caps paid STT minutes and TTS (v2 design, "LLM and Sarvam usage").
INTERVIEW_MAX_SECONDS = 900
# Time one question and its answer take, for keeping time for later stages' minimum questions.
# A starting guess from the v2 design; tune it from the turn log.
SECONDS_PER_QUESTION = 75

SARVAM_TTS_URL = "https://api.sarvam.ai/text-to-speech/stream"
TTS_LANGUAGE = "en-IN"
TTS_MODEL = "bulbul:v3"
TTS_SPEAKER = "suhani"
TTS_OUTPUT_FORMAT = "mp3"
# The interviewer's fixed lines, recorded once per voice (pipeline/fixed_audio.py). Under data/, never committed.
TTS_CACHE_DIR = Path(__file__).resolve().parent.parent / "data" / "tts_cache"

CALENDAR_BACKEND = os.environ.get("CALENDAR_BACKEND", "fake")
GOOGLE_CLIENT_ID = os.environ.get("GOOGLE_CLIENT_ID", "")
GOOGLE_CLIENT_SECRET = os.environ.get("GOOGLE_CLIENT_SECRET", "")
GOOGLE_REFRESH_TOKEN = os.environ.get("GOOGLE_REFRESH_TOKEN", "")
GOOGLE_CALENDAR_ID = os.environ.get("GOOGLE_CALENDAR_ID", "primary")

GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "")
GROQ_MODEL = os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b")
# A disconnected visitor's conversation is kept this long for a reload, then forgotten (server/idle_sessions.py).
SESSION_IDLE_TTL_S = 30 * 60
# Visitors served at once; one more is told the agent is busy. Bounded by Silero CPU per connection and the
# Groq and Sarvam rate limits, so measure it on the real server before raising it.
MAX_SESSIONS = int(os.environ.get("MAX_SESSIONS", "10"))
# Page origins allowed to call the HTTP API from another origin, comma separated (web VITE_API_URL); none by default.
CORS_ORIGINS = [origin.strip() for origin in os.environ.get("CORS_ORIGINS", "").split(",") if origin.strip()]
GROQ_JUDGE_MODEL = os.environ.get("GROQ_JUDGE_MODEL", "llama-3.3-70b-versatile")
