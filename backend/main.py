import logging
import config
from fastapi import FastAPI, HTTPException
from google.genai import errors
from llm import ask_gemini
from pydantic import BaseModel, ConfigDict, Field,model_validator
from prompts import Mode

logger = logging.getLogger(__name__)
app = FastAPI(title="AI book reader API")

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

class AskResponse(BaseModel):
    answer: str

@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}

@app.get("/message")
async def get_message() -> dict[str, str]:
    return {"message": "AI book reader API is running successfully!"}

@app.post("/ask")
async def ask(request: AskRequest) -> AskResponse:
    try:
        answer = await ask_gemini(request.mode, request.selected_text, request.question)
    except errors.APIError:
        logger.exception("Error while calling the Gemini API")
        raise HTTPException(
            status_code=502,
            detail="AI service failed to answer.Please try again later."
        )
    
    if not answer:
        raise HTTPException(
            status_code=502,
            detail="AI service returned an empty answer. Please try again later."
        )

    return AskResponse(answer=answer)

