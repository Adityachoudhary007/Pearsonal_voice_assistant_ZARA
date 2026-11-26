import os

from dotenv import load_dotenv

try:
    import truststore

    truststore.inject_into_ssl()
except Exception:
    pass

load_dotenv(override=False)

ASSISTANT_NAME = os.getenv("ZARA_NAME", "zara").lower()
DB_PATH = os.getenv("ZARA_DB_PATH", "zara.db")
COOKIES_PATH = os.getenv("ZARA_COOKIES_PATH", os.path.join("engine", "cookies.json"))
PICOVOICE_ACCESS_KEY = os.getenv("PICOVOICE_ACCESS_KEY", "")
COUNTRY_CODE = os.getenv("ZARA_COUNTRY_CODE", "+91")
ENABLE_FACE_AUTH = os.getenv("ZARA_ENABLE_FACE_AUTH", "true").lower() in ("1", "true", "yes")
ENABLE_ADB_ON_STARTUP = os.getenv("ZARA_ENABLE_ADB", "false").lower() in ("1", "true", "yes")
FACE_CONFIDENCE_THRESHOLD = float(os.getenv("ZARA_FACE_THRESHOLD", "70"))

# AI & Voice defaults (overridable via .env or UI settings in zara.db)
AI_PROVIDER = os.getenv("ZARA_AI_PROVIDER", "auto").lower()
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")
OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_MODEL = os.getenv("GROQ_MODEL", "llama-3.3-70b-versatile")

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2")

TTS_ENGINE = os.getenv("ZARA_TTS_ENGINE", "edge").lower()
EDGE_TTS_VOICE = os.getenv("ZARA_EDGE_VOICE", "en-IN-NeerjaNeural")
