from google import genai
from google.genai import types
from prompts import Mode,build_prompt, SYSTEM_INSTRUCTION
import config

# One client for the whole app; it reuses network connections.
client = genai.Client(api_key=config.GEMINI_API_KEY)




async def ask_gemini(mode:Mode,selected_text: str, question: str| None = None) -> str:
    response = await client.aio.models.generate_content(
        model=config.GEMINI_MODEL,
        contents=build_prompt(mode,selected_text, question),
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            temperature=0.3,
        ),
    )
    return response.text or ""