"""Smart Notes Assistant, Version 3: one FastAPI server for the web UI and the API.

    python run.py                      then open http://localhost:8000

Version 2: notes are stored in SQLite and belong to a user. Every /api/notes
and /api/search request needs `Authorization: Bearer <token>` (get a token from
/api/login). POST /classify stays open with no login, as the API contract requires.
Version 3: search matches by meaning (sentence embeddings, smart_notes/embeddings.py).
If the embedding model cannot be loaded, search falls back to Version 2's hybrid search.

Routes
  GET  /                         web page (static/index.html)
  POST /classify                 {"text": ...} -> {"category", "uncertain", ...}   (no login)
  POST /api/register             {"username", "password", "display_name"?} -> 201
  POST /api/login                {"username", "password"} -> {"token", "username"}
  POST /api/logout
  GET  /api/me                   profile: username, name, joined, note counts
  GET  /api/notes?category=X     the logged-in user's notes; X = Study|Money|Travel|Shopping|Uncertain
  POST /api/notes                add a note {"text": ...}
  DELETE /api/notes/{id}
  POST /api/notes/load-starter   add N001-N012 to this user's notes, no duplicates
  GET  /api/search?q=...         search this user's notes -> {"results", "related", "approach", ...}

Set SMART_NOTES_DB to use another database file (the tests do this), and
SMART_NOTES_SEARCH=hybrid to switch semantic search off.
"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, StrictStr, field_validator

from smart_notes.auth import AuthError, UsernameTaken, UserStore
from smart_notes.classifier import LABELS, ROOT, NoteClassifier
from smart_notes.db import DEFAULT_DB, Database
from smart_notes.embeddings import try_load
from smart_notes.search import search
from smart_notes.store import NoteStore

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


class Credentials(BaseModel):
    username: StrictStr = Field(max_length=30)
    password: StrictStr = Field(max_length=200)


class Registration(Credentials):
    display_name: StrictStr = Field("", max_length=50)


state: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    db = Database(Path(os.environ.get("SMART_NOTES_DB", DEFAULT_DB)))
    state["model"] = NoteClassifier.load()          # loaded once, not per request
    state["embedder"] = try_load()                  # None -> hybrid search
    state["notes"] = NoteStore(db, state["embedder"])
    state["users"] = UserStore(db)
    yield
    state.clear()


app = FastAPI(title="Smart Notes Assistant v2", lifespan=lifespan)


def _token(authorization: str | None) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "Please log in.", headers={"WWW-Authenticate": "Bearer"})
    return authorization.removeprefix("Bearer ").strip()


def current_user(authorization: str | None = Header(None)) -> dict:
    """Dependency: the logged-in user, or HTTP 401."""
    try:
        return state["users"].user_for_token(_token(authorization))
    except AuthError as e:
        raise HTTPException(401, str(e), headers={"WWW-Authenticate": "Bearer"})


# ---------------------------------------------------------------- pages & health
@app.get("/", include_in_schema=False)
def index():
    return FileResponse(ROOT / "static" / "index.html")


@app.get("/health")
def health():
    m = state["model"]
    return {"status": "ok", "version": 3, "model_variant": m.variant, "uncertainty_threshold": m.threshold,
            "search": "semantic" if state["embedder"] else "hybrid"}


# ---------------------------------------------------------------- required API (no login)
@app.post("/classify")
def classify(note: NoteIn):
    p = state["model"].predict(note.text)
    return {"category": p.category, "uncertain": p.uncertain,
            "confidence": p.confidence, "probabilities": p.probabilities}


# ---------------------------------------------------------------- accounts
@app.post("/api/register", status_code=201)
def register(c: Registration):
    try:
        user = state["users"].register(c.username, c.password, c.display_name)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except UsernameTaken:
        raise HTTPException(409, "That username is already taken.")
    return {"username": user["username"], "display_name": user["display_name"]}


@app.post("/api/login")
def login(c: Credentials):
    try:
        token = state["users"].login(c.username, c.password)
    except AuthError as e:
        raise HTTPException(401, str(e))
    return {"token": token, "username": state["users"].get_by_username(c.username)["username"]}


@app.post("/api/logout")
def logout(authorization: str | None = Header(None), user: dict = Depends(current_user)):
    state["users"].logout(_token(authorization))
    return {"logged_out": user["username"]}


@app.get("/api/me")
def me(user: dict = Depends(current_user)):
    """Profile: account details plus a summary of the user's notes."""
    notes = state["notes"].list(user["id"])
    by_category = {label: sum(n["category"] == label for n in notes) for label in LABELS}
    return {**state["users"].profile(user["id"]),
            "notes": len(notes), "by_category": by_category,
            "uncertain": sum(n["uncertain"] for n in notes)}


# ---------------------------------------------------------------- notes (login required)
@app.get("/api/notes")
def list_notes(category: str | None = Query(None), user: dict = Depends(current_user)):
    if category and category not in LABELS + ["Uncertain"]:
        raise HTTPException(400, f"category must be one of {LABELS + ['Uncertain']}")
    return state["notes"].list(user["id"], category)


@app.post("/api/notes", status_code=201)
def add_note(note: NoteIn, user: dict = Depends(current_user)):
    return state["notes"].add(user["id"], note.text, state["model"])


@app.delete("/api/notes/{note_id}")
def delete_note(note_id: str, user: dict = Depends(current_user)):
    if not state["notes"].delete(user["id"], note_id):
        raise HTTPException(404, f"note {note_id} not found")
    return {"deleted": note_id}


@app.post("/api/notes/load-starter")
def load_starter(user: dict = Depends(current_user)):
    added = state["notes"].load_starter(user["id"], state["model"])
    return {"added": added, "total": state["notes"].count(user["id"])}


@app.get("/api/search")
def search_notes(q: str = Query(..., max_length=MAX_LEN), user: dict = Depends(current_user)):
    if not q.strip():
        raise HTTPException(400, "Search query is empty.")
    embedder = state["embedder"]
    if embedder:
        notes, vectors = state["notes"].search_data(user["id"])
        found = search(q, notes, state["model"], "semantic", top_k=5, embedder=embedder,
                       vectors=vectors, include_related=True)
    else:
        found = search(q, state["notes"].list(user["id"]), state["model"], "hybrid", top_k=5)
    results = [r for r in found if not r.get("related")]
    related = [{k: v for k, v in r.items() if k != "related"} for r in found if r.get("related")]
    if results:
        message = None
    elif related:
        message = "No strong matches. These notes might be related."
    else:
        message = "No notes match this search well."
    return {"query": q, "approach": "semantic" if embedder else "hybrid",
            "results": results, "related": related, "message": message}
