from voice_assistant.src.quick_replies import clean_answer
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel

from chat import generate_answer

app = FastAPI(
    title="CampusMind AI Assistant",
    description="AITAM College Information Chatbot",
    version="1.0"
)

FRONTEND_FILE = (
    Path(__file__).parent.parent
    / "frontend"
    / "index.html"
)


class ChatRequest(BaseModel):
    question: str


class ChatResponse(BaseModel):
    answer: str


@app.get("/")
def home():
    return FileResponse(FRONTEND_FILE)


@app.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest):

    answer = generate_answer(request.question)

    return {"answer": clean_answer(answer)}