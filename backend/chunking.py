import sys
from dataclasses import dataclass
from pathlib import Path

from pdf_text import PageText, extract_pages

CHUNK_WORDS = 375    # ≈ 500 tokens (1 token ≈ 0.75 English words)
OVERLAP_WORDS = 50   # ≈ 13% of each chunk is repeated from the previous one
assert OVERLAP_WORDS < CHUNK_WORDS, "overlap must be smaller than the chunk"


@dataclass(frozen=True)
class Chunk:
    book_id: str
    chunk_index: int
    page_start: int
    page_end: int
    text: str

@dataclass(frozen=True)
class RetrievedChunk:
    """A chunk returned by search, with its distance to the question (lower = closer)."""
    text: str
    page_start: int
    page_end: int
    distance: float    


def chunk_pages(book_id: str, pages: list[PageText]) -> list[Chunk]:
    """Split the book into overlapping word windows, each tagged with its pages."""
    # One flat stream of (word, page_number) pairs for the whole book.
    words: list[tuple[str, int]] = [
        (word, page.page_number) for page in pages for word in page.text.split()
    ]

    chunks: list[Chunk] = []
    step = CHUNK_WORDS - OVERLAP_WORDS

    for start in range(0, len(words), step):
        window = words[start : start + CHUNK_WORDS]
        chunks.append(
            Chunk(
                book_id=book_id,
                chunk_index=len(chunks),
                page_start=window[0][1],
                page_end=window[-1][1],
                text=" ".join(word for word, _ in window),
            )
        )
        if start + CHUNK_WORDS >= len(words):
            break  # this window reached the end; the next one would be pure overlap

    return chunks


if __name__ == "__main__":
    pages = extract_pages(Path(sys.argv[1]))
    chunks = chunk_pages("test-book", pages)
    total_words = sum(len(p.text.split()) for p in pages)
    print(f"{len(pages)} pages, {total_words} words -> {len(chunks)} chunks")

    for c in chunks[:2]:
        print(f"--- chunk {c.chunk_index}: pages {c.page_start}-{c.page_end}, "
              f"{len(c.text.split())} words ---")
        print(c.text[:200], "...")

    first, second = chunks[0].text.split(), chunks[1].text.split()
    print("overlap ok:", first[-OVERLAP_WORDS:] == second[:OVERLAP_WORDS])
    last_word = pages[-1].text.split()[-1] if pages[-1].text else "?"
    print("last chunk ends the book:", chunks[-1].text.split()[-1] == last_word)