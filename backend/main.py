import logging
import config
from fastapi import FastAPI
from google.genai import errors
from llm import stream_gemini
from pydantic import BaseModel, ConfigDict, Field,model_validator
from prompts import Mode
from collections.abc import AsyncIterator
from fastapi.sse import EventSourceResponse,ServerSentEvent
from fastapi.middleware.cors import CORSMiddleware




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

    #pydantics mode not cut
    @model_validator(mode="after")
    def require_question_for_ask_(self) -> "AskRequest":
        if self.mode == Mode.ASK and not self.question:
            raise ValueError("Question is required when mode is 'ask'.")
        return self


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}

@app.get("/message")
async def get_message() -> dict[str, str]:
    return {"message": "AI book reader API is running successfully!"}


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

    if got_text == False:
        yield ServerSentEvent(
            event="error",
            data={"message": "AI service returned an empty answer. Please try again later."}
        )
    else:
        yield ServerSentEvent(
            event="done",
            data={"message": "Streaming completed."})
