from fastapi import FastAPI
import config

app = FastAPI(title="AI book reader API")

@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}

@app.get("/message")
async def get_message() -> dict[str, str]:
    return {"message": "AI book reader API is running successfully!"}


