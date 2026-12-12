from google import genai
from google.genai import types
from prompts import Mode,build_prompt, SYSTEM_INSTRUCTION,CHAT_SYSTEM_INSTRUCTION
import config
from collections.abc import AsyncIterator

# One client for the whole app; it reuses network connections.
client = genai.Client(api_key=config.GEMINI_API_KEY)



async def stream_gemini(
        mode: Mode,selected_text: str, question: str | None = None
) -> AsyncIterator[str]:
    stream = await client.aio.models.generate_content_stream(
        model=config.GEMINI_MODEL,
        contents=build_prompt(mode, selected_text, question),
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.3,
        ),
    )
    async for chunk in stream:
        if chunk.text:
            yield chunk.text

async def stream_chat(prompt: str) -> AsyncIterator[str]:
    """Stream Gemini's answer to a /chat prompt (book excerpts + question)."""
    stream = await client.aio.models.generate_content_stream(
        model=config.GEMINI_MODEL,
        contents=prompt,
        config=types.GenerateContentConfig(
            system_instruction=CHAT_SYSTEM_INSTRUCTION,
            temperature=0.3,
        ),
    )
    async for chunk in stream:
        if chunk.text:
            yield chunk.text            