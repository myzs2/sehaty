# Serving: FastAPI. POST /api/ask takes a PatientInput and returns a BoardResult (both are Pydantic, so FastAPI
# checks the input and writes the API docs at /docs by itself). GET / serves the page.
# Run:  .venv\Scripts\python -m uvicorn web.api:app --port 7860

import os

from fastapi import FastAPI
from fastapi.responses import FileResponse

from agents import board
from core.models import BoardResult, PatientInput
from infra import config

PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "index.html")

app = FastAPI(title="Sehaty", description="A multi-agent medical assistant for Egypt", version="2.0")


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/api/health")
def health():
    return {"status": "ok", "provider": config.LLM_PROVIDER}


@app.post("/api/ask", response_model=BoardResult)
def ask(patient_input: PatientInput):
    return board.run_board(patient_input)
