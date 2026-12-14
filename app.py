"""Smart Notes Assistant, Version 4: one FastAPI server for the web UI and the API.

    python run.py                      then open http://localhost:8000

Version 2: notes are stored in SQLite and belong to a user. Every /api/notes
and /api/search request needs `Authorization: Bearer <token>` (get a token from
/api/login). POST /classify stays open with no login, as the API contract requires.
Version 3: search matches by meaning (sentence embeddings, smart_notes/embeddings.py).
If the embedding model cannot be loaded, search falls back to Version 2's hybrid search.
Version 4: PostgreSQL (SMART_NOTES_DATABASE_URL) so several servers can share the
data (cluster.py runs them behind a load balancer); login rate limiting; users can
correct a note's category, and retrain.py learns from the corrections.

Routes
  GET  /, /login, /register, /app   web pages: one React app (static/index.html,
                                 built from frontend/ with `npm run build`)
  GET  /assets/...               the app's JavaScript and CSS
  POST /classify                 {"text": ...} -> {"category", "uncertain", ...}   (no login)
  POST /api/register             {"username", "password", "display_name"?} -> 201
  POST /api/login                {"username", "password"} -> {"token", "username"}
  POST /api/logout
  GET  /api/me                   profile: username, name, joined, note counts
  GET  /api/notes?category=X     the logged-in user's notes; X = Study|Money|Travel|Shopping|Uncertain
  POST /api/notes                add a note {"text": ...}
  PATCH /api/notes/{id}          correct the category {"category": "Travel"}
  DELETE /api/notes/{id}
  POST /api/notes/load-starter   add N001-N012 to this user's notes, no duplicates
  GET  /api/search?q=...         search this user's notes -> {"results", "related", "approach", ...}

Settings (environment variables)
  SMART_NOTES_DATABASE_URL  postgresql://... to use PostgreSQL instead of SQLite
  SMART_NOTES_DB            another SQLite file (the tests do this)
  SMART_NOTES_SEARCH=hybrid switch semantic search off
  SMART_NOTES_TRUST_PROXY=1 behind the load balancer: take the client address from
                            X-Forwarded-For (for login rate limiting)
  SMART_NOTES_INSTANCE      a name for this server, sent back in the X-Served-By header
"""
from __future__ import annotations

import os
import socket
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, StrictStr, field_validator

from smart_notes.auth import AuthError, TooManyAttempts, UsernameTaken, UserStore
from smart_notes.classifier import LABELS, ROOT, NoteClassifier
from smart_notes.db import open_database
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


class Correction(BaseModel):
    category: Literal["Study", "Money", "Travel", "Shopping"]


state: dict = {}


@asynccontextmanager
async def lifespan(app: FastAPI):
    db = open_database()                            # PostgreSQL or SQLite
    state["db"] = db
    state["model"] = NoteClassifier.load()          # loaded once, not per request
    state["embedder"] = try_load()                  # None -> hybrid search
    state["notes"] = NoteStore(db, state["embedder"])
    state["users"] = UserStore(db)
    yield
    if hasattr(db, "close"):
        db.close()
    state.clear()


app = FastAPI(title="Smart Notes Assistant v4", lifespan=lifespan)
INSTANCE = os.environ.get("SMART_NOTES_INSTANCE") or f"{socket.gethostname()}-{os.getpid()}"


@app.middleware("http")
async def served_by(request: Request, call_next):
    """Say which server answered, so load balancing can be seen and tested."""
    response = await call_next(request)
    response.headers["X-Served-By"] = INSTANCE
    return response


def client_address(request: Request) -> str:
    """The caller's address. Behind our load balancer every request comes from
    127.0.0.1, so the real address is in X-Forwarded-For; that header is only
    trusted when SMART_NOTES_TRUST_PROXY=1, because a client could fake it."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded and os.environ.get("SMART_NOTES_TRUST_PROXY") == "1":
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else ""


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
STATIC = ROOT / "static"
# check_dir=False: the API (and the tests) still work before the page is built.
app.mount("/assets", StaticFiles(directory=STATIC / "assets", check_dir=False), name="assets")


@app.get("/", include_in_schema=False)
@app.get("/login", include_in_schema=False)
@app.get("/register", include_in_schema=False)
@app.get("/app", include_in_schema=False)
def index():
    """The React app decides which page to show from the address."""
    return FileResponse(STATIC / "index.html")


@app.get("/health")
def health():
    m = state["model"]
    return {"status": "ok", "version": 4, "model_variant": m.variant, "uncertainty_threshold": m.threshold,
            "search": "semantic" if state["embedder"] else "hybrid", "database": state["db"].dialect,
            "embedder": getattr(state["embedder"], "backend", None), "instance": INSTANCE}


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
def login(c: Credentials, request: Request):
    try:
        token = state["users"].login(c.username, c.password, client_address(request))
    except TooManyAttempts as e:
        raise HTTPException(429, str(e), headers={"Retry-After": str(e.retry_after)})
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


@app.patch("/api/notes/{note_id}")
def correct_note(note_id: str, c: Correction, user: dict = Depends(current_user)):
    """The user says the model got the category wrong (Version 4)."""
    note = state["notes"].correct(user["id"], note_id, c.category)
    if note is None:
        raise HTTPException(404, f"note {note_id} not found")
    return note


@app.put("/api/notes/{note_id}")
def edit_note(note_id: str, note: NoteIn, user: dict = Depends(current_user)):
    """Replace a note's text; the note keeps its ID and is classified again."""
    edited = state["notes"].edit(user["id"], note_id, note.text, state["model"])
    if edited is None:
        raise HTTPException(404, f"note {note_id} not found")
    return edited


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
