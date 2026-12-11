# AI_WORKFLOW

> **Draft. Harshitha: rewrite this in your own words before submitting.** It records what actually happened in the Claude Code session. Add your own checks, and anything you changed yourself.

## 1. Tools

- **Claude Code** (Claude Opus 5.5, in VS Code): read the assessment pack, wrote the code, and ran the experiments and tests.
- Python 3.11, scikit-learn, FastAPI, pytest; `curl` for manual API checks.

## 2. One delegated task

After asking Claude to summarise the assessment pack, I wrote:

> `yes start building version 1`

("Version 1" was the plan we had agreed: FastAPI + scikit-learn TF-IDF/logistic regression + JSON storage + pytest, built in the order model and `/classify`, then app, then evaluations and docs.)

**What I kept:** the overall structure (one FastAPI server for UI and API, a shared `NoteClassifier` loaded once, a JSON store with `U0001`-style IDs).
**What changed after checking:** see below. Several first versions were wrong, and the fixes are backed by numbers.

## 3. Problems caught, and how each fix was checked

**a) Validation data leaked into the keyword baseline.** The first keyword-rule baseline contained words such as "cart", "journey", "credit", "deposit". These were written after looking at `validation.csv`, so the baseline was partly fitted to the validation set. *Symptom:* the "simple" baseline scored 0.86 accuracy, almost as good as the trained model (0.88), which was suspicious. *Fix:* the keywords now come only from the "Includes" column of `CATEGORY_GUIDE.md`. *Check:* re-ran `python train.py`; the honest baseline is 0.56 accuracy / 0.53 macro-F1.

**b) Cross-validation was badly over-optimistic.** Ordinary 5-fold CV on `train.csv` gave 0.96 macro-F1, but validation gave 0.67. *Diagnosis:* printing the sorted training data showed that it is made from 48 templates with only the city, subject or day swapped, and `train.py` confirms that 0/50 validation notes share a training template. *Fix:* template-grouped CV (`GroupKFold`). *Check:* grouped CV estimated 0.565 for the same model, close to validation. I then used grouped CV, not validation, to pick the final model.

**c) `/classify` took 2 seconds per request through `localhost`.** The provided `examples/test_api.py` passed every check but warned `slow response: 2075 ms`, and the contract requires under 1 s. *Diagnosis:* timed the same request two ways: `127.0.0.1` 0.03 s vs `localhost` 2.05 s. On Windows, `localhost` tries IPv6 (`::1`) first, plain uvicorn listens on IPv4 only, and the failed attempt costs about 2 s. *Fix:* `run.py` listens on a dual-stack socket. *Check:* `localhost` now takes 0.027 s, and `test_api.py` shows 19–48 ms with all checks passing.

**d) `₹` crashed the scripts on the Windows console** (`UnicodeEncodeError: 'charmap' codec can't encode character '₹'`). *Fix:* my scripts call `sys.stdout.reconfigure(encoding="utf-8")`. The provided `test_api.py` has the same problem; I did not edit it, but documented `PYTHONIOENCODING=utf-8` in the README.

**e) A wrong number in the README.** The example `/classify` response was first written without running it (confidence 0.9147). Running the actual `curl` gave 0.9194, so the README now shows the real output.

**f) Search looked perfect but wasn't.** Hybrid search scored hit@3 = 1.00. I added a "category only" control, which scored 0.87 by itself, because each category has just 3 of the 12 notes. I also added hit@1 (0.87) and a set of queries that should match nothing. That showed that the 0.10 relevance cut-off let "dentist appointment" and "call mom" return unrelated notes. Raising the cut-off to 0.20 fixed "call mom"; "dentist appointment" still fails and is reported in RESULTS.md.

## Time spent

About X hours. *(fill in)*
