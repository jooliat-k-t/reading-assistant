from sqlalchemy import func, select
from sqlalchemy.orm import Session

from db import engine
from models import Book, Chat, Highlight, Message, User

with Session(engine) as session:
    user = User(auth_id="test-user")
    book = Book(id="test-book", user=user, filename="test.pdf", page_count=10, chunk_count=5)
    chat = Chat(book=book, title="Who is Vasher?")
    chat.messages = [
        Message(role="user", content="Who is Vasher?"),
        Message(role="assistant", content="A prisoner.", sources=[{"page_start": 10, "page_end": 11}]),
    ]
    book.highlights = [Highlight(page_number=3, text="It's funny")]
    session.add(user)
    session.flush()  # send the SQL now, but don't save permanently yet

    session.refresh(book)  # read back what Postgres filled in
    print("last_page:", book.last_page)
    print("messages:", [m.role for m in book.chats[0].messages])

    session.delete(book)
    session.flush()
    print("messages after deleting the book:", session.scalar(select(func.count()).select_from(Message)))

    session.rollback()  # cancel everything: nothing stays in Neon