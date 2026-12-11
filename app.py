"""Smart Notes Assistant: one FastAPI server for both the web UI and the API.

    uvicorn app:app --port 8000          then open http://localhost:8000

Routes
  GET  /                         web page (static/index.html)
  POST /classify                 required API: {"text": ...} -> {"category", "uncertain", ...}
  GET  /api/notes?category=X     list notes; X = Study|Money|Travel|Shopping|Uncertain
  POST /api/notes                add a note {"text": ...}
  DELETE /api/notes/{id}         delete a note
  POST /api/notes/load-starter   add data/starter_notes.json (N001-N012), no duplicates
  GET  /api/search?q=...         ranked search results

The model is loaded once at startup. Set SMART_NOTES_STORE to use another
notes file (the tests do this).
"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, StrictStr, field_validator

from smart_notes.classifier import LABELS, ROOT, NoteClassifier
from smart_notes.search import search
from smart_notes.store import DEFAULT_STORE, NoteStore

MAX_LEN = 5000  # the contract requires accepting up to 1,000 characters


class NoteIn(BaseModel):
    # StrictStr: numbers, null, lists... are rejected instead of converted to text
    text: StrictStr = Field(max_length=MAX_LEN)

    @field_validator("text")
    @classmethod
    def not_blank(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("text must contain at least one non-whitespace character")
        return v


state: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    state["model"] = NoteClassifier.load()
    state["store"] = NoteStore(Path(os.environ.get("SMART_NOTES_STORE", DEFAULT_STORE)))
    yield
    state.clear()


app = FastAPI(title="Smart Notes Assistant", lifespan=lifespan)


@app.get("/", include_in_schema=False)
def index():
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/health")
def health():
    m = state["model"]
    return {"status": "ok", "model_variant": m.variant, "uncertainty_threshold": m.threshold}


@app.post("/classify")
def classify(note: NoteIn):
    p = state["model"].predict(note.text)
    return {"category": p.category, "uncertain": p.uncertain,
            "confidence": p.confidence, "probabilities": p.probabilities}


@app.get("/api/notes")
def list_notes(category: str | None = Query(None)):
    if category and category not in LABELS + ["Uncertain"]:
        raise HTTPException(400, f"category must be one of {LABELS + ['Uncertain']}")
    return state["store"].list(category)


@app.post("/api/notes", status_code=201)
def add_note(note: NoteIn):
    return state["store"].add(note.text, state["model"])


@app.delete("/api/notes/{note_id}")
def delete_note(note_id: str):
    if not state["store"].delete(note_id):
        raise HTTPException(404, f"note {note_id} not found")
    return {"deleted": note_id}


@app.post("/api/notes/load-starter")
def load_starter():
    added = state["store"].load_starter(state["model"])
    return {"added": added, "total": len(state["store"].list())}


@app.get("/api/search")
def search_notes(q: str = Query(..., max_length=MAX_LEN)):
    if not q.strip():
        raise HTTPException(400, "Search query is empty.")
    results = search(q, state["store"].list(), state["model"], approach="hybrid", top_k=5)
    return {"query": q, "results": results,
            "message": None if results else "No notes match this search well."}
