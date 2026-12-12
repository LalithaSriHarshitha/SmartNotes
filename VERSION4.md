# Version 4: many servers, one database, and learning from users

Version 1 (the first commit, `82040db`) is the original assessment submission. Version 2 added accounts and SQLite, and Version 3 added semantic search. Version 4 was built on top of Version 3 and is the final version, on the `main` branch. It takes the app from **one machine** to **several servers sharing one database**, and closes the loop from users back to the model:

| | Version 3 | Version 4 | Why |
|---|---|---|---|
| Database | SQLite file | **PostgreSQL** (optional; SQLite stays the default) | SQLite is a file on one machine with one writer at a time; PostgreSQL is a server that many app servers can share |
| Serving | one machine, `--workers N` | **N app servers behind a load balancer** (`cluster.py`) | more capacity, and the app keeps working when a server dies |
| Login | unlimited attempts | **rate limited**, shared by all servers | stop password guessing |
| Model | trained once | **users fix wrong categories; `retrain.py` learns from them and deploys only if not worse** | the model improves from real use without silently getting worse |

The classifier, the Uncertain flag, `/classify` and semantic search are unchanged: every number in RESULTS.md, VERSION2.md and VERSION3.md still applies.

## 1. PostgreSQL

**Why.** SQLite is a file. Only programs on the same machine can open it, and only one can write at a time. To run app servers on several machines, they need one database that all of them connect to over the network: a database *server*. PostgreSQL is the usual choice.

**How it is switched on.** Set `SMART_NOTES_DATABASE_URL=postgresql://...`. Without it, the app uses SQLite exactly as before, so the one-command start in the README still works with nothing to install.

**One code path for both** (`smart_notes/db.py`). Both database classes offer the same `connect()` and `transaction()`. The SQL is written once, using only features both databases support:
- `INSERT ... ON CONFLICT DO NOTHING` (was SQLite-only `INSERT OR IGNORE`): loading the starter notes twice still adds nothing.
- `INSERT ... RETURNING id` (was SQLite-only `lastrowid`).
- A new note's ID: `UPDATE users SET next_note_id = next_note_id + 1 ... RETURNING next_note_id - 1`. One statement reads and advances the counter. It locks the user's row in PostgreSQL, or the whole database in SQLite, until commit, so two servers can never hand out the same ID.
- Case-insensitive usernames: `COLLATE NOCASE` in SQLite, and a unique index on `lower(username)` in PostgreSQL.

The PostgreSQL class translates the `?` / `:name` placeholders to psycopg's style. It uses a **connection pool** (connections are opened once and reused, instead of a new login per request). It creates the tables under an **advisory lock**, so several servers starting at the same moment do not clash.

**Running it locally** (`postgres_local.py`). This computer has PostgreSQL 18 installed as a Windows service, but its password is not known to the project, and it should not be touched. So `python postgres_local.py start` creates the project's **own** database cluster in `storage/pgdata`, on port **5433**, and starts it. It accepts connections only from this computer, without a password ("trust"). That is fine for local development; a real deployment would use passwords or certificates. The script also creates `smartnotes_test` for the tests.

**Moving existing data.** `python migrate_sqlite_to_postgres.py` copies users (same IDs), login sessions (nobody has to log in again) and notes (with embeddings and corrections) from `storage/notes.db`. It refuses to copy into a database that already has users. Before running it on your data, `storage/notes.db` was backed up to `storage/notes.backup-before-v4.db`. Result: 2 users, 2 sessions and 11 notes copied.

## 2. Several servers behind a load balancer

```
                         +--> app server 1 (port 8001) --+
browser --> balancer ----+                                +--> PostgreSQL (port 5433)
            (port 8000)  +--> app server 2 (port 8002) --+
```

`python cluster.py` starts PostgreSQL, N app servers (`--instances N`, default 2) and the load balancer.

**It works because the servers are stateless.** Notes, accounts, login sessions and failed-login counts are all in PostgreSQL. No server remembers anything the others need, so any server can answer any request. A login made through server 1 is valid on server 2.

**The load balancer** (`balancer.py`, about 100 lines) sends each request to the next healthy server in turn ("round robin"):
- Every 2 seconds it calls `/health` on each server and skips servers that do not answer.
- If a server **cannot be reached** (connection refused), the request goes to the next server. This is safe because the request never arrived.
- If a server **fails during** a request, the balancer answers 502 and does **not** resend it. The server may already have saved the note, and sending it again could save it twice. The client can retry.
- It adds `X-Forwarded-For` (the browser's address), and every app response carries `X-Served-By` (which server answered). The page shows it at the bottom: "Last answer from: server-2".
- `http://localhost:8000/balancer/status` shows each server's health and request count.

In production, nginx, HAProxy or a cloud load balancer does this job; the Python version shows the idea and runs anywhere.

### Measured: `python benchmark_v4.py`

It starts its own PostgreSQL database (`smartnotes_bench`), 2 app servers and the balancer:

| What | Result |
|---|---|
| 40 requests through the balancer | server-1: **20**, server-2: **20** |
| One login token, sent directly to each server | accepted by **both** (200, 200) |
| 100 notes from 20 parallel clients | **100 saved, 100 different IDs**, 1.5 s, 50 per server |
| 6 wrong passwords, alternating between servers | 401, 401, 401, 401, 401, then **429** (blocked), although the attempts were spread over both servers |
| server-1 killed after 20 of 60 notes | server-2 answered all the rest. Failed requests: **0 of 40** in one run, **1 of 40** (a 502) in another |
| balancer status after the kill | server-1 unhealthy, server-2 healthy |

**About the one failed request.** When server-1 died, the balancer still had an open connection to it from the previous request. The next request went into that dead connection and failed *during* sending, not *before* it. The balancer cannot tell whether the server received it, so it does not resend it (see above). Whether this happens depends on timing, hence 0 in one run and 1 in another. The fix in a real system is to let clients retry safely with an *idempotency key*: a unique ID per note, so a repeated request is recognised and not saved twice.

**A measurement mistake, corrected.** The first run said 100 parallel notes took **21 s**. Timing each step showed the servers were fast (20 ms per note direct, 28 ms through the balancer). The slow part was the *benchmark*: each pretend client created a new `httpx.Client` for every request, which costs about 0.1 s of CPU. With one shared connection pool, as a browser keeps, it is **1.5 s**.

### SQLite vs PostgreSQL with many writers

8 processes each add 50 notes at the same time (storage only, no servers; the time counts only the writing, not starting Python):

| Database | Saved | Different IDs | Time | Notes per second |
|---|---:|---:|---:|---:|
| SQLite | 400 of 400 | 400 | 2.59 s | 154 |
| PostgreSQL | 400 of 400 | 400 | 1.31 s | **305** |

Both are correct, with no notes lost and no duplicate IDs. PostgreSQL is about **2× faster** here because writers lock only the user's row, not the whole database. The bigger difference is not speed: PostgreSQL can be shared by servers on **different machines**, which SQLite cannot.

## 3. Login rate limiting

After **5 wrong passwords** for the same username from the same address within **15 minutes**, further attempts get **HTTP 429** with a `Retry-After` header, even with the right password, until the window passes. A successful login clears the count.

- **Shared by all servers.** Failed attempts are stored in the database (`login_attempts`), so an attacker cannot get 5 tries *per server* by going through the balancer. Measured above: the 6th attempt was blocked on the other server.
- **Per username *and* address.** Counting per username only would let anyone lock a real user out just by typing wrong passwords for their name. With the address included, the attacker's address is blocked and the real user can still log in from theirs (tested).
- **Which address?** Behind the balancer, every request comes from 127.0.0.1, so the real address is in `X-Forwarded-For`. A client can fake that header, so the app trusts it only when `SMART_NOTES_TRUST_PROXY=1`, which `cluster.py` sets for servers behind the balancer. A test checks that a faked header is ignored otherwise.

## 4. Users correct the model, and retraining is gated

**In the app:** each note has a **Fix category...** menu. Choosing a category calls `PATCH /api/notes/{id}`:
- The note's category changes, and so do filters and the profile counts.
- It gets a green *corrected* badge and is no longer Uncertain, because a person has decided.
- The model's original guess is kept in `predicted_category`.

**`python retrain.py`:**
1. Collects every user's corrections. If users disagree about the same text, the majority wins; ties are skipped.
2. **Drops corrections that copy, or nearly copy (same sentence template), a validation note.** Otherwise validation would be learned and stop being a fair test.
3. Trains the current model variant on `train.csv` + the corrections.
4. Compares the new model ("candidate") with the current one on validation.
5. **Replaces the model only if macro-F1 is not lower**, keeping the old one as `models/classifier.previous.joblib`. `--dry-run` only reports. Servers load the model at start, so restart them after a deployment.

### What happened with realistic corrections

To imitate real users, I wrote 28 everyday notes (7 per category) and ran the current model on them. It got **4 wrong**, and those became the corrections (`data/demo_corrections.csv`):

| Note | Model said | Correct |
|---|---|---|
| Pick up the visa from the embassy on Monday | Shopping | Travel |
| Check out of the guest house by 11 AM | Study | Travel |
| Ask for a refund of the security deposit | Study | Money |
| File income tax returns by July | Shopping | Money |

Two of them show the known weaknesses from RESULTS.md: "by 11 AM" pulled the note towards Study (times), and "tax **returns**" towards Shopping ("return" is a Shopping word in the training data).

`python retrain.py --no-database --extra data/demo_corrections.csv --dry-run`:

| | Current model | Retrained with the 4 corrections |
|---|---:|---:|
| Validation accuracy | 0.880 | 0.860 |
| Validation macro-F1 | **0.876** | 0.861 |
| Gets the 4 corrected notes right | 0 / 4 | 4 / 4 |
| Decision | | **not deployed**: worse on validation |

*Measured with the TF-IDF model, the classifier until 12 Dec 2026.* The sentence-embedding classifier that replaced it already gets all 4 notes right (2 of them flagged Uncertain), scores 1.000 on validation both before and after retraining, and so would deploy the candidate. See RESULTS.md, "Fix 2", for what that means for the gate.

Which validation notes changed:
- **Fixed (2):** "Our return journey from Jaipur is on Wednesday/Friday" went from Shopping to Travel. That is one of the three Version 1 mistakes analysed in RESULTS.md.
- **Broken (3):** "Check the credit card balance on Sunday / the 25th / Wednesday" went from Money to Travel. The correction "**Check** out of the guest house" (Travel) taught the model that "check" means Travel.

**This is exactly why the gate exists.** Each correction was right, but four examples can teach the model a wrong rule ("check" means Travel) that costs more than it fixes. Without the gate, the app would have quietly become worse. In a real system, corrections would accumulate until there are enough of them, from many different notes, to beat the current model.

**Privacy:** `retrain.py` trains one shared model on all users' corrected notes. A real product would need users' consent for that, or per-user models.

## 5. New web design

The plain HTML page was replaced by a React app with four pages:

| Address | Page |
|---|---|
| `/` | Home page: what the app does, with the real numbers (accuracy and macro-F1 of the classifier the server is running, read from `/health`; search under 50 ms for 1,000 notes) and a real search example |
| `/register` | Create account: optional name, username and password with live rule checklists, eye button, confirm password |
| `/login` | Sign in; shows the "Too many failed logins" message after 5 wrong passwords |
| `/app` | The notes app: add, filter, search by meaning (with Possibly related), Fix category, delete, example notes, profile, light/dark mode, and which server answered |

The home page and the sign-in card are based on two components the user supplied (`hero4` and `sign-in-6`), changed in these ways:
- Our name and logo, and links to our pages.
- No "Continue with Google" button and no "Forgot?" link, because the app has neither.
- Made-up figures ("+2,400 events", "Join 40,000+ teams") and stock photos were replaced with true facts and the four category colours.

**Tools:** Vite, React 19, TypeScript, Tailwind CSS 4, shadcn/ui components, motion (animations), lucide-react (icons).

`npm run build` writes the finished page into `static/`, and those files are committed, so running the app needs only Python. To change the design (needs Node.js 20+):

```bash
cd frontend
npm install
npm run dev      # http://localhost:5173, live reload; API calls go to python run.py on port 8000
npm run build    # update static/
```

`app.py` serves `static/index.html` at `/`, `/login`, `/register` and `/app`, and the scripts and styles at `/assets/...`. Other unknown addresses still return 404.

## Tests

73 tests (`pytest`), up from 52. With `SMART_NOTES_TEST_DATABASE_URL` set, every test that uses the database also runs on PostgreSQL: **135 passed**, plus 1 skipped (the check that an old SQLite file gets new columns, which is SQLite-only). The tests use the separate `smartnotes_test` database, and its tables are dropped before every test, so the app's data is never touched.

New in Version 4:
- **Corrections:** change the category, keep the original guess, filters follow the correction; invalid category 422, missing note or another user's note 404, no login 401.
- **Rate limiting:** blocked after 5 failures; a successful login resets the count; a faked `X-Forwarded-For` is ignored; behind a trusted proxy, the real user at another address can still log in.
- **Server identity:** `X-Served-By` and `/health` show the server and the database type.
- **Retraining gate:** harmful corrections (40 deliberately wrong labels) are not deployed and the model file is untouched; validation copies are dropped; a candidate that is not worse is deployed, with a backup.
- **Load balancer** (with pretend servers): takes turns; forwards the request unchanged plus the client address; skips a server that is down; 503 when none is up; a request that fails midway is not sent twice.
- **Web pages:** `/`, `/login`, `/register` and `/app` serve the app; unknown addresses are 404.
- **SQLite to PostgreSQL copy:** accounts, the login token, notes, corrections and search all work after copying; new IDs continue after the copied ones; it refuses to copy twice.

## Limitations

- **Everything runs on one computer.** "Many machines" is shown with several processes and a Python load balancer. On real machines the code is the same, but the database address changes, the balancer would be nginx or a cloud service, and the connections would need passwords and HTTPS.
- **No vector index.** pgvector is not installed here, so search still compares the query with every note of the user, in Python. That is fine for thousands of notes per user; millions would need pgvector.
- **The model is in each server's memory.** After `retrain.py` deploys a model, the servers must be restarted to use it. One at a time keeps the app up behind the balancer.
- **Retraining needs more data than this.** With 4 corrections the gate (rightly) refused. The gate uses the same 50 validation notes every time, so after many rounds of retraining, a fresh validation set would be needed.
- **Not built:** password reset, HTTPS, idempotency keys for safe retries.

## Files

| File | What it does |
|---|---|
| `smart_notes/db.py` | SQLite and PostgreSQL classes with the same methods; `open_database()` chooses one |
| `smart_notes/auth.py` | rate limiting (`MAX_FAILED_LOGINS = 5`, `LOGIN_WINDOW_MINUTES = 15`); SQL that works on both databases |
| `smart_notes/store.py` | `correct()`, `corrections()`; IDs from one `UPDATE ... RETURNING` |
| `app.py` | `PATCH /api/notes/{id}`, 429 replies, `X-Served-By`, database type in `/health`, the web page addresses |
| `frontend/` | source of the web page (React); `npm run build` writes `static/` |
| `static/index.html` | the **Fix category...** menu, the *corrected* badge, "Last answer from: ..." |
| `postgres_local.py` | the project's own PostgreSQL: `start`, `stop`, `status`, `url` |
| `cluster.py` | PostgreSQL + N app servers + balancer, one command |
| `balancer.py` | round-robin load balancer with health checks |
| `retrain.py` | retrain with corrections, deploy only if not worse |
| `migrate_sqlite_to_postgres.py` | copy SQLite data to PostgreSQL |
| `benchmark_v4.py` | the measurements above |
| `data/demo_corrections.csv` | the 4 realistic corrections |
| `tests/test_version4.py`, `tests/test_balancer.py` | the new tests |
