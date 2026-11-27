from google import genai
from google.genai import types

import config

# One client for the whole app; it reuses network connections.
client = genai.Client(api_key=config.GEMINI_API_KEY)

SYSTEM_INSTRUCTION = (
    "You are a reading assistant. The user has selected a passage from a book "
    "and is asking a question about it. Base your answer on the passage. "
    "If the passage doesn't contain enough information, say so, then answer "
    "from general knowledge and make clear that you are doing that. "
    "Be clear and concise."
)


def build_prompt(selected_text: str, question: str) -> str:
    return (
        f"<passage>\n{selected_text}\n</passage>\n\n"
        f"Question: {question}"
    )


async def ask_gemini(selected_text: str, question: str) -> str:
    response = await client.aio.models.generate_content(
        model=config.GEMINI_MODEL,
        contents=build_prompt(selected_text, question),
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.3,
        ),
    )
    return response.text or ""