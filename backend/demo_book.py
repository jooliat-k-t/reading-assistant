"""Build and load the free demo book: The Adventures of Sherlock Holmes (public domain).

    python demo_book.py build   # download the text and make uploads/demo-sherlock-holmes.pdf
    python demo_book.py load    # build if needed, then embed it (Gemini), store the PDF
                                # (Supabase) and save the book + chunks (Neon)

Run `load` once per database. Running it again replaces the old copy.
The text comes from Project Gutenberg as plain text; we turn it into a PDF with
pymupdf's Story (HTML -> PDF), then add bookmarks so chapters.py finds the 12 stories.
"""
import html
import re
import sys
import time

import httpx
import pymupdf

import config

SOURCE_URL = "https://www.gutenberg.org/cache/epub/1661/pg1661.txt"
TITLE = "The Adventures of Sherlock Holmes"
AUTHOR = "Arthur Conan Doyle"
PDF_PATH = config.UPLOAD_DIR / f"{config.DEMO_BOOK_ID}.pdf"

# A story title line, e.g. "VII. THE ADVENTURE OF THE BLUE CARBUNCLE".
STORY_HEADING = re.compile(r"^[IVX]+\. [A-Z’' -]+$")
# A part number inside a story, e.g. "II."
PART_HEADING = re.compile(r"^[IVX]+\.$")
SMALL_WORDS = {"a", "an", "and", "in", "of", "the", "with"}

# Gemini's free tier allows about 30,000 embedding tokens a minute. One chunk is
# ~500 tokens, so 20 chunks every 25 seconds stays just under it (~24,000 a minute).
# Slower than one big burst, but it never has to wait for rate-limit retries.
EMBED_SLICE = 20
PAUSE_SECONDS = 25

CSS = """
body { font-family: serif; font-size: 11pt; line-height: 1.45; }
p { text-align: justify; margin: 0 0 6pt 0; }
h1 { font-size: 24pt; text-align: center; margin-top: 120pt; }
h2 { font-size: 18pt; margin: 0 0 14pt 0; }
h3 { font-size: 12pt; text-align: center; margin: 12pt 0 8pt 0; }
.byline { text-align: center; font-style: italic; }
"""


def download_text() -> str:
    """The book's text without Project Gutenberg's header and licence footer."""
    response = httpx.get(SOURCE_URL, follow_redirects=True, timeout=60,
                         headers={"User-Agent": "book-reader-demo-builder"})
    response.raise_for_status()
    text = response.text.replace("\r\n", "\n")
    body = text.split("*** START OF THE PROJECT GUTENBERG EBOOK", 1)[1].split("***", 1)[1]
    return body.split("*** END OF THE PROJECT GUTENBERG EBOOK", 1)[0]


def title_case(heading: str) -> str:
    """ "THE ADVENTURE OF THE BLUE CARBUNCLE" -> "The Adventure of the Blue Carbuncle" """
    words = heading.lower().split()
    return " ".join(
        w if i > 0 and w in SMALL_WORDS else "-".join(part.capitalize() for part in w.split("-"))
        for i, w in enumerate(words)
    )


def to_html(body: str) -> tuple[str, list[str]]:
    """Turn the plain text into HTML. Also returns the story titles, in order."""
    blocks = [" ".join(b.split()) for b in re.split(r"\n\s*\n", body) if b.strip()]
    first_story = next(i for i, b in enumerate(blocks) if STORY_HEADING.match(b))  # skips the contents list

    titles: list[str] = []
    parts = [f"<h1>{TITLE}</h1>", f'<p class="byline">by {AUTHOR}</p>']
    for block in blocks[first_story:]:
        if STORY_HEADING.match(block):
            titles.append(title_case(block.split(". ", 1)[1]))
            parts.append(f'<h2 style="page-break-before: always">{html.escape(titles[-1])}</h2>')
        elif PART_HEADING.match(block):
            parts.append(f"<h3>{block}</h3>")
        else:
            # Gutenberg marks italics as _word_.
            parts.append("<p>" + re.sub(r"_(.+?)_", r"<i>\1</i>", html.escape(block)) + "</p>")
    return "".join(parts), titles


def build() -> None:
    page_html, titles = to_html(download_text())
    story = pymupdf.Story(html=page_html, user_css=CSS)
    page_size = pymupdf.paper_rect("a5")
    text_area = page_size + (40, 45, -40, -45)   # margins: left, top, right, bottom

    PDF_PATH.parent.mkdir(parents=True, exist_ok=True)
    draft = PDF_PATH.with_name(PDF_PATH.name + ".draft")
    writer = pymupdf.DocumentWriter(str(draft))
    more = True
    while more:   # one loop = one page, until the whole story is placed
        device = writer.begin_page(page_size)
        more, _ = story.place(text_area)
        story.draw(device)
        writer.end_page()
    writer.close()

    # Bookmarks: find the page each story starts on, so the reader can show chapters.
    with pymupdf.open(draft) as doc:
        toc, search_from = [], 0
        for title in titles:
            for page_index in range(search_from, doc.page_count):
                if doc[page_index].search_for(title[:30]):
                    toc.append([1, title, page_index + 1])
                    search_from = page_index + 1
                    break
        if len(toc) != len(titles):
            raise RuntimeError(f"Found {len(toc)} of {len(titles)} stories in the PDF")
        doc.set_toc(toc)
        doc.set_metadata({"title": TITLE, "author": AUTHOR})
        doc.save(PDF_PATH, garbage=3, deflate=True)
        print(f"Built {PDF_PATH} ({doc.page_count} pages, {len(toc)} stories)")
    draft.unlink()


def embed_steadily(book_id: str, chunks: list) -> list[list[float]]:
    """Embed a few chunks at a time with a pause in between, printing progress."""
    from vector_store import embed_chunks

    vectors: list[list[float]] = []
    for start in range(0, len(chunks), EMBED_SLICE):
        vectors.extend(embed_chunks(book_id, chunks[start:start + EMBED_SLICE]))
        print(f"  {len(vectors)}/{len(chunks)} chunks embedded", flush=True)
        if len(vectors) < len(chunks):
            time.sleep(PAUSE_SECONDS)
    return vectors


def load() -> None:
    # Imported here so `build` works without a database or Gemini key.
    from auth import get_user_id
    from chunking import chunk_pages
    from db import SessionLocal
    from models import Book
    from pdf_text import extract_pages
    import storage
    from vector_store import chunk_rows

    if not PDF_PATH.is_file():
        build()
    book_id = config.DEMO_BOOK_ID
    pages = extract_pages(PDF_PATH)
    chunks = chunk_pages(book_id, pages)
    minutes = len(chunks) / EMBED_SLICE * PAUSE_SECONDS / 60
    print(f"Embedding {len(chunks)} chunks with Gemini (about {minutes:.0f} minutes)...", flush=True)
    vectors = embed_steadily(book_id, chunks)

    storage.upload_pdf(book_id, PDF_PATH)   # x-upsert: replaces an older copy
    owner_id = get_user_id(config.DEMO_OWNER_AUTH_ID)
    with SessionLocal() as session:
        # One transaction: the old copy is removed and the new one saved together.
        old = session.get(Book, book_id)
        if old is not None:
            session.delete(old)   # its chunks go too (ON DELETE CASCADE)
            session.flush()
        session.add(Book(
            id=book_id,
            user_id=owner_id,
            filename=TITLE,
            page_count=len(pages),
            chunk_count=len(chunks),
            chunks=chunk_rows(chunks, vectors),
        ))
        session.commit()
    print(f"Saved {TITLE}: {len(pages)} pages, {len(chunks)} chunks")


if __name__ == "__main__":
    commands = {"build": build, "load": load}
    if len(sys.argv) != 2 or sys.argv[1] not in commands:
        sys.exit("Usage: python demo_book.py build|load")
    commands[sys.argv[1]]()
