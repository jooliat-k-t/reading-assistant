import chromadb

import config
from chunking import Chunk,RetrievedChunk
from embeddings import embed_documents,embed_query
from typing import Any

_client = chromadb.PersistentClient(
    path=str(config.CHROMA_DIR),
    settings=chromadb.Settings(anonymized_telemetry=False),
)

# One collection per embedding model: vectors from different models must never mix.
_collection = _client.get_or_create_collection(
    name=f"chunks__{config.GEMINI_EMBED_MODEL}__{config.EMBED_DIM}",
    configuration={"hnsw": {"space": "cosine"}},
    metadata={"embed_model": config.GEMINI_EMBED_MODEL, "embed_dim": config.EMBED_DIM},
    embedding_function=None,  # we always pass our own vectors
)


def save_chunks(book_id: str, chunks: list[Chunk]) -> int:
    """Replace everything stored for `book_id` with `chunks`. Returns how many were saved."""
    vectors = embed_documents([c.text for c in chunks])  # slow, may fail -> do it first

    ids:list[str] = []
    metadatas:list[dict[str,str|int]] = []
    for c in chunks:
        if c.book_id != book_id:
            raise ValueError(f"chunk {c.chunk_index} belongs to {c.book_id!r}, not {book_id!r}")
        ids.append(f"{book_id}:{c.chunk_index}")
        metadatas.append({
            "book_id":book_id,
            "chunk_index":c.chunk_index,
            "page_start":c.page_start,
            "page_end":c.page_end})

    delete_book(book_id)
    if chunks:
        _collection.add(
            ids=ids,
            embeddings=vectors,
            documents=[c.text for c in chunks],
            metadatas=metadatas,
        )
    return len(chunks)


def delete_book(book_id: str) -> None:
    _collection.delete(where={"book_id": book_id})

def book_exists(book_id: str) -> bool:
    """True if at least one chunk of this book is stored."""
    result = _collection.get(where={"book_id": book_id},limit=1,include=[])

    return (len(result["ids"]) > 0)
    
def search(
    book_id: str,
    question: str,
    page_from: int | None = None,
    page_to: int | None = None,
    k: int = 5,
) -> list[RetrievedChunk]:
    """Return the k chunks of `book_id` closest to `question`, limited to a page range."""
      
    conditions: list[dict[str, Any]] = [{"book_id": book_id}]
    if page_to is not None:
        conditions.append({"page_start": {"$lte": page_to}})
    if page_from is not None:
        conditions.append({"page_end": {"$gte": page_from}})
    where: dict[str, Any] = conditions[0] if len(conditions) == 1 else {"$and": conditions}
    
    result = _collection.query(
        query_embeddings=[embed_query(question)],
        n_results=k,
        where=where,
        include=["documents", "metadatas", "distances"],
    )
    docs = (result["documents"] or [[]])[0]
    metas = (result["metadatas"] or [[]])[0]
    dists = (result["distances"] or [[]])[0]
    return [
        RetrievedChunk(
            text=doc,
            page_start=int(meta["page_start"]),
            page_end=int(meta["page_end"]),
            distance=dist,
        )
        for doc, meta, dist in zip(docs, metas, dists)
    ]

if __name__ == "__main__":
    import sys
    from pathlib import Path

    from chunking import chunk_pages
    from embeddings import embed_query
    from pdf_text import extract_pages

    book_id = "test-book"
    chunks = chunk_pages(book_id, extract_pages(Path(sys.argv[1])))
    saved = save_chunks(book_id, chunks)
    print(f"saved {saved} chunks; collection holds {_collection.count()} in total")

    result = _collection.query(
        query_embeddings=[embed_query(sys.argv[2])],
        n_results=2,
        where={"book_id": book_id},
    )
    for id_, meta, dist in zip(result["ids"][0], result["metadatas"][0], result["distances"][0]):
        print(f"distance {dist:.3f}  {id_}  pages {meta['page_start']}-{meta['page_end']}")