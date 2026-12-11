# Smart Notes Assistant

Save short notes, have them **classified into Study / Money / Travel / Shopping by a model trained here**, flag notes the model is unsure about (e.g. "Call grandma this weekend"), and **search** them by keyword or meaning.

- Model: TF-IDF (words + character n-grams) + logistic regression, scikit-learn. **Validation: 0.88 accuracy, 0.876 macro-F1.**
- One FastAPI server provides the web page **and** the `POST /classify` API, both using the same saved model file.
- Notes are stored in a JSON file and survive restarts.
- Runs locally on CPU. No paid service, API key or internet connection is needed after install.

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

`run.py` starts uvicorn on a socket that accepts both IPv4 and IPv6. With plain `uvicorn app:app` on Windows, every request to `localhost` was delayed about 2 seconds (see AI_WORKFLOW.md). `uvicorn app:app --port 8000` still works if you use `http://127.0.0.1:8000`.

## 4. Load the 12 sample notes (N001–N012)

Either click **"Load sample notes (N001–N012)"** in the web app, or run (with or without the server running):

```bash
python load_starter.py
```

Loading twice adds nothing the second time. Notes you add get IDs `U0001`, `U0002`, … so they can never collide with `N001`–`N012`, and IDs are never reused after a delete.

## 5. Using the app

| Feature | How |
| --- | --- |
| Add a note | Type it and press **Save**. The predicted category is shown; low-confidence notes get a yellow **Uncertain** badge. Empty notes show an error message. |
| View notes | "Saved notes" table: ID, text, category, Uncertain badge, model confidence. |
| Filter | Buttons **All / Study / Money / Travel / Shopping / Uncertain**. Uncertain notes also appear under their best-guess category, still badged. |
| Search | Keywords (`hotel`) or a phrase (`what do I need to buy?`). Results show ID, text, category and relevance score, best first. If nothing scores above the relevance cut-off, it says "No notes match this search well." |
| Restart | Stop the server (Ctrl+C) and run `python run.py` again. Notes are in `storage/notes.json`. |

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

Other routes (used by the web page): `GET /api/notes?category=…`, `POST /api/notes`, `DELETE /api/notes/{id}`, `POST /api/notes/load-starter`, `GET /api/search?q=…`, `GET /health`. Interactive docs: http://localhost:8000/docs

## 7. Tests and evaluations

With the model trained (step 2):

```bash
pytest                                   # 21 tests: /classify, invalid input, save/reload, starter IDs, filter, search
python evaluate_uncertainty.py           # out-of-scope vs validation flag rates at several thresholds
python evaluate_search.py                # hit rate @3 (and hit@1, MRR) for keyword / TF-IDF / hybrid search
```

With the server running (step 3):

```bash
python examples/test_api.py --url http://localhost:8000/classify   # the provided format self-test
python evaluate_api.py --url http://localhost:8000/classify        # validation metrics recomputed through the API
```

The tests use a temporary notes file, never your real `storage/notes.json`.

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
- **Storage:** `storage/notes.json`, re-read on each request (so `load_starter.py` and the server always agree), and written atomically (temporary file + rename).

## 9. Project layout

```
app.py                  FastAPI server: web page, /classify, notes & search routes
run.py                  starts the server (IPv4 + IPv6 so "localhost" is fast)
train.py                baselines, model selection, validation metrics, error analysis, saves model
evaluate_uncertainty.py out-of-scope trade-off table
evaluate_search.py      search hit-rate evaluation
evaluate_api.py         validation metrics via the running API
load_starter.py         one-line loading of N001-N012
smart_notes/
  classifier.py         preprocessing, model variants, NoteClassifier (load/predict/uncertain)
  data.py               dataset loading, baselines, template grouping for CV
  search.py             keyword / TF-IDF / hybrid search
  store.py              JSON note storage, ID scheme
static/index.html       the web page (plain HTML + JavaScript)
tests/                  pytest suite
data/                   provided data + search_queries.json + search_no_match_queries.json
models/classifier.joblib  trained model (re-created by train.py)
```

## 10. Limitations

- Small synthetic dataset: 50 validation notes, so one note = 2 points of accuracy. Travel is the weakest category (recall 0.62).
- Known bias: notes containing a time or day lean towards **Study**. This causes the "railway station by 10 AM" mistake and the 3 missed out-of-scope notes ("Doctor's appointment on Tuesday at 4 PM" is predicted Study with confidence 0.72).
- The uncertain flag catches 9 of 12 out-of-scope notes but also flags 20% of normal notes. The threshold and the search cut-off were chosen on the same small data they are reported on.
- Search understands meaning only through the 4 categories: "where am I staying" does not find the hotel note. Sentence embeddings would be the next step.
- Single user, single process, JSON file. Fine for this app, not for many users (see below).

## 11. If this had many users (not built)

| | Now (v1) | Next steps |
|---|---|---|
| Storage | JSON file | SQLite → PostgreSQL, with a `user_id` per note |
| Users | none | login; each user searches only their own notes |
| Serving | 1 process | several stateless API copies behind a load balancer; the model is small and loaded once |
| Search | computed per query | stored note vectors; pgvector / Elasticsearch at scale |
| Model | trained once | log uncertain notes and user corrections, retrain regularly, deploy only if better |
