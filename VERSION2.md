# Version 2: what changed and why

Version 1 (the first commit, `82040db`) is the original assessment submission: one user, one process, notes in a JSON file. Version 2 (branch `version2`) is the next step of the scaling plan in the README: **10–100 users on one machine**. **The model, the uncertain flag and the search method are unchanged**, so every number in RESULTS.md still applies. The validation run through the Version 2 API gives the same 0.880 accuracy / 0.876 macro-F1 and the same 9/12 and 10/50 flag counts.

## Summary

| | Version 1 | Version 2 | Why |
|---|---|---|---|
| Storage | `storage/notes.json` | SQLite `storage/notes.db` | JSON loses notes when two processes write at once (measured below) |
| Users | none, everyone shares the notes | accounts; each user sees only their own notes | needed as soon as more than one person uses it |
| Serving | 1 process | `python run.py --workers N` | handle several requests at the same time; safe only because of SQLite |
| Search | TF-IDF index rebuilt on every search | index cached per user, rebuilt only when notes change | search time grew with the number of notes |
| `/classify` | open | **still open** | the API contract requires no authentication |

## 1. SQLite instead of the JSON file

**Problem.** The JSON store reads the whole file, adds a note and writes the whole file back. A lock inside one process prevents clashes between threads, but not between processes: the server and `load_starter.py`, or two server workers. Two processes can both read the file, each add a note, and the second write erases the first.

**Measured** (`python benchmark_v2.py`: two processes each add 100 notes at the same time):

| Storage | Notes saved (expected 200) | What happened |
|---|---:|---|
| Version 1 JSON | **100** | one writer crashed with `PermissionError`: Windows refused to replace the file while the other process had it open; its notes were lost |
| Version 2 SQLite | **200** (200 unique IDs) | both writers finished |

The JSON result can differ between runs: notes can be silently overwritten instead of crashing, since it is a race. Whatever happens, notes are lost.

**How SQLite avoids it**
- Each change is a transaction: it fully happens or not at all.
- A new note's ID is handed out inside `BEGIN IMMEDIATE`, which takes the write lock *before* reading the counter. Two processes therefore cannot both read "next ID = 5".
- `timeout=10`: a writer waits for the lock instead of failing.
- WAL mode lets reads continue while someone writes.

**Schema** (`smart_notes/db.py`)
```
users    (id, username UNIQUE case-insensitive, password_hash, display_name, next_note_id, created_at)
sessions (token_hash PRIMARY KEY, user_id, expires_at)
notes    (user_id, id, text, category, uncertain, confidence, source, created_at,
          PRIMARY KEY (user_id, id))
```
The primary key `(user_id, id)` means each user has their own N001–N012 and their own U0001, U0002, …. `INSERT OR IGNORE` on that key is what makes loading the starter notes twice add nothing.

**Moving Version 1 notes over:** `python migrate_json.py --user <name>` imports `storage/notes.json`. It keeps IDs, categories, uncertain flags and dates, skips notes already imported, and moves the user's ID counter past the highest imported U-ID. It only reads the JSON file and never changes it.

## 2. User accounts

- **Register / log in** in the web page, or with `POST /api/register` and `POST /api/login`.
- **Passwords:** stored only as `pbkdf2_sha256$200000$<salt>$<hash>`, from the standard library's `hashlib.pbkdf2_hmac` with a random 16-byte salt per user. They are checked with `hmac.compare_digest`, a constant-time comparison.
- **Sessions:** login returns a random 32-byte token (`secrets.token_urlsafe`). The browser sends it as `Authorization: Bearer <token>`. The database stores only its SHA-256 hash, so a copied database file cannot be used to log in. Sessions expire after 7 days; logout deletes the session.
- **Isolation:** every note query in `smart_notes/store.py` has `WHERE user_id = ?`. Another user's note looks exactly like a missing one (404), so you cannot even tell that it exists.
- **Password rules:** at least 8 characters, with a capital letter, a small letter, a number and a special character. The page checks them as you type, and the server checks them again (`password_problems` in `smart_notes/auth.py`), so they cannot be bypassed. The error names the missing rules. Accounts made before the rules existed can still log in.
- **The same error for an unknown user and a wrong password**, so the login form does not reveal which usernames exist.
- **The web page** still inserts note text with `textContent`, never as HTML, which matters more now that the token is kept in `localStorage`.

## 3. Several server processes

`python run.py --workers 4` starts 4 uvicorn processes sharing one port. Each loads its own copy of the model (169 KB) at startup. Nothing is shared in memory, because all state is in SQLite, so any process can answer any request.

**Measured** on the live server with `--workers 2`: 60 notes added by 16 parallel clients → **60 notes, 60 unique IDs, 0.97 s**. `examples/test_api.py` passes against it.

Note: in this mode use `http://127.0.0.1:PORT`. uvicorn's multi-process mode binds IPv4 only, so on Windows `localhost` would get the ~2 s IPv6 delay described in AI_WORKFLOW.md.

## 4. Search index cache

Version 1 rebuilt the TF-IDF search index for every search, so search time grew with the number of notes. Version 2 caches the fitted index per set of notes (`functools.lru_cache`, keyed by the exact tuple of note texts, up to 256 per process). The key changes whenever a note is added, edited or deleted, so a stale index can never be served. A test checks this: `test_search_cache_never_returns_stale_results`.

**Measured** (`python benchmark_v2.py`, median of 5 queries):

| Notes for the user | First search after a change | Repeat search (cached) |
|---:|---:|---:|
| 12 | 28.7 ms | 16.4 ms |
| 100 | 50.4 ms | 20.7 ms |
| 500 | 100.0 ms | 13.5 ms |
| 1000 | 174.7 ms | 17.6 ms |

Search results are identical: `python evaluate_search.py` gives the same hit rates as in RESULTS.md.

## 5. Tests

35 tests (`pytest`), up from 21; 43 after the sign-up and profile improvements. New ones cover:
- passwords stored only as hashes; registration rules (duplicate names, case-insensitive, length, each password rule); profile contents; adding the display_name column to an older database; identical errors for wrong password and unknown user
- notes and search require login (no token, a fake token, the wrong scheme → 401); `/classify` does not
- logout ends the session
- **one user cannot list, search or delete another user's notes**; each user has their own ID sequence and starter notes
- **80 parallel threads** and **2 parallel processes** adding notes: nothing lost, all IDs unique
- migration from Version 1 JSON: keeps IDs and flags, safe to repeat, never reuses an imported ID
- the search cache never returns stale results

## Limitations of Version 2

- **SQLite allows one writer at a time.** That is fine for tens to about a hundred users: one note write takes milliseconds. A larger service would move to PostgreSQL. The SQL is standard, so mostly the connection code would change.
- **Single machine.** Several machines would need a shared database (PostgreSQL) and a load balancer. The servers are already stateless, so that step is small.
- **Not built:** password reset, email verification, rate limiting on login attempts, HTTPS (needed as soon as it is not on localhost), and an admin role.
- The search cache lives in each process's memory; with N workers each builds its own. A shared cache (e.g. Redis) or stored vectors would fix this; Version 3 stores each note's vector in the database (see VERSION3.md).
