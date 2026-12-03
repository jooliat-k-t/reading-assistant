import os
from pathlib import Path
from dotenv import load_dotenv

ENV_PATH = Path(__file__).resolve().parent/ ".env"
load_dotenv(dotenv_path=ENV_PATH)   

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY","").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite"

ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
CORS_ORIGINS = []
for origin in ORIGINS:
    cleaned_origin = origin.strip().rstrip("/")
    if cleaned_origin:
        CORS_ORIGINS.append(cleaned_origin)

if not GEMINI_API_KEY:
    raise RuntimeError(
        "GEMINI_API_KEY is missing. "
        f"Add it to {ENV_PATH} (see .env.example) or set it as an environment variable."
    )