import logging
import uuid
from collections.abc import AsyncIterator
import asyncio
from pathlib import Path

import httpx


from fastapi import FastAPI , HTTPException , UploadFile , status,Depends, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.sse import EventSourceResponse,ServerSentEvent
from fastapi.responses import FileResponse
from google.genai import errors
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field,model_validator

import config
from llm import stream_gemini,stream_chat
from prompts import Mode, Turn, build_chat_prompt
from vector_store import embed_chunks, chunk_rows, book_exists
from retrieval import plan_queries, retrieve
from auth import get_auth_id,get_user_id
from chat_store import save_exchange, load_messages
from db import SessionLocal
from models import Book, Highlight
import storage
from guest_limits import use_guest_question
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy import select


from typing import Annotated
from fastapi import Path as PathParam
from chapters import Chapter, extract_chapters

import pymupdf

from chunking import chunk_pages
from pdf_text import extract_pages



logger = logging.getLogger(__name__)
app = FastAPI(title="AI book reader API")

if not storage.is_enabled():
    logger.warning("SUPABASE_URL is not set: PDFs are kept only on this disk and vanish on redeploy.")

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type","Authorization"],
)

class AskRequest(BaseModel):   
    model_config = ConfigDict(str_strip_whitespace=True)

    mode: Mode = Mode.ASK
    selected_text: str = Field(min_length=1, max_length=10_000)
    question: str | None = Field(default=None,min_length=1, max_length=1_000)

    #mode after is pydantic v2's way of validating after the model is initialized

    @model_validator(mode="after")
    def require_question_for_ask_(self) -> "AskRequest":
        if self.mode == Mode.ASK and not self.question:
            raise ValueError("Question is required when mode is 'ask'.")
        return self
    
class PageRangeOut(BaseModel):
    page_start: int
    page_end: int


class ChatMessage(BaseModel):
    role: str
    content: str
    sources: list[PageRangeOut] | None

class LastPageRequest(BaseModel):
    last_page: int = Field(ge=1)

class LibraryBook(BaseModel):
    book_id: str
    filename: str
    page_count: int
    chunk_count: int
    last_page: int

class HighlightCreate(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    page_number: int = Field(ge=1)
    text: str = Field(min_length=1, max_length=5_000)
    note: str | None = Field(default=None, max_length=5_000)

class HighlightOut(BaseModel):
    id: int
    page_number: int
    text: str
    note: str | None

PDF_SIGNATURE = b"%PDF-"
CHUNK_SIZE = 1024 * 1024  # copy uploads 1 MB at a time

TOP_K = 5  # how many chunks to give Gemini
BOOK_ID_PATTERN = r"^[a-z0-9-]{1,64}$"


class HistoryTurn(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4_000)


class ChatRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    book_id: str = Field(pattern=BOOK_ID_PATTERN)
    question: str = Field(min_length=1, max_length=1_000)
    # The last few messages, so a follow-up like "what did he do next?" can be understood.
    history: list[HistoryTurn] = Field(default_factory=list, max_length=12)
    page_from: int | None = Field(default=None, ge=1)
    page_to: int | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def check_page_range(self) -> "ChatRequest":
        if self.page_from is not None and self.page_to is not None and self.page_from > self.page_to:
            raise ValueError("page_from must be less than or equal to page_to.")
        return self

class BookUploadResponse(BaseModel):
    book_id: str
    filename: str
    size_bytes: int 
    page_count : int
    chunk_count : int


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/ask",response_class=EventSourceResponse,dependencies=[Depends(get_auth_id)])
async def ask(request: AskRequest) -> AsyncIterator[ServerSentEvent]:
    async for event in ask_events(request):
        yield event


async def ask_events(request: AskRequest) -> AsyncIterator[ServerSentEvent]:
    """Stream Gemini's answer about a selected passage. Shared by /ask and /demo/ask."""
    got_text = False
    try:
        async for text in stream_gemini(request.mode, request.selected_text, request.question):
            got_text = True
            yield ServerSentEvent(event="chunk",data={"text": text})    
    except errors.APIError:
        logger.exception("Error while streaming from the Gemini API")
        yield ServerSentEvent(
            event="error",
            data={"message": "AI service failed to answer. Please try again later."}
        )
        return 

    if not got_text:
        yield ServerSentEvent(
            event="error",
            data={"message": "AI service returned an empty answer. Please try again later."}
        )
    else:
        yield ServerSentEvent(
            event="done",
            data={})

def local_pdf(book_id: str) -> Path | None:
    """The book's PDF on this disk, downloaded from Supabase first if the disk was wiped.

    Returns None if no copy exists anywhere.
    """
    path = config.UPLOAD_DIR / f"{book_id}.pdf"
    if path.is_file():
        return path
    try:
        if storage.download_pdf(book_id, path):
            return path
    except httpx.HTTPError:
        logger.exception("Could not download book %s from Supabase", book_id)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not load the book file right now. Please try again in a minute.",
        )
    return None

def check_owner(book_id: str, user_id: int) -> None:
    """Stop with 404 unless this book belongs to this user."""
    with SessionLocal() as session:
        owner_id = session.scalar(select(Book.user_id).where(Book.id == book_id))

        if owner_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found.")
          
        
def require_indexed_book(
        request: ChatRequest,
        user_id: Annotated[int, Depends(get_user_id)],
                         ) -> ChatRequest:
    """Stop with 404 before streaming starts if the book has no embeddings."""
    check_owner(request.book_id, user_id)
    if not book_exists(request.book_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="This book isn't available for chat. Try uploading it again.",
        )
    return request
        
@app.post("/chat", response_class=EventSourceResponse,)
async def chat(
    request: Annotated[ChatRequest,Depends(require_indexed_book)]) -> AsyncIterator[ServerSentEvent]:
    async for event in chat_events(request, save_history=True):
        yield event


async def chat_events(request: ChatRequest, save_history: bool) -> AsyncIterator[ServerSentEvent]:
    """Search the book, then stream Gemini's answer. Shared by /chat and /demo/chat."""
    # 1. Plan: rewrite a follow-up into a full question, and add other wordings (one Gemini call).
    # 2. Retrieve: search with every wording and fuse the results (see retrieval.py).
    #    Both are slow, blocking work, so they run in a separate thread.
    history = [Turn(role=t.role, content=t.content) for t in request.history]
    try:
        plan = await asyncio.to_thread(plan_queries, request.question, history)
        chunks = await asyncio.to_thread(
            retrieve,
            request.book_id,
            plan,
            request.page_from,
            request.page_to,
            TOP_K,
        )
    except (errors.APIError, SQLAlchemyError):   # Gemini (embedding) or Neon (search) failed
        logger.exception("Search failed for book %s", request.book_id)
        yield ServerSentEvent(
            event="error",
            data={"message": "Search failed. Please try again later."},
        )
        return

    # 2. Nothing in range (wrong book_id, or pages beyond the end of the book).
    if not chunks:
        yield ServerSentEvent(
            event="error",
            data={"message": "No text found for this book in the selected pages."},
        )
        return

    # 3. Tell the client what we searched for, and which pages the answer is based on.
    yield ServerSentEvent(
        event="queries",
        data={"standalone": plan.standalone, "variants": plan.variants},
    )
    pages = [{"page_start": c.page_start, "page_end": c.page_end} for c in chunks]
    yield ServerSentEvent(event="sources", data={"pages": pages})

    # 4. Generate: stream Gemini's answer, exactly like /ask does.
    got_text = False
    answer_parts: list[str] = []
    try:
        async for text in stream_chat(build_chat_prompt(request.question, chunks, plan.standalone)):
            got_text = True
            answer_parts.append(text)
            yield ServerSentEvent(event="chunk", data={"text": text})
    except errors.APIError:
        logger.exception("Error while streaming from the Gemini API")
        yield ServerSentEvent(
            event="error",
            data={"message": "AI service failed to answer. Please try again later."},
        )
        return

    if not got_text:
        yield ServerSentEvent(
            event="error",
            data={"message": "AI service returned an empty answer. Please try again later."},
        )
    else:
        if save_history:
            try:
                await asyncio.to_thread(
                    save_exchange, request.book_id, request.question, "".join(answer_parts), pages
                )
            except SQLAlchemyError:
                logger.exception("Could not save chat for book %s", request.book_id)
        yield ServerSentEvent(event="done", data={})

@app.post("/books",status_code=status.HTTP_201_CREATED)
def upload_book(file:UploadFile,user_id :Annotated[int,Depends(get_user_id)]) -> BookUploadResponse:
    header =  file.file.read(len(PDF_SIGNATURE))
    if header != PDF_SIGNATURE:
        raise HTTPException(
            status_code = status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Only  PDF Files are supported",
        )

    book_id = uuid.uuid4().hex
    config.UPLOAD_DIR.mkdir(parents=True,exist_ok=True)
    path = config.UPLOAD_DIR / f"{book_id}.pdf"
    size = len(header)

    try:
        with path.open("wb") as out:
            out.write(header)
            while (True):
                chunk = file.file.read(CHUNK_SIZE)
                if not chunk:
                    break
                size += len(chunk)
                if size > config.MAX_UPLOAD_BYTES:
                    raise HTTPException(
                            status_code = status.HTTP_413_CONTENT_TOO_LARGE,
                            detail=f"File size should not excede {config.MAX_UPLOAD_BYTES}",
                        )
                out.write(chunk)

    except Exception:
        path.unlink(missing_ok=True)
        raise

    # Process the book: extract text → split into chunks → embed (Gemini). Nothing saved yet.
    try:
        pages = extract_pages(path)
        chunks = chunk_pages(book_id, pages)
        vectors = embed_chunks(book_id, chunks)
    except pymupdf.FileDataError:
        path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="This file looks like a PDF but could not be read.",
        )
    except errors.APIError:
        logger.exception("Embedding failed for book %s", book_id)
        path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not process the book right now. Please try again in a minute.",
        )

    # Keep the real copy in Supabase Storage: this disk is wiped on every redeploy.
    try:
        storage.upload_pdf(book_id, path)
    except httpx.HTTPError:
        logger.exception("Could not store book %s in Supabase", book_id)
        path.unlink(missing_ok=True)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not save the book right now. Please try again in a minute.",
        )

    filename = (file.filename or "book.pdf")[:255]
    book = Book(
        id=book_id,
        user_id=user_id,
        filename=filename,
        page_count=len(pages),
        chunk_count=len(chunks),
        chunks=chunk_rows(chunks, vectors),   # saved together with the book (cascade)
    )
    # One transaction: the book row and all its chunks are saved together, or none are.
    try:
        with SessionLocal() as session:
            session.add(book)
            session.commit()
    except SQLAlchemyError:
        logger.exception("Could not save book %s", book_id)
        path.unlink(missing_ok=True)
        try:
            storage.delete_pdf(book_id)   # no DB row, so nobody can ever open this copy
        except httpx.HTTPError:
            logger.exception("Could not remove book %s from Supabase", book_id)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not save the book right now. Please try again in a minute.",
        )

    return BookUploadResponse(
        book_id=book_id,
        filename=file.filename or "book.pdf",
        size_bytes=size,
        page_count=len(pages),
        chunk_count=len(chunks),
    )

@app.put("/books/{book_id}/last-page", status_code=status.HTTP_204_NO_CONTENT)
def save_last_page(
    book_id: Annotated[str, PathParam(pattern=BOOK_ID_PATTERN)],
    request: LastPageRequest,
    user_id: Annotated[int, Depends(get_user_id)],
) -> None:
    with SessionLocal() as session:
        book = session.get(Book, book_id)
        if book is None or book.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found.")
        book.last_page = min(request.last_page, book.page_count)
        session.commit()

@app.get("/books")
def list_books(user_id: Annotated[int, Depends(get_user_id)]) -> list[LibraryBook]:
    query = select(Book).where(Book.user_id==user_id).order_by(Book.created_at.desc())  
    with SessionLocal() as session:
        books = session.scalars(query).all()

    return [
        LibraryBook(
            book_id=book.id,
            filename=book.filename,
            page_count=book.page_count,
            chunk_count=book.chunk_count,
            last_page=book.last_page,
        )
        for book in books
    ]

@app.get("/books/{book_id}/file")
def get_book_file(
    book_id: Annotated[str, PathParam(pattern=BOOK_ID_PATTERN)],
    user_id: Annotated[int, Depends(get_user_id)],
) -> FileResponse:
    check_owner(book_id, user_id)
    path = local_pdf(book_id)
    if path is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="This book's file is no longer on the server. Please upload it again.",
        )
    return FileResponse(path, media_type="application/pdf")

@app.get("/books/{book_id}/messages")
def get_messages(
    book_id: Annotated[str, PathParam(pattern=BOOK_ID_PATTERN)],
    user_id: Annotated[int, Depends(get_user_id)],
) -> list[ChatMessage]:
    check_owner(book_id, user_id)
    return [
        ChatMessage(role=m.role, content=m.content, sources=m.sources)
        for m in load_messages(book_id)
    ]

@app.get("/books/{book_id}/chapters",)
def get_chapters(
    book_id: Annotated[str, PathParam(pattern=BOOK_ID_PATTERN)],
    user_id: Annotated[int, Depends(get_user_id)],
    ) -> list[Chapter]:
    check_owner(book_id,user_id)
    path = local_pdf(book_id)
    if path is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found.")
    return extract_chapters(path)

@app.post("/books/{book_id}/highlights", status_code=status.HTTP_201_CREATED)
def add_highlight(
    book_id: Annotated[str, PathParam(pattern=BOOK_ID_PATTERN)],
    request: HighlightCreate,
    user_id: Annotated[int, Depends(get_user_id)],
) -> HighlightOut:
    with SessionLocal() as session:
        book = session.get(Book, book_id)
        if book is None or book.user_id != user_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Book not found.")
        if request.page_number > book.page_count:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="This page is not in the book.",
            )
        highlight = Highlight(
            book_id=book_id,
            page_number=request.page_number,
            text=request.text,
            note=request.note or None,
        )
        session.add(highlight)
        session.commit()
        return HighlightOut(
            id=highlight.id,
            page_number=highlight.page_number,
            text=highlight.text,
            note=highlight.note,
        )

@app.get("/books/{book_id}/highlights")
def list_highlights(
    book_id: Annotated[str, PathParam(pattern=BOOK_ID_PATTERN)],
    user_id: Annotated[int, Depends(get_user_id)],
) -> list[HighlightOut]:
    check_owner(book_id, user_id)
    query = (
        select(Highlight)
        .where(Highlight.book_id == book_id)
        .order_by(Highlight.page_number, Highlight.id)
    )
    with SessionLocal() as session:
        highlights = session.scalars(query).all()
    return [
        HighlightOut(id=h.id, page_number=h.page_number, text=h.text, note=h.note)
        for h in highlights
    ]

@app.delete(
    "/books/{book_id}/highlights/{highlight_id}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_highlight(
    book_id: Annotated[str, PathParam(pattern=BOOK_ID_PATTERN)],
    highlight_id: int,
    user_id: Annotated[int, Depends(get_user_id)],
) -> None:
    check_owner(book_id, user_id)
    with SessionLocal() as session:
        highlight = session.get(Highlight, highlight_id)
        # 404 (not 403) if it doesn't exist OR belongs to another book,
        # so nobody can delete highlights by guessing ids.
        if highlight is None or highlight.book_id != book_id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Highlight not found.")
        session.delete(highlight)
        session.commit()

@app.get("/me")
def me(auth_id: Annotated[str, Depends(get_auth_id)]) -> dict[str, str]:
    return {"auth_id": auth_id}


# ---------- The free demo book: no sign-in needed ----------
# These routes can only ever reach config.DEMO_BOOK_ID, so guests can never see
# anyone's books. Guests can read and ask; nothing they do is saved.

DEMO_NOT_LOADED = "The demo book isn't available right now. Please try again later."


class DemoChatRequest(ChatRequest):
    # The frontend may leave book_id out; any other book id is rejected (422).
    book_id: str = Field(default=config.DEMO_BOOK_ID, pattern=f"^{config.DEMO_BOOK_ID}$")


def require_guest_chat(request: DemoChatRequest, http_request: Request) -> DemoChatRequest:
    """Runs only after the body is valid, so a bad request never uses up a question."""
    if not book_exists(config.DEMO_BOOK_ID):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=DEMO_NOT_LOADED)
    use_guest_question(http_request)
    return request


def require_guest_ask(request: AskRequest, http_request: Request) -> AskRequest:
    use_guest_question(http_request)
    return request


@app.get("/demo")
def get_demo_book() -> LibraryBook:
    with SessionLocal() as session:
        book = session.get(Book, config.DEMO_BOOK_ID)
    if book is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=DEMO_NOT_LOADED)
    return LibraryBook(
        book_id=book.id,
        filename=book.filename,
        page_count=book.page_count,
        chunk_count=book.chunk_count,
        last_page=1,
    )


@app.get("/demo/file")
def get_demo_file() -> FileResponse:
    path = local_pdf(config.DEMO_BOOK_ID)
    if path is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=DEMO_NOT_LOADED)
    return FileResponse(path, media_type="application/pdf")


@app.get("/demo/chapters")
def get_demo_chapters() -> list[Chapter]:
    path = local_pdf(config.DEMO_BOOK_ID)
    if path is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=DEMO_NOT_LOADED)
    return extract_chapters(path)


@app.post("/demo/chat", response_class=EventSourceResponse)
async def demo_chat(
    request: Annotated[DemoChatRequest, Depends(require_guest_chat)],
) -> AsyncIterator[ServerSentEvent]:
    async for event in chat_events(request, save_history=False):
        yield event


@app.post("/demo/ask", response_class=EventSourceResponse)
async def demo_ask(
    request: Annotated[AskRequest, Depends(require_guest_ask)],
) -> AsyncIterator[ServerSentEvent]:
    async for event in ask_events(request):
        yield event
