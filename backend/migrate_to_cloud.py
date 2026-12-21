"""One-time move of books uploaded before Neon chunks and Supabase Storage existed.

For every book row in Neon:
  1. copy its chunks + embeddings from the local ChromaDB folder into the chunks table
     (no Gemini calls: the embeddings are copied, not recomputed)
  2. upload its PDF to Supabase Storage if it is on this disk

Safe to run twice: books that already have chunks are skipped, and uploads overwrite.
Run from backend/ with the venv active:  python migrate_to_cloud.py
"""
import chromadb
from sqlalchemy import func, select

import config
import storage
from db import SessionLocal
from models import Book, BookChunk

# The collection name vector_store.py used before the move to pgvector.
COLLECTION = f"chunks__{config.GEMINI_EMBED_MODEL}__{config.EMBED_DIM}"


def chroma_rows(collection: chromadb.Collection, book_id: str) -> list[BookChunk]:
    """Read one book's chunks from ChromaDB and turn them into (unsaved) BookChunk rows."""
    result = collection.get(
        where={"book_id": book_id},
        include=["documents", "metadatas", "embeddings"],
    )
    rows = [
        BookChunk(
            book_id=book_id,
            chunk_index=int(meta["chunk_index"]),
            page_start=int(meta["page_start"]),
            page_end=int(meta["page_end"]),
            text=text,
            embedding=vector,
        )
        for text, meta, vector in zip(
            result["documents"] or [], result["metadatas"] or [], result["embeddings"]
        )
    ]
    return sorted(rows, key=lambda row: row.chunk_index)   # ChromaDB returns them in any order


def main() -> None:
    client = chromadb.PersistentClient(
        path=str(config.CHROMA_DIR),
        settings=chromadb.Settings(anonymized_telemetry=False),
    )
    collection = client.get_collection(COLLECTION)

    with SessionLocal() as session:
        books = session.scalars(select(Book).order_by(Book.created_at)).all()
        print(f"{len(books)} books in Neon")

        for book in books:
            label = f"{book.filename} ({book.id[:8]})"

            # 1. Chunks: skip books that already have them (a second run, or uploaded after the move).
            already = session.scalar(
                select(func.count()).select_from(BookChunk).where(BookChunk.book_id == book.id)
            )
            if already:
                print(f"  {label}: already has {already} chunks, skipped")
            else:
                rows = chroma_rows(collection, book.id)
                # Never save a half-copied book: it would be skipped forever as "already has chunks".
                if len(rows) != book.chunk_count:
                    print(f"  {label}: WARNING ChromaDB has {len(rows)} chunks, "
                          f"expected {book.chunk_count}; skipped")
                    continue
                session.add_all(rows)
                session.commit()           # one book per transaction: a crash keeps earlier books
                print(f"  {label}: copied {len(rows)} chunks")

            # 2. PDF: upload the local copy to Supabase (x-upsert, so running twice is fine).
            path = config.UPLOAD_DIR / f"{book.id}.pdf"
            if path.is_file():
                storage.upload_pdf(book.id, path)
                print(f"  {label}: PDF uploaded to Supabase")
            else:
                print(f"  {label}: no PDF on this disk, nothing to upload")


if __name__ == "__main__":
    if not storage.is_enabled():
        raise SystemExit("Set SUPABASE_URL and SUPABASE_SECRET_KEY in backend/.env first.")
    main()
