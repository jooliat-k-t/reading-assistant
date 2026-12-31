"""Shared test setup. pytest loads this file before any test file.

Fake settings are set BEFORE the app is imported, so tests can never touch
the real Neon database, Supabase bucket or Gemini key from backend/.env.
Keep the imports of the app BELOW the os.environ lines.

Tests that use the database need the test container running:
    docker compose up -d test-db
"""
import os
import tempfile
import uuid
from pathlib import Path

# config.py calls load_dotenv(), which never overwrites a variable that is
# already set. So these fake values win over whatever is in backend/.env.
os.environ["GEMINI_API_KEY"] = "test-key-not-real"
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "postgresql://test:test@localhost:55432/reader_test"
)
os.environ["CLERK_ISSUER"] = "https://clerk.test.invalid"
os.environ["SUPABASE_URL"] = ""            # empty = storage switched off
os.environ["SUPABASE_SECRET_KEY"] = ""
os.environ["CORS_ORIGINS"] = "http://localhost:3000"
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="reader-tests-")  # test uploads go here

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from auth import get_auth_id, get_user_id
from db import SessionLocal, engine
from main import app
from models import Book

BACKEND_DIR = Path(__file__).parent


@pytest.fixture
def client() -> TestClient:
    """A fake browser that calls our API in memory, without starting a server."""
    return TestClient(app)


@pytest.fixture(scope="session")
def database():
    """Once per test run: wipe the test database and build our tables with Alembic."""
    if engine.url.host not in ("localhost", "127.0.0.1"):
        pytest.exit(f"Refusing to wipe a database that is not local: {engine.url.host}")
    try:
        with engine.begin() as conn:
            conn.execute(text("DROP SCHEMA public CASCADE"))
            conn.execute(text("CREATE SCHEMA public"))
    except OperationalError:
        pytest.exit("The test database is not running. Start it with: docker compose up -d test-db")
    # The same migrations Neon got, so the tests also prove the migrations work.
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")
    return engine


@pytest.fixture
def db(database):
    """Before each test: empty every table, so tests can't affect each other."""
    with database.begin() as conn:
        conn.execute(text(
            "TRUNCATE users, books, chats, messages, highlights, chunks RESTART IDENTITY CASCADE"
        ))


@pytest.fixture
def as_user(db):
    """Call as_user("user_a") inside a test to act as that signed-in user."""
    def sign_in(auth_id: str) -> None:
        # Skip the real Clerk check: get_auth_id now just returns this id.
        app.dependency_overrides[get_auth_id] = lambda: auth_id

    yield sign_in
    app.dependency_overrides.clear()


@pytest.fixture
def make_book(db):
    """Call make_book("user_a") to save a book row owned by that user. Returns its id."""
    def create(auth_id: str, page_count: int = 10) -> str:
        user_id = get_user_id(auth_id)   # the real function: adds the user row if needed
        book_id = uuid.uuid4().hex
        with SessionLocal() as session:
            session.add(Book(
                id=book_id,
                user_id=user_id,
                filename="test-book.pdf",
                page_count=page_count,
                chunk_count=0,
            ))
            session.commit()
        return book_id

    return create
