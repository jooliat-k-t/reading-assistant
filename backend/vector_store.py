import chromadb

import config
from chunking import Chunk
from embeddings import embed_documents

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