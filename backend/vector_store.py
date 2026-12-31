"""Book chunks and their embeddings, stored in Postgres (Neon) with pgvector.

Upload:  embed_chunks() (slow, calls Gemini, no database)
         -> chunk_rows() (turns them into BookChunk rows, saved together with the Book row)
Chat:    book_exists() -> search(), or search_by_vector() when the question is already embedded
"""
from sqlalchemy import select

from chunking import Chunk, RetrievedChunk
from db import SessionLocal
from embeddings import embed_documents, embed_query
from models import BookChunk


def embed_chunks(book_id: str, chunks: list[Chunk]) -> list[list[float]]:
    """Ask Gemini for one embedding per chunk. Slow and may fail, so it runs before any saving."""
    for c in chunks:
        if c.book_id != book_id:
            raise ValueError(f"chunk {c.chunk_index} belongs to {c.book_id!r}, not {book_id!r}")
    return embed_documents([c.text for c in chunks])


def chunk_rows(chunks: list[Chunk], vectors: list[list[float]]) -> list[BookChunk]:
    """Pair each chunk with its embedding as a database row (not saved yet)."""
    if len(chunks) != len(vectors):
        raise ValueError(f"{len(chunks)} chunks but {len(vectors)} embeddings")
    return [
        BookChunk(
            chunk_index=c.chunk_index,
            page_start=c.page_start,
            page_end=c.page_end,
            text=c.text,
            embedding=vector,
        )
        for c, vector in zip(chunks, vectors)
    ]


def book_exists(book_id: str) -> bool:
    """True if at least one chunk of this book is stored."""
    query = select(BookChunk.id).where(BookChunk.book_id == book_id).limit(1)
    with SessionLocal() as session:
        return session.scalar(query) is not None


def search(
    book_id: str,
    question: str,
    page_from: int | None = None,
    page_to: int | None = None,
    k: int = 5,
) -> list[RetrievedChunk]:
    """Return the k chunks of `book_id` closest to `question`, limited to a page range."""
    return search_by_vector(book_id, embed_query(question), page_from, page_to, k)   # Gemini call


def search_by_vector(
    book_id: str,
    question_vector: list[float],
    page_from: int | None = None,
    page_to: int | None = None,
    k: int = 5,
) -> list[RetrievedChunk]:
    """Like search(), for a question that is already embedded. No Gemini call."""
    # pgvector's <=> operator: 0 = same direction, 1 = unrelated, 2 = opposite.
    distance = BookChunk.embedding.cosine_distance(question_vector).label("distance")

    query = (
        select(BookChunk.text, BookChunk.page_start, BookChunk.page_end, distance)
        .where(BookChunk.book_id == book_id)
    )

    if page_from is not None:
        query = query.where(BookChunk.page_end >= page_from)

    if page_to is not None:
        query = query.where(BookChunk.page_start <= page_to)
    query = query.order_by(distance).limit(k)

    with SessionLocal() as session:
        rows = session.execute(query).all()
    return [
        RetrievedChunk(
            text=row.text,
            page_start=row.page_start,
            page_end=row.page_end,
            distance=float(row.distance),
        )
        for row in rows
    ]


if __name__ == "__main__":
    # Search a book that is already saved: python vector_store.py <book_id> "your question"
    import sys

    for found in search(sys.argv[1], sys.argv[2], k=3):
        print(f"distance {found.distance:.3f}  pages {found.page_start}-{found.page_end}  "
              f"{found.text[:80]}...")
