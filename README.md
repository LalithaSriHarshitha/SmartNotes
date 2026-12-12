# Smart Notes Assistant (Version 4)

> **This is the final version (Version 4)**: PostgreSQL, several servers behind a load balancer, login rate limiting, retraining from users' corrections, and a new React web design. It builds on Version 3 (semantic search), Version 2 (user accounts and SQLite) and Version 1, the original assessment submission (the first commit, `82040db`; Version 2 alone is on the `version2` branch). What changed and why, with measurements: [VERSION2.md](VERSION2.md), [VERSION3.md](VERSION3.md), [VERSION4.md](VERSION4.md).

Save short notes, have them **classified into Study / Money / Travel / Shopping by a model trained here**, flag notes the model is unsure about (e.g. "Call grandma this weekend"), and **search** them by keyword or meaning.

- Model: logistic regression (scikit-learn) trained on sentence-embedding vectors (`all-MiniLM-L6-v2`). **Validation: 1.00 accuracy (50/50), 1.000 macro-F1**; 23 of 24 deliberately tricky extra notes. A TF-IDF + logistic regression model (0.88 accuracy, 0.876 macro-F1), trained by the same command, is used automatically where PyTorch is not installed.
- One FastAPI server provides the web page **and** the `POST /classify` API, both using the same saved model file.
- **Version 2:** each user logs in and sees only their own notes; notes are stored in SQLite (`storage/notes.db`) and survive restarts; the server can run several processes.
- **Version 3:** search matches by meaning: "travelling" finds "next week trip to goa". Weaker matches are shown separately as *Possibly related*.
- **Version 4:** optional PostgreSQL, so several app servers (on one or many machines) share the data behind a load balancer (`python cluster.py`); login rate limiting; users can fix a wrong category, and `retrain.py` learns from the fixes but deploys the new model only if it is not worse on validation.
- Runs locally on CPU. No paid service or API key. Version 3 downloads a 90 MB embedding model from Hugging Face on first start; after that no internet connection is needed.

Results and error analysis: [RESULTS.md](RESULTS.md) · How I used AI tools: [AI_WORKFLOW.md](AI_WORKFLOW.md)

## 1. Install

Requires Python 3.10+ (developed on 3.11.9).

```bash
git clone <this repo>
cd smart-notes-assistant
python -m venv .venv
# Windows:  .venv\Scripts\activate      macOS/Linux:  source .venv/bin/activate
pip install -r requirements.txt
```

## 2. Train the model (optional: a trained model is included)

```bash
python train.py
```

Reads `data/train.csv`, compares the baselines and model variants (five TF-IDF variants and the sentence-embedding variant), prints validation accuracy / macro-F1 and the analysis of each mistake, and saves `models/classifier.joblib` (the file the app loads), `models/classifier_tfidf.joblib` (the fallback for machines without PyTorch) plus `reports/metrics.json`. It takes under a minute and gives the same result every run. It needs the embedding model, which is downloaded on first use (see Version 3).

## 3. Start the app and the API

```bash
python run.py
```

- Web app: **http://localhost:8000**
- API: **POST http://localhost:8000/classify**
- Other port: `python run.py --port 8080`
- Several processes (Version 2): `python run.py --workers 4`, then use **http://127.0.0.1:8000**
- Several servers + load balancer + PostgreSQL (Version 4): `python cluster.py` (needs PostgreSQL installed; see VERSION4.md), then **http://localhost:8000**. Server status: http://localhost:8000/balancer/status
- One server on PostgreSQL: `python postgres_local.py start`, then set `SMART_NOTES_DATABASE_URL=postgresql://smartnotes@127.0.0.1:5433/smartnotes` and `python run.py`

The home page (`/`) describes the app. Click **Sign up** (or go to `/register`) and choose a username (3–30 letters, numbers or _) and a password with at least 8 characters, one capital letter, one small letter, one number and one special character. The checklist under the field turns green as each rule is met, the eye button shows or hides what you typed, and **Create account** stays disabled until every rule is met and both passwords match. You are then logged in and taken to your notes (`/app`). Next time, use **Sign in** (`/login`). In the app, your name at the top opens your **profile** (name, join date, note counts) and **Log out** ends the session; `/register` always works, so you can create another account at any time.

The web page is built with React from `frontend/` (see [Version 4 web design](VERSION4.md#5-new-web-design)). The built files are committed in `static/`, so **Node.js is not needed to run the app**, only to change the design.

`run.py` starts uvicorn on a socket that accepts both IPv4 and IPv6. With plain `uvicorn app:app` on Windows, every request to `localhost` was delayed about 2 seconds (see AI_WORKFLOW.md). `uvicorn app:app --port 8000` still works if you use `http://127.0.0.1:8000`.

### Deploy on Render

`render.yaml` sets up a free Render web service and a free Render PostgreSQL database for accounts and notes. In the Render dashboard choose **New > Blueprint**, connect this GitHub repository and click **Apply**. Render installs `requirements-render.txt`, downloads the embedding model in its build step (`python -m smart_notes.embeddings --download`) and starts `uvicorn app:app` on its port. Each push to `main` redeploys.

**The same model as locally, without PyTorch.** PyTorch does not fit in the free plan's 512 MB of memory, so Render runs the embedding model's official ONNX version with `onnxruntime` instead (`SMART_NOTES_EMBEDDER=onnx`). It gives the same vectors (cosine 0.9999999 on all 250 data notes; `tests/test_semantic_search.py` checks this), so the classifier (1.000 validation accuracy through the API) and semantic search (hit@3 0.87) give the same results as locally. Measured without PyTorch installed: about 290 MB after start, 305 MB at most while classifying and searching (165 MB with only the TF-IDF model). `/health` shows `"model_variant": "embeddings", "embedder": "onnx"`.

Differences from running it locally:
- **The free service sleeps after 15 minutes without visits**, so the first visit after that takes about a minute.
- **Render's free databases expire 30 days after they are created** unless upgraded to a paid plan.

## 4. Load the 12 sample notes (N001–N012)

Either click **"Add 12 example notes"** (or "Add the example notes" under the list) in the web app (while logged in), or run (with or without the server running):

```bash
python load_starter.py --user <your username>
```

Each user gets their own copy. Loading twice adds nothing the second time. Notes you add get IDs `U0001`, `U0002`, … so they can never collide with `N001`–`N012`, and IDs are never reused after a delete.

## 5. Using the app

| Feature | How |
| --- | --- |
| Add a note | Type it and press **Save note** (or Enter). The predicted category is shown; low-confidence notes get a yellow **Uncertain** badge. Empty notes show an error message. |
| View notes | "Your notes": text, category, Uncertain badge, model confidence, date. "Notes per category" shows the counts as bars. |
| Filter | Buttons **All / Study / Money / Travel / Shopping / Uncertain**. Uncertain notes also appear under their best-guess category, still badged. |
| Search | **Search by meaning**: keywords (`hotel`) or a phrase (`what do I need to buy?`). Results show text, category and similarity, best first; weaker matches are listed under **Possibly related**. If nothing is close, it says "No notes match this search well." |
| Restart | Stop the server (Ctrl+C) and run `python run.py` again. Notes are in `storage/notes.db`; you stay logged in for 7 days. |
| Log out | **Log out** button (ends the session on the server too). |
| Fix a category (Version 4) | **Fix category...** next to a note. The note gets a *Corrected* badge, and `python retrain.py` can learn from it. |

## 6. The `/classify` API

```bash
curl -X POST http://localhost:8000/classify -H "Content-Type: application/json" -d "{\"text\":\"Pay my electricity bill tomorrow.\"}"
```

```json
{"category": "Money", "uncertain": false, "confidence": 0.9194,
 "probabilities": {"Study": 0.0281, "Money": 0.9194, "Travel": 0.0261, "Shopping": 0.0264}}
```

- `uncertain` is `true` when the model's top probability is below **0.50** (chosen in RESULTS.md).
- Empty or whitespace-only text, a missing `text` field, non-string `text` and invalid JSON all return **HTTP 422**. Text up to 5,000 characters is accepted.
- The model is loaded once at startup; a response takes about 20–50 ms.

`/classify` needs **no login** (the API contract requires that).

Other routes (used by the web page): `POST /api/register`, `POST /api/login`, `POST /api/logout`, `GET /api/me`, and, with the header `Authorization: Bearer <token>` from login, `GET /api/notes?category=…`, `POST /api/notes`, `DELETE /api/notes/{id}`, `POST /api/notes/load-starter`, `GET /api/search?q=…`. Also `GET /health`. Interactive docs: http://localhost:8000/docs

## 7. Tests and evaluations

With the model trained (step 2):

```bash
pytest                                   # 73 tests: /classify, invalid input, save/reload, starter IDs, filter, search,
                                         #   accounts, user isolation, parallel writers, migration, search cache,
                                         #   semantic search, corrections, rate limiting, load balancer, retraining, web pages
# Version 4: also run every database test on PostgreSQL (python postgres_local.py start first):
#   PowerShell: $env:SMART_NOTES_TEST_DATABASE_URL="postgresql://smartnotes@127.0.0.1:5433/smartnotes_test"; pytest
python evaluate_uncertainty.py           # out-of-scope vs validation flag rates at several thresholds
python evaluate_search.py                # hit rate @3 (and hit@1, MRR) for keyword / TF-IDF / hybrid / semantic search
python evaluate_search.py --set dev      # Version 3: the development queries used to choose the model and cut-offs
python benchmark_v2.py                   # Version 2: JSON vs SQLite with parallel writers; search speed
python benchmark_v4.py                   # Version 4: load sharing, shared logins, failover, SQLite vs PostgreSQL
python retrain.py --dry-run              # Version 4: would retraining with users' corrections help?
```

With the server running (step 3):

```bash
python examples/test_api.py --url http://localhost:8000/classify   # the provided format self-test
python evaluate_api.py --url http://localhost:8000/classify        # validation metrics recomputed through the API
```

The tests use a temporary database, never your real `storage/notes.db`.

**Windows note:** the provided `examples/test_api.py` prints a note containing `₹`, which crashes on a Windows console that uses the cp1252 encoding (`UnicodeEncodeError`). Run it with UTF-8 output; this is a console setting and does not affect the server:
PowerShell `$env:PYTHONIOENCODING="utf-8"; python examples/test_api.py`, Git Bash `PYTHONIOENCODING=utf-8 python examples/test_api.py`. My own scripts set UTF-8 output themselves.

### Browser tests (TestSprite)

The web app was also tested end to end in a real browser with [TestSprite](https://www.testsprite.com). TestSprite read the code and this README, wrote a plan of 45 tests, and ran them against the app started with `python run.py`, signed in as a test account. **All 45 passed** (12 December 2026).

| Area | Tests | Passed |
|---|---|---|
| The notes page needs a login (redirects to sign in) | 5 | 5 |
| Sign up, including the password checklist, a taken username and mismatched passwords | 10 | 10 |
| Sign in, including a wrong password | 3 | 3 |
| Log out | 2 | 2 |
| Add notes: category, Uncertain flag, example notes, empty note blocked | 4 | 4 |
| Filter by category | 3 | 3 |
| Search by keyword and by meaning, no-match message, clearing a search | 8 | 8 |
| Fix a category, delete a note | 3 | 3 |
| Profile panel | 5 | 5 |
| Light and dark theme | 2 | 2 |
| **Total** | **45** | **45** |

Not covered by these browser tests: the login rate limit (only one wrong password was tried; `tests/test_version4.py` covers it), the PostgreSQL and load-balanced setup (`python cluster.py`), and whether a category is *correct* (the classifier's accuracy is measured in RESULTS.md). Some of the 45 tests check the same thing twice.

Full report with each test's steps and a recording: [testsprite_tests/testsprite-mcp-test-report.md](testsprite_tests/testsprite-mcp-test-report.md). The tests are Playwright scripts in `testsprite_tests/` that open http://localhost:8000 and sign in as `testsprite_user`. To run them yourself, create that account first (its password is in the scripts).

## 8. How it works

```
note text ──► all-MiniLM-L6-v2 sentence embedding (384 numbers, pre-trained, not trained here)
          ──► LogisticRegression (trained on train.csv) ──► probabilities for the 4 categories
                                                         ├─► category = highest probability
                                                         └─► uncertain = highest probability < 0.50

fallback when the embedding model is unavailable:
note text ──► normalize (lowercase, ₹→"rupees", times/dates/numbers → tokens)
          ──► TF-IDF word 1-2-grams (stop words removed) + TF-IDF char 2-5-grams
          ──► LogisticRegression ──► same outputs
```

- **Why this model:** with only 156 training notes, the classifier cannot learn much English by itself. The embedding model brings that knowledge: it puts sentences with similar meaning close together, so "Our return journey from Jaipur" lands near the travel notes even though "journey" never appears in training. A logistic regression on top is quick to train (under a second), needs no GPU, and gives probabilities for the Uncertain flag. It is the same embedding model semantic search already uses, so it adds no download.
- **How it was chosen:** the training data is built from 48 sentence templates, and validation uses none of them. Ordinary cross-validation said 0.96, but validation gave 0.67 for the first model. I switched to **template-grouped cross-validation** on the training data. It first showed that removing stop words and adding character n-grams helps TF-IDF (0.565 → 0.785; validation 0.666 → 0.876), then that sentence vectors do much better (1.000; validation 1.000). Details in [RESULTS.md](RESULTS.md).
- **Why keep TF-IDF:** the app loads `models/classifier_tfidf.joblib` automatically when the embedding model cannot be loaded (for example offline before it is downloaded, or with `SMART_NOTES_SEARCH=hybrid`), and every TF-IDF prediction can be broken down into per-word contributions (`train.py` prints them for each mistake).
- **Search (hybrid):** TF-IDF similarity between the query and each note, plus a bonus when the trained classifier is confident about the query's category. So `money transfer` finds "Move ₹2,000 into the savings account" although they share no words. Hit rate @3: keyword 0.60, TF-IDF 0.67, hybrid 1.00 (with an important caveat in RESULTS.md).
- **Storage (Version 2):** SQLite file `storage/notes.db` with tables `users`, `sessions`, `notes`. Every note query includes `WHERE user_id = ?`. New IDs are handed out inside a write-locked transaction (`BEGIN IMMEDIATE`), so parallel processes never get the same ID.
- **Accounts (Version 2):** passwords stored only as salted PBKDF2-SHA256 hashes; login returns a random token, of which the database stores only a SHA-256 hash; sessions last 7 days.
- **Search cache (Version 2):** each user's TF-IDF search index is cached and rebuilt only when their notes change: a repeat search over 1,000 notes takes ~18 ms instead of ~175 ms.
- **Semantic search (Version 3):** each note is turned into a 384-number vector by the `all-MiniLM-L6-v2` sentence-embedding model when it is saved, and the vector is stored with the note. A search compares the query's vector with the notes' vectors (cosine similarity). Scores above 0.30 are matches; 0.20–0.30 are shown as *Possibly related*. Test hit@3 0.87 with no false results for unrelated queries; on paraphrase queries 0.80 vs 0.33 for hybrid. Details: [VERSION3.md](VERSION3.md). If the model cannot be loaded, search falls back to hybrid.

## 9. Project layout

```
app.py                  FastAPI server: web page, /classify, notes & search routes
run.py                  starts the server (IPv4 + IPv6 so "localhost" is fast; --workers N)
train.py                baselines, model selection, validation metrics, error analysis, saves model
evaluate_uncertainty.py out-of-scope trade-off table
evaluate_search.py      search hit-rate evaluation
evaluate_api.py         validation metrics via the running API
load_starter.py         one-line loading of N001-N012 for a user (--user NAME)
migrate_json.py         import Version 1 storage/notes.json into a user's account
benchmark_v2.py         Version 2 measurements (parallel writers, search speed)
postgres_local.py       Version 4: a private PostgreSQL for the project (start / stop / status)
cluster.py              Version 4: N app servers + load balancer on one PostgreSQL
balancer.py             Version 4: round-robin load balancer with health checks
retrain.py              Version 4: retrain with users' corrections; deploy only if not worse
migrate_sqlite_to_postgres.py  Version 4: copy accounts and notes from SQLite to PostgreSQL
benchmark_v4.py         Version 4 measurements
smart_notes/
  classifier.py         preprocessing, model variants, NoteClassifier (load/predict/uncertain)
  data.py               dataset loading, baselines, template grouping for CV
  search.py             keyword / TF-IDF / hybrid / semantic search
  embeddings.py         sentence-embedding model for semantic search (Version 3)
  db.py                 SQLite (Version 2) or PostgreSQL (Version 4) database and schema
  auth.py               accounts, password hashing, login sessions (Version 2)
  store.py              per-user note storage in SQLite, ID scheme
  json_store.py         Version 1 JSON storage (kept for migration and comparison)
frontend/               source of the web page (React + TypeScript + Tailwind, Version 4)
static/                 the built web page (index.html + assets/), served by app.py
tests/                  pytest suite
testsprite_tests/       browser tests (Playwright, generated by TestSprite) and their report
data/                   provided data + search_queries.json + search_no_match_queries.json
                        + search_dev_queries.json + search_dev_no_match.json (Version 3)
                        + demo_corrections.csv (Version 4) + hard_notes.csv (24 tricky notes for error analysis)
models/classifier.joblib        trained model: sentence embeddings + logistic regression (re-created by train.py)
models/classifier_tfidf.joblib  TF-IDF fallback, used without PyTorch (re-created by train.py)
```

## 10. Limitations

- Small synthetic dataset: 50 validation notes, so one note = 2 points of accuracy. Travel is the weakest category (recall 0.62).
- Known bias: notes containing a time or day lean towards **Study**. This causes the "railway station by 10 AM" mistake and the 3 missed out-of-scope notes ("Doctor's appointment on Tuesday at 4 PM" is predicted Study with confidence 0.72).
- The uncertain flag catches 9 of 12 out-of-scope notes but also flags 20% of normal notes. The threshold and the search cut-off were chosen on the same small data they are reported on.
- Semantic search (Version 3) still misses some phrasings: "where am I staying" and "school work" score below the 0.30 cut-off (they appear under *Possibly related*). On the test queries it misses "what do I need to buy?" and "homework deadlines", which hybrid found. Its cut-offs were chosen on only 15 + 8 development queries.
- Version 2 and 3 suit tens to about a hundred users on one machine (SQLite allows one writer at a time). Version 4 removes that limit with PostgreSQL and several servers, but everything still runs on this computer: the "many machines" setup is shown with several processes and a Python load balancer, not real machines. Not built: password reset, HTTPS, a vector index (pgvector is not installed here). See VERSION4.md.

## 11. Scaling plan

| | Version 1 | Version 2 | Version 3 | **Version 4 (current)** | Next |
|---|---|---|---|---|---|
| Storage | JSON file | SQLite, `user_id` per note | same, plus a vector per note | **PostgreSQL (or SQLite)** | managed PostgreSQL with replicas |
| Users | none | accounts + login sessions | same | **+ login rate limiting** | password reset, HTTPS |
| Serving | 1 process | `--workers N` on one machine | same | **N servers behind a load balancer** | real machines, nginx / cloud balancer |
| Search | TF-IDF + category, rebuilt per query | same, cached per user | sentence embeddings (by meaning) | same | pgvector index for millions of notes |
| Model | trained once | same | same | **users' corrections, retrain, deploy only if not worse** | retrain on a schedule |
