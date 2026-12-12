import logging
import uuid
from collections.abc import AsyncIterator
import asyncio


from fastapi import FastAPI , HTTPException , UploadFile , status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.sse import EventSourceResponse,ServerSentEvent
from google.genai import errors
from pydantic import BaseModel, ConfigDict, Field,model_validator

import config
from llm import stream_gemini,stream_chat
from prompts import Mode,build_chat_prompt
from vector_store import search




logger = logging.getLogger(__name__)
app = FastAPI(title="AI book reader API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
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
PDF_SIGNATURE = b"%PDF-"
CHUNK_SIZE = 1024 * 1024  # copy uploads 1 MB at a time

TOP_K = 5  # how many chunks to give Gemini


class ChatRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)

    book_id: str = Field(pattern=r"^[a-z0-9-]{1,64}$")
    question: str = Field(min_length=1, max_length=1_000)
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


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/ask",response_class=EventSourceResponse)
async def ask(request: AskRequest) -> AsyncIterator[ServerSentEvent]:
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
@app.post("/chat", response_class=EventSourceResponse)
async def chat(request: ChatRequest) -> AsyncIterator[ServerSentEvent]:
    # 1. Retrieve: find the chunks closest to the question, in this book and page range.
    #    search() is slow, blocking work, so run it in a separate thread.
    try:
        chunks = await asyncio.to_thread(
            search,
            request.book_id,
            request.question,
            request.page_from,
            request.page_to,
            TOP_K,
        )
    except errors.APIError:
        logger.exception("Error while embedding the question")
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

    # 3. Tell the client which pages the answer is based on.
    yield ServerSentEvent(
        event="sources",
        data={"pages": [{"page_start": c.page_start, "page_end": c.page_end} for c in chunks]},
    )

    # 4. Generate: stream Gemini's answer, exactly like /ask does.
    got_text = False
    try:
        async for text in stream_chat(build_chat_prompt(request.question, chunks)):
            got_text = True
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
        yield ServerSentEvent(event="done", data={})

@app.post("/books",status_code=status.HTTP_201_CREATED)
def upload_book(file:UploadFile) -> BookUploadResponse:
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

    return BookUploadResponse(
        book_id=book_id,
        filename=file.filename or "book.pdf",
        size_bytes=size
    )        