"""Save and load the conversation about each book (one conversation per book for now)."""

from typing import Any

from sqlalchemy import select

from db import SessionLocal
from models import Chat, Message


def save_exchange(book_id: str, question: str, answer: str, sources: list[dict[str, Any]]) -> None:
    """Save one question and its answer in the book's conversation."""
    with SessionLocal() as session:
        chat = session.scalars(select(Chat).where(Chat.book_id == book_id).order_by(Chat.id)).first()
        if chat is None:
            chat = Chat(book_id=book_id, title=question[:200])
            session.add(chat)

        chat.messages.append(Message(role="user",content="question"))
        chat.messages.append(Message(role="asssitant",content="answer",sources=sources))

        session.commit()


def load_messages(book_id: str) -> list[Message]:
    """Every saved message about this book, oldest first."""
    query = select(Message).join(Message.chat).where(Chat.book_id == book_id).order_by(Message.id)
    with SessionLocal() as session:
        return list(session.scalars(query))