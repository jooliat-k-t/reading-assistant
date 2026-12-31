"""The free demo book: anyone can read it and ask about it without signing in,
but only that one book, only a few questions a day, and nothing is saved."""
import pymupdf
import pytest
from sqlalchemy import func, select

import config
import main
from auth import get_user_id
from chunking import RetrievedChunk
from db import SessionLocal
from guest_limits import allowance
from models import Book, BookChunk, Message
from retrieval import QueryPlan


@pytest.fixture(autouse=True)
def fresh_allowance():
    """autouse: every test in this file starts with a full daily allowance."""
    allowance.reset()


@pytest.fixture
def demo_book(db):
    """Save the demo book (one chunk) and a tiny 3-page PDF with one chapter bookmark."""
    owner_id = get_user_id(config.DEMO_OWNER_AUTH_ID)
    with SessionLocal() as session:
        session.add(Book(
            id=config.DEMO_BOOK_ID,
            user_id=owner_id,
            filename="The Adventures of Sherlock Holmes",
            page_count=3,
            chunk_count=1,
            chunks=[BookChunk(chunk_index=0, page_start=1, page_end=3,
                              text="Holmes", embedding=[0.1] * config.EMBED_DIM)],
        ))
        session.commit()

    config.UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    path = config.UPLOAD_DIR / f"{config.DEMO_BOOK_ID}.pdf"
    with pymupdf.open() as pdf:
        for _ in range(3):
            pdf.new_page()
        pdf.set_toc([[1, "A Scandal in Bohemia", 1]])
        pdf.save(path)
    yield
    path.unlink(missing_ok=True)


@pytest.fixture
def fake_gemini(monkeypatch):
    """Replace search and Gemini with fakes: fast, free, and no internet needed.

    monkeypatch swaps a name for this one test only, and puts the real one back after.
    """
    def fake_plan(question, history):
        return QueryPlan(standalone=question, variants=["another wording"])

    def fake_retrieve(book_id, plan, page_from, page_to, k):
        return [RetrievedChunk(text="Holmes smiled.", page_start=2, page_end=3, distance=0.1)]

    async def fake_stream(*args, **kwargs):
        yield "Elementary"

    monkeypatch.setattr(main, "plan_queries", fake_plan)
    monkeypatch.setattr(main, "retrieve", fake_retrieve)
    monkeypatch.setattr(main, "stream_chat", fake_stream)
    monkeypatch.setattr(main, "stream_gemini", fake_stream)


def ask_demo(client, question="Who is Irene Adler?", ip=None):
    headers = {"cf-connecting-ip": ip} if ip else {}
    return client.post("/demo/chat", json={"question": question}, headers=headers)


def test_guest_can_open_the_demo_book(client, demo_book):
    info = client.get("/demo")
    assert info.status_code == 200
    assert info.json()["book_id"] == config.DEMO_BOOK_ID

    pdf = client.get("/demo/file")
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"

    chapters = client.get("/demo/chapters").json()
    assert [c["title"] for c in chapters] == ["A Scandal in Bohemia"]


def test_demo_routes_say_404_when_the_book_is_not_loaded(client, db, fake_gemini):
    assert client.get("/demo").status_code == 404
    assert client.get("/demo/file").status_code == 404
    assert ask_demo(client).status_code == 404


def test_guest_can_chat_and_nothing_is_saved(client, demo_book, fake_gemini):
    response = ask_demo(client)
    assert response.status_code == 200
    assert "event: queries" in response.text
    assert "another wording" in response.text
    assert "event: sources" in response.text
    assert "Elementary" in response.text
    assert "event: done" in response.text

    with SessionLocal() as session:
        assert session.scalar(select(func.count()).select_from(Message)) == 0


def test_guest_can_explain_a_passage(client, fake_gemini):
    response = client.post("/demo/ask", json={"mode": "explain", "selected_text": "It is a capital mistake."})
    assert response.status_code == 200
    assert "Elementary" in response.text


def test_demo_chat_cannot_reach_other_books(client, demo_book, make_book, fake_gemini):
    someone_elses = make_book("user_a")
    response = client.post("/demo/chat", json={"book_id": someone_elses, "question": "Hi"})
    assert response.status_code == 422


def test_each_visitor_has_a_daily_limit(client, demo_book, fake_gemini, monkeypatch):
    monkeypatch.setattr(config, "GUEST_DAILY_QUESTIONS", 2)
    assert ask_demo(client, ip="1.1.1.1").status_code == 200
    assert ask_demo(client, ip="1.1.1.1").status_code == 200

    blocked = ask_demo(client, ip="1.1.1.1")
    assert blocked.status_code == 429
    assert "Sign in" in blocked.json()["detail"]

    assert ask_demo(client, ip="2.2.2.2").status_code == 200   # a different visitor


def test_all_guests_share_a_daily_total(client, demo_book, fake_gemini, monkeypatch):
    monkeypatch.setattr(config, "GUEST_DAILY_TOTAL", 3)
    for ip in ["1.1.1.1", "2.2.2.2", "3.3.3.3"]:
        assert ask_demo(client, ip=ip).status_code == 200
    assert ask_demo(client, ip="4.4.4.4").status_code == 429   # new IPs don't help


def test_a_bad_request_does_not_use_up_a_question(client, demo_book, fake_gemini, monkeypatch):
    monkeypatch.setattr(config, "GUEST_DAILY_QUESTIONS", 1)
    assert ask_demo(client, question="").status_code == 422   # empty question
    assert ask_demo(client).status_code == 200                # still has its 1 question


def test_signed_in_routes_still_need_a_login(client):
    assert client.post("/chat", json={"book_id": config.DEMO_BOOK_ID, "question": "Hi"}).status_code == 401
    assert client.post("/ask", json={"mode": "explain", "selected_text": "Hi"}).status_code == 401


def test_chat_accepts_recent_history_but_not_too_much(client, demo_book, fake_gemini):
    turn = {"role": "user", "content": "Who is Jabez Wilson?"}
    ok = client.post("/demo/chat", json={"question": "What did he do next?", "history": [turn] * 4})
    assert ok.status_code == 200
    too_long = client.post("/demo/chat", json={"question": "Hi", "history": [turn] * 13})
    assert too_long.status_code == 422
