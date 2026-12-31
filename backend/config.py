import os
from pathlib import Path
from dotenv import load_dotenv

ENV_PATH = Path(__file__).resolve().parent/ ".env"
load_dotenv(dotenv_path=ENV_PATH)   

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY","").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL") or "gemini-3.5-flash-lite"
GEMINI_EMBED_MODEL = os.getenv("GEMINI_EMBED_MODEL") or "gemini-embedding-001"
EMBED_DIM = 768

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = Path(os.getenv("DATA_DIR") or BASE_DIR)
UPLOAD_DIR = DATA_DIR / "uploads"   # only a cache: the real PDFs are in Supabase Storage
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
MAX_UPLOAD_MB = int(os.getenv("MAX_UPLOAD_MB") or "50")
MAX_UPLOAD_BYTES = MAX_UPLOAD_MB * 1024 * 1024
CLERK_ISSUER = os.getenv("CLERK_ISSUER", "").strip().rstrip("/")

# Supabase Storage keeps the PDFs. Leave SUPABASE_URL empty to keep files only on this disk.
SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
SUPABASE_SECRET_KEY = os.getenv("SUPABASE_SECRET_KEY", "").strip()
SUPABASE_BUCKET = os.getenv("SUPABASE_BUCKET", "books").strip()

# The free demo book anyone can read and chat with, without signing in (see demo_book.py).
DEMO_BOOK_ID = "demo-sherlock-holmes"
DEMO_OWNER_AUTH_ID = "demo"   # Clerk ids start with "user_", so no real user can get this one
# Guests share your Gemini quota, so they get a small daily allowance.
GUEST_DAILY_QUESTIONS = int(os.getenv("GUEST_DAILY_QUESTIONS") or "15")    # per visitor
GUEST_DAILY_TOTAL = int(os.getenv("GUEST_DAILY_TOTAL") or "200")          # all guests together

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