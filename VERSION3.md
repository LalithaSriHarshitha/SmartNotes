# Version 3: semantic search

Version 1 (the first commit, `82040db`) is the original assessment submission. Version 2 (branch `version2`) added accounts, SQLite and several processes. Version 3 (commit `076d9f8`; `main` now holds the final Version 4) changes **only search**: it now matches notes by meaning. The classifier, the Uncertain flag, `/classify`, accounts and storage are unchanged, so every number in RESULTS.md and VERSION2.md still applies.

## The problem

A user saved "next week trip to goa" and searched **travelling**. Version 2 returned nothing:

| Search | Version 2 hybrid score | Found? (cut-off 0.20) |
|---|---:|---|
| trip | 0.74 | yes |
| goa | 0.54 | yes |
| travelling | 0.14 | no |
| holiday | 0.16 | no |
| vacation | 0.00 | no |

Version 2's search has two parts, and both fail here.
1. **TF-IDF** compares words and letter sequences. "travelling" and "trip" share only "tr".
2. **The category bonus** helps only when the classifier is confident about the query's category. A single word like "travelling" gets 32% confidence, so it is Uncertain and gets no bonus.

## The fix: sentence embeddings

An embedding model turns a text into a list of 384 numbers (a vector). It was trained so that texts with similar meaning get similar vectors. A search compares the query's vector with each note's vector by **cosine similarity**. The vectors have length 1, so this is just a dot product. "travelling" and "next week trip to goa" share no words, but their vectors are close.

- **Model:** `sentence-transformers/all-MiniLM-L6-v2`: 90 MB, runs on CPU, downloaded once from Hugging Face and then loaded from the local cache.
- **Stored, not recomputed:** each note's vector is computed once when the note is saved and stored in a new `notes.embedding` column (384 × 4 bytes = 1.5 KB per note). Notes saved before Version 3, or by `load_starter.py` / `migrate_json.py`, which run without the model, get their vector the first time their owner searches.
- **Two levels of results:** scores above **0.30** are matches. Scores from **0.20 to 0.30** are shown under the heading *Possibly related*, because no single cut-off separated good matches from unrelated ones (see below).
- **Fallback:** if the model cannot be loaded (package missing, or offline on the very first start), search uses Version 2's hybrid method. `/health` reports which one is active, and `SMART_NOTES_SEARCH=hybrid` forces the fallback.

## How the model and cut-offs were chosen: a separate development set

The 15 test queries in `data/search_queries.json` were written in Version 1, and hybrid already scores 1.00 hit@3 on them. Choosing a model or cut-off on those same queries would make the reported number meaningless. So I wrote a **development set** first:
- `data/search_dev_queries.json`: 15 queries, **each sharing no words** with its target note ("travelling", "landlord", "send back a faulty item", ...).
- `data/search_dev_no_match.json`: 8 queries that match no note ("walk the dog", "visit the doctor", ...).

Every choice below was made on the development set only. The test set was run once, at the end.

### Model comparison (development set, 12 starter notes)

"Ranked in top 3" ignores the cut-off. "At the best cut-off" uses the cut-off that gives the most correct results with the fewest unrelated ones.

| Model | Size | Ranked in top 3 | At the best cut-off: found / unrelated queries returning results | Time per search |
|---|---|---:|---|---:|
| **all-MiniLM-L6-v2** | 90 MB | **15/15** | **12/15, 0/8** (cut-off 0.30) | **9 ms** |
| all-mpnet-base-v2 | 420 MB | 15/15 | 10/15, 0/8 | 29 ms |
| multi-qa-MiniLM-L6-cos-v1 | 90 MB | 14/15 | 9/15, 0/8 | |
| multi-qa-mpnet-base-cos-v1 | 420 MB | 15/15 | 10/15, 0/8 | |
| bge-small-en-v1.5 | 130 MB | 14/15 | 12/15, 0/8 | |
| gte-small | 130 MB | 15/15 | 15/15, 1/8, but good and unrelated scores differ by only 0.01 (0.81 vs 0.82), so the cut-off is fragile | |
| e5-small-v2 | 130 MB | 13/15 | 4/15, 0/8 | |

I also tried adding the classifier's category bonus to the semantic score. It raised hits but made unrelated queries return results: MiniLM went from 12/15 with 0/8 to 14/15 with 2/8. **Plain semantic scoring was kept.**

MiniLM was chosen because it tied best at its cut-off (with bge-small: 12/15 found, 0/8 unrelated), and it is smaller and the fastest measured. MPNet puts the Goa note 1st for "travelling" (MiniLM puts it 2nd), but choosing a model to fit one example would be tuning on an anecdote.

### Cut-off trade-off (development set)

| Cut-off | hit@3 | Unrelated queries returning results |
|---:|---:|---:|
| 0.20 | 1.00 | 6/8 |
| 0.25 | 0.93 | 2/8 |
| **0.30** | **0.80** | **0/8** (used for matches) |
| 0.35 | 0.60 | 0/8 |
| 0.40 | 0.33 | 0/8 |

Every expected note scored at least 0.24, and unrelated queries reached up to 0.28: the two ranges overlap. Hence the two levels. Above 0.30 is a match. From 0.20 to 0.30, the note is shown under *Possibly related* with the label "they may or may not be what you are looking for". Including that list, the expected note is shown for **15/15** development queries, but 6 of 8 unrelated queries also show something there.

## Results

`python evaluate_search.py --set dev` (the set used for the choices):

| Approach | hit@3 | hit@1 | Unrelated queries returning results |
|---|---:|---:|---:|
| keyword | 0.00 | 0.00 | 0/8 |
| TF-IDF | 0.13 | 0.13 | 1/8 |
| hybrid (Version 2) | 0.33 | 0.20 | 1/8 |
| **semantic (Version 3)** | **0.80** | **0.80** | **0/8** |

`python evaluate_search.py` (the Version 1 test set, run once after all choices were made):

| Approach | hit@3 | hit@1 | MRR@3 | hit@3, queries sharing no words (6) | Unrelated queries returning results |
|---|---:|---:|---:|---:|---:|
| keyword | 0.60 | 0.60 | 0.60 | 0.00 | 0/5 |
| TF-IDF | 0.67 | 0.67 | 0.67 | 0.17 | 1/5 |
| hybrid (Version 2) | **1.00** | 0.87 | **0.93** | **1.00** | 2/5 (dentist appointment, birthday party) |
| **semantic (Version 3)** | 0.87 | 0.87 | 0.87 | 0.83 | **0/5** |

**Reading this honestly**
- On the test set, semantic search is **not** better on hit@3: 0.87 vs 1.00. It misses "what do I need to buy?" (N004, N012) and "homework deadlines" (N005, N009). Both appear under *Possibly related*: with that list, 15/15 test queries show the expected note, but all 5 unrelated queries also show something there.
- It is better on the two things the test set measures less well. It returns **no wrong results** for unrelated queries (0/5 vs 2/5). And it handles **new phrasings**: 0.80 vs 0.33 on the development paraphrases.
- Hybrid's 1.00 relies partly on the category bonus. That bonus helps exactly the queries in the test set, which were written while building it. The development set shows how it behaves on wording it has not seen.
- Both query sets are small (15 + 8 and 15 + 5), so one query changes hit@3 by about 0.07.

**Not tried, as a next step:** combining semantic and hybrid scores (for example, a match in either counts). It might recover the two test misses, but it would also bring back hybrid's false results. It should be evaluated on a new set of queries, since the current test set has now been seen.

## Speed and size

| Measure | Version 2 | Version 3 |
|---|---:|---|
| Save a note (classify + store) | 12.6 ms | 31.8 ms (also computes the embedding) |
| Search, 100 notes | 14.6 ms | 21.7 ms |
| Search, 1,000 notes | 30.7 ms | 40.0 ms |
| Database, 1,000 notes | | 2.1 MB (vectors included) |
| Server start | about a second (only the small classifier) | ~10 s, almost all of it Python importing the `transformers` library (the model loads in 0.4 s); the first start also downloads the model |
| Install | | + `sentence-transformers`, `transformers` and `torch` (a large download) |

Search compares the query with every note: one matrix product, about 10 ms at 1,000 notes, plus loading the vectors from SQLite. That is fine for thousands of notes per user. For millions it would need a vector index (for example pgvector in PostgreSQL, listed under Version 4 in the README).

## Tests (`tests/test_semantic_search.py`, 9 new, 52 in total)

- "landlord" finds the rent note and "send back a faulty item" finds the headphones note (no shared words).
- "travelling" finds "next week trip to goa", the example that started Version 3.
- An unrelated query ("go for a run") gives no matches.
- Matches score above 0.30, and *Possibly related* results score 0.20–0.30.
- Every saved note has a normalised 384-number vector in the database.
- Notes with no vector (older databases) get one on the first search.
- One user's search never returns another user's notes.
- With `SMART_NOTES_SEARCH=hybrid`, search falls back to the Version 2 method.

## Files

- `smart_notes/embeddings.py` (new): loads the model once per process, encodes text, and converts vectors to and from bytes for SQLite.
- `smart_notes/search.py`: `semantic` approach, `semantic_scores`, the two cut-offs (`MIN_SCORE["semantic"] = 0.30`, `RELATED_SCORE = 0.20`).
- `smart_notes/store.py`: computes and stores vectors on save; `search_data()` returns the notes and their vectors, filling in missing ones.
- `smart_notes/db.py`: `embedding` column, added automatically to Version 2 databases.
- `app.py`: `/api/search` uses semantic search and returns `results` and `related`; `/health` reports `version: 3` and the search method.
- `static/index.html`: the *Possibly related* list.
- `evaluate_search.py`: semantic approach, `--set dev`, the cut-off table.
- `data/search_dev_queries.json`, `data/search_dev_no_match.json` (new).
