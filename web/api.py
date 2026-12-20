# Serving: FastAPI. POST /api/ask takes a PatientInput and returns a BoardResult (both are Pydantic, so FastAPI
# checks the input and writes the API docs at /docs by itself). GET / serves the page.
# Run:  .venv\Scripts\python -m uvicorn web.api:app --port 7860
#
# Keys: a visitor may send their own Gemini key in the "X-Gemini-Key" header (the page keeps it in their browser).
# It is used for that one question and never saved or logged. Without it the owner's key is used, if the owner set
# one, under the question limits of web/limits.py.

import os

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse

from agents import board
from core.models import BoardResult, PatientInput
from infra import config, llm
from web import limits

PAGE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "index.html")

app = FastAPI(title="Sehaty", description="A multi-agent medical assistant for Egypt", version="2.0")


@app.get("/")
def page():
    return FileResponse(PAGE)


@app.get("/api/health")
def health():
    has_server_key = len(llm.gemini_keys()) > 0
    return {"status": "ok", "provider": config.LLM_PROVIDER, "search": config.SEARCH_MODE, "server_key": has_server_key}


# the visitor's address: behind a host's proxy (Render) the real one is the first in X-Forwarded-For
def visitor_ip(request):
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded != "":
        return forwarded.split(",")[0].strip()
    if request.client is None:
        return "unknown"
    return request.client.host


@app.post("/api/ask", response_model=BoardResult)
def ask(patient_input: PatientInput, request: Request):
    own_key = request.headers.get("x-gemini-key", "").strip()
    if own_key == "":
        if config.LLM_PROVIDER == "gemini" and len(llm.gemini_keys()) == 0:
            raise HTTPException(status_code=401, detail="Please add your free Gemini API key first.")
        reason = limits.check(visitor_ip(request))       # the owner's quota is shared, so it is limited
        if reason != "":
            raise HTTPException(status_code=429, detail=reason)
    token = llm.visitor_key.set(own_key)
    try:
        return board.run_board(patient_input)
    finally:
        llm.visitor_key.reset(token)
