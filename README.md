# Smart Notes Assistant (Version 3)

> **This is the `version3` branch**: semantic search (sentence embeddings), built on Version 2 (user accounts, SQLite storage, multi-process serving), which is built on Version 1. The assessment submission is Version 1 on the `main` branch. What changed and why, with measurements: [VERSION2.md](VERSION2.md), [VERSION3.md](VERSION3.md).

Save short notes, have them **classified into Study / Money / Travel / Shopping by a model trained here**, flag notes the model is unsure about (e.g. "Call grandma this weekend"), and **search** them by keyword or meaning.

- Model: TF-IDF (words + character n-grams) + logistic regression, scikit-learn. **Validation: 0.88 accuracy, 0.876 macro-F1.**
- One FastAPI server provides the web page **and** the `POST /classify` API, both using the same saved model file.
- **Version 2:** each user logs in and sees only their own notes; notes are stored in SQLite (`storage/notes.db`) and survive restarts; the server can run several processes.
- **Version 3:** search matches by meaning: "travelling" finds "next week trip to goa". Weaker matches are shown separately as *Possibly related*.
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

Reads `data/train.csv`, compares the baselines and model variants, prints validation accuracy / macro-F1 and the analysis of each mistake, and saves `models/classifier.joblib` (the file the app loads) plus `reports/metrics.json`. It takes a few seconds and gives the same result every run.

## 3. Start the app and the API

```bash
python run.py
```

- Web app: **http://localhost:8000**
- API: **POST http://localhost:8000/classify**
- Other port: `python run.py --port 8080`
- Several processes (Version 2): `python run.py --workers 4`, then use **http://127.0.0.1:8000**

On first visit, open the **Create account** tab and choose a username (3–30 letters, numbers or _) and a password with at least 8 characters, one capital letter, one small letter, one number and one special character. The checklist under the field turns green as each rule is met, and the eye button shows or hides what you typed. Next time, use the **Log in** tab. Once logged in, **Profile** shows your name, join date and note counts, and **Switch / new account** logs out so you can use, or create, another account.

`run.py` starts uvicorn on a socket that accepts both IPv4 and IPv6. With plain `uvicorn app:app` on Windows, every request to `localhost` was delayed about 2 seconds (see AI_WORKFLOW.md). `uvicorn app:app --port 8000` still works if you use `http://127.0.0.1:8000`.

## 4. Load the 12 sample notes (N001–N012)

Either click **"Load sample notes (N001–N012)"** in the web app (while logged in), or run (with or without the server running):

```bash
python load_starter.py --user <your username>
```

Each user gets their own copy. Loading twice adds nothing the second time. Notes you add get IDs `U0001`, `U0002`, … so they can never collide with `N001`–`N012`, and IDs are never reused after a delete.

## 5. Using the app

| Feature | How |
| --- | --- |
| Add a note | Type it and press **Save**. The predicted category is shown; low-confidence notes get a yellow **Uncertain** badge. Empty notes show an error message. |
| View notes | "Saved notes" table: ID, text, category, Uncertain badge, model confidence. |
| Filter | Buttons **All / Study / Money / Travel / Shopping / Uncertain**. Uncertain notes also appear under their best-guess category, still badged. |
| Search | Keywords (`hotel`) or a phrase (`what do I need to buy?`). Results show ID, text, category and relevance score, best first. If nothing scores above the relevance cut-off, it says "No notes match this search well." |
| Restart | Stop the server (Ctrl+C) and run `python run.py` again. Notes are in `storage/notes.db`; you stay logged in for 7 days. |
| Log out | **Log out** button (ends the session on the server too). |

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
pytest                                   # 52 tests: /classify, invalid input, save/reload, starter IDs, filter, search,
                                         #   accounts, user isolation, parallel writers, migration, search cache,
                                         #   semantic search
python evaluate_uncertainty.py           # out-of-scope vs validation flag rates at several thresholds
python evaluate_search.py                # hit rate @3 (and hit@1, MRR) for keyword / TF-IDF / hybrid / semantic search
python evaluate_search.py --set dev      # Version 3: the development queries used to choose the model and cut-offs
python benchmark_v2.py                   # Version 2: JSON vs SQLite with parallel writers; search speed
```

With the server running (step 3):

```bash
python examples/test_api.py --url http://localhost:8000/classify   # the provided format self-test
python evaluate_api.py --url http://localhost:8000/classify        # validation metrics recomputed through the API
```

The tests use a temporary database, never your real `storage/notes.db`.

**Windows note:** the provided `examples/test_api.py` prints a note containing `₹`, which crashes on a Windows console that uses the cp1252 encoding (`UnicodeEncodeError`). Run it with UTF-8 output; this is a console setting and does not affect the server:
PowerShell `$env:PYTHONIOENCODING="utf-8"; python examples/test_api.py`, Git Bash `PYTHONIOENCODING=utf-8 python examples/test_api.py`. My own scripts set UTF-8 output themselves.

## 8. How it works

```
note text ──► normalize (lowercase, ₹→"rupees", times/dates/numbers → tokens)
          ──► TF-IDF word 1-2-grams (stop words removed) + TF-IDF char 2-5-grams
          ──► LogisticRegression ──► probabilities for the 4 categories
                                  ├─► category = highest probability
                                  └─► uncertain = highest probability < 0.50
```

- **Why this model:** with 156 training notes, a linear model on TF-IDF features is quick to train, does well on small data and is easy to explain: every prediction can be broken down into per-word contributions (`train.py` prints them for each mistake). No GPU is needed.
- **How it was chosen:** the training data is built from 48 sentence templates, and validation uses none of them. Ordinary cross-validation said 0.96, but validation gave 0.67 for the first model. I switched to **template-grouped cross-validation** on the training data. It showed that removing stop words and adding character n-grams helps (0.565 → 0.785), and validation confirmed it (0.666 → 0.876). Details in [RESULTS.md](RESULTS.md).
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
smart_notes/
  classifier.py         preprocessing, model variants, NoteClassifier (load/predict/uncertain)
  data.py               dataset loading, baselines, template grouping for CV
  search.py             keyword / TF-IDF / hybrid / semantic search
  embeddings.py         sentence-embedding model for semantic search (Version 3)
  db.py                 SQLite database and schema (Version 2)
  auth.py               accounts, password hashing, login sessions (Version 2)
  store.py              per-user note storage in SQLite, ID scheme
  json_store.py         Version 1 JSON storage (kept for migration and comparison)
static/index.html       the web page (plain HTML + JavaScript)
tests/                  pytest suite
data/                   provided data + search_queries.json + search_no_match_queries.json
                        + search_dev_queries.json + search_dev_no_match.json (Version 3)
models/classifier.joblib  trained model (re-created by train.py)
```

## 10. Limitations

- Small synthetic dataset: 50 validation notes, so one note = 2 points of accuracy. Travel is the weakest category (recall 0.62).
- Known bias: notes containing a time or day lean towards **Study**. This causes the "railway station by 10 AM" mistake and the 3 missed out-of-scope notes ("Doctor's appointment on Tuesday at 4 PM" is predicted Study with confidence 0.72).
- The uncertain flag catches 9 of 12 out-of-scope notes but also flags 20% of normal notes. The threshold and the search cut-off were chosen on the same small data they are reported on.
- Semantic search (Version 3) still misses some phrasings: "where am I staying" and "school work" score below the 0.30 cut-off (they appear under *Possibly related*). On the test queries it misses "what do I need to buy?" and "homework deadlines", which hybrid found. Its cut-offs were chosen on only 15 + 8 development queries.
- Version 2 suits tens to about a hundred users on one machine. SQLite allows one writer at a time (measured: fine for this app's load). No password reset, no login rate limiting, and no HTTPS (it runs locally). See VERSION2.md.

## 11. Scaling plan

| | Version 1 (`main`) | Version 2 | **Version 3 (this branch)** | Version 4 (not built) |
|---|---|---|---|---|
| Storage | JSON file | SQLite, `user_id` per note | **same, plus a vector per note** | PostgreSQL |
| Users | none | accounts + login sessions | same | same, plus password reset, rate limiting |
| Serving | 1 process | `--workers N` on one machine | same | several machines behind a load balancer |
| Search | TF-IDF + category, rebuilt per query | same, cached per user | **sentence embeddings (by meaning)** | pgvector index for millions of notes |
| Model | trained once | same | same | log uncertain notes and user corrections, retrain regularly, deploy only if better |
