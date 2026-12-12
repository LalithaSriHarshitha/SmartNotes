# RESULTS

All numbers below are printed by the commands shown, and are deterministic (fixed seed, no randomness in the final model). They were last re-run on 12 Dec 2026, when the classifier was switched from TF-IDF to sentence-embedding vectors (the TF-IDF model is kept as a fallback; both are trained by the same command).

## Dataset and training

- Training rows: 156 (`data/train.csv`)
- Validation rows: 50 (`data/validation.csv`), used **only** for the final measurement, never for choosing the model
- Hard notes: 24 (`data/hard_notes.csv`), 6 per category, written by me to be tricky (words that point to the wrong category, e.g. "Revise the chapter on compound interest before the quiz" is Study). Written after the model was chosen and before looking at any prediction for them; never used for training or choosing. They exist because the final model makes no mistakes on validation, and an error analysis needs mistakes.
- Command that reproduces these numbers: `python train.py`
- Baselines: (1) always predict the most frequent label; (2) keyword rules, with keywords taken only from the "Includes" column of `CATEGORY_GUIDE.md`
- **Final model (`embeddings`):** each note is turned into the 384-number vector of the pre-trained sentence-embedding model `sentence-transformers/all-MiniLM-L6-v2` (the same model semantic search uses), and `LogisticRegression(C=1)` is trained on those vectors from `train.csv`. The embedding model is not trained here; the logistic regression is. Saved as `models/classifier.joblib` (the embedding model is not inside the file; it is loaded from the local Hugging Face cache).
- **TF-IDF fallback (`word+char-stop`):** TF-IDF word 1–2-grams (English stop words removed) **+** TF-IDF character 2–5-grams → `LogisticRegression(C=10)`. Light preprocessing: lowercase, `₹` → "rupees", times/dates/numbers → placeholder tokens. Saved as `models/classifier_tfidf.joblib`; the app uses it automatically when the embedding model is unavailable (for example offline before the model is downloaded, or `SMART_NOTES_SEARCH=hybrid`). `/health` reports which one is running (`model_variant`). This was the final model until 12 Dec 2026. Code: `smart_notes/classifier.py`.
- Versions: Python 3.11.9, scikit-learn 1.9.1, numpy 2.4.6, pandas 3.0.6, sentence-transformers 6.3.0, torch 2.15.0; `random_state=42`

### An important property of the data

`train.csv` is built from **48 sentence templates**, each filled with different subjects, cities, items or days ("Book a hotel in **Chennai** for **Sunday**" / "Book a hotel in **Mumbai** for **Saturday**"). **None of the 50 validation notes uses a training template** (`train.py` checks this). So validation measures how well the model handles *new wording*, not new cities.

This makes ordinary cross-validation misleading: it puts near-copies of a sentence in both the training and the test fold. For the first model, ordinary 5-fold CV gave **0.960** macro-F1 while validation gave **0.666**. I therefore used **template-grouped CV** (`GroupKFold`: every template is in exactly one fold; `template_key()` in `smart_notes/data.py`) to choose between models. It estimated 0.565 for the first model, much closer to the truth.

## Metrics (validation dataset only)

| Approach | Accuracy | Macro-F1 | Hard notes accuracy (24) |
| --- | ---: | ---: | ---: |
| Baseline: majority label (Study) | 0.300 | 0.115 | |
| Baseline: keyword rules | 0.560 | 0.529 | |
| First model: word TF-IDF + LogReg | 0.640 | 0.666 | 0.875 |
| TF-IDF fallback: word (no stop words) + char TF-IDF + LogReg | 0.880 | 0.876 | 0.833 |
| **Final model: sentence embeddings + LogReg** | **1.000** | **1.000** | **0.958** |

The same numbers are reproduced through the running API with `python evaluate_api.py`: 1.000 / 1.000 with the final model, and 0.880 / 0.876 when the server runs the TF-IDF fallback. With the ONNX version of the embedding model (no PyTorch, as on Render) it is also 1.000 / 1.000, with the same 11/12 and 1/50 Uncertain flags.

**How to read the 1.000:** it is 50 out of 50 short synthetic notes, written in the same style as the training notes. It shows the model handles new wording far better than TF-IDF, not that it is never wrong: it makes 1 mistake on the 24 hard notes and misses 1 of the 12 out-of-scope notes (below). The extra knowledge comes from the pre-trained embedding model, which has seen a lot of English and knows that "railway station" and "journey" are about travel; the logistic regression only learns where the four categories lie among those vectors. (The first model's 0.875 on the hard notes, above the fallback's 0.833, is 1 note out of 24 and not a real difference.)

Per category (final model): precision, recall and F1 are 1.000 for all four categories (Study 15, Money 11, Travel 13, Shopping 11 notes). Confusion matrix: all 50 on the diagonal.

## Error analysis: final model (3 distinct mistakes)

The final model has no wrong predictions on validation, so its mistakes come from the hard notes, the out-of-scope notes and the Uncertain flag. `python train.py` prints the evidence (most similar training notes, by cosine similarity of the sentence vectors); the per-category similarities below come from the same vectors.

| Note | Expected | Got (confidence) | Reason (with evidence) |
| --- | --- | --- | --- |
| Compare prices for a second-hand textbook online. *(hard note)* | Shopping | Study (0.56) | The word "textbook" outweighs the sentence pattern. The closest single training notes are Shopping ("Compare prices for a backpack before buying", 0.56), but the note is closer to the Study notes **on average** (mean similarity 0.24 vs 0.18 for Shopping), and the logistic regression follows the overall direction of the vector, not the nearest note. Every training note about a textbook is Study ("Read the chemistry textbook after class"). |
| Charge the power bank tonight. *(out-of-scope)* | Uncertain | Money (0.60), not flagged | A different sense of a word, like "return" for the TF-IDF model. The nearest training notes are all "Pay the electricity bill by …" (0.61): "charge" and "power" sit close to electricity, and "bank" close to the Money notes about bank accounts. Mean similarity to Money 0.32 vs 0.19 or less for the others, so the model is fairly sure, and the 0.50 threshold does not catch it. |
| Find out the return window for the water bottle. *(validation)* | Shopping | Shopping (0.41), but **flagged Uncertain** | Correct, but unsure: "Find out" is close to "Find directions from the station" (Travel, 0.32), "return" has no Shopping example with this wording, and "water" also matches "The water bill payment is due" (Money, 0.28). The Shopping vote (0.41) wins, but below the 0.50 threshold, so the app shows a correct note with an Uncertain badge. |

## Error analysis: TF-IDF fallback (all 3 distinct mistakes)

The TF-IDF model (the final model before 12 Dec) makes 6 wrong predictions on validation, which come from 3 distinct templates. The vector model gets all six right.

| Note | Expected | Predicted (confidence) | Reason (with evidence) |
| --- | --- | --- | --- |
| I must reach the railway station by 10 AM. (×3: 10 AM / 2 PM / 8 AM) | Travel | Study (0.57) | The time feature. Strongest feature pushing Study over Travel: `word__timetoken` **+0.274**. In training, times appear mostly in Study notes ("Attend the Python tutorial at 8 AM", "exam starts at 6 PM"). "railway" never appears in training; "station" appears once. |
| Our return journey from Jaipur is on Wednesday/Friday. (×2) | Travel | Shopping (0.36) | The word "return". `word__return` **+0.529**, by far the largest push. In training "return" occurs only in Shopping ("Return the damaged backpack to the store"). "journey" never appears in training. The note means a *return trip*, a different sense of the same word. |
| Put snacks and cleaning items in the cart. | Shopping | Travel (0.32) | No known content words. "snacks", "cleaning", "items", "cart" never occur in training, so only weak character pieces decide (`char__ ca` +0.059 from "**ca**b"/"**ca**rry", `char__in ` +0.063). The 3 most similar training notes have similarity only 0.14. The model is guessing, and it does flag this note as uncertain (0.32 < 0.50). |

**Evidence method:** for a wrong prediction, each feature's push is `feature value × (coef[predicted] − coef[true])` of the logistic regression (`explain()` in `train.py`). We also list the most cosine-similar training notes. For example, the nearest training notes to the railway note are only 0.32 similar ("Find directions from the station to our hotel"), which confirms that it is new wording.

Mistakes of the **first model**, which the fix removed: 15 of its 18 errors were predicted **Travel**, for notes such as "I need to study mathematics for next week" and "Check the credit card balance on Sunday". Evidence (same `explain()` method): for the study note, the features pushing Travel over Study were `word__to` **+1.81** and `word__for` +0.69, and nothing else. The word "study" never appears in `train.csv`, and "to" is frequent in Travel templates ("Arrange a cab **to** the airport", "Plan the route **to** Mumbai"). For the credit-card note it was `check the` (+0.42) from "Check the train departure time". So with word features only, filler words that the templates happen to use decide unknown notes.

## What I tried to fix, and whether it worked

### Fix 1: stop words and character n-grams (TF-IDF)

**Problem found:** the first model relied on template filler words and failed on unseen vocabulary.
**Changes:** (a) remove English stop words, so filler words cannot drive predictions; (b) add character 2–5-grams, so related forms share features ("study" / "studies", "statement" / "statements").
**How it was chosen:** template-grouped 5-fold CV on `train.csv` only. Validation was not looked at for this choice; the chosen model was evaluated on validation once.

| Variant | Grouped CV macro-F1 (train only) |
| --- | ---: |
| word (first model) | 0.565 ± 0.212 |
| word, no stop words | 0.737 ± 0.145 |
| char only | 0.688 ± 0.169 |
| word + char | 0.685 ± 0.205 |
| **word, no stop words + char** (chosen) | **0.785 ± 0.151** |

**Result:** validation macro-F1 went from **0.666 → 0.876**, accuracy from 0.64 → 0.88. Stop-word removal was the bigger effect. The fix did **not** solve the "time → Study" problem (mistake 1), which also caused 3 missed out-of-scope notes.

### Fix 2: sentence-embedding vectors instead of TF-IDF

**Problem found:** all remaining TF-IDF mistakes were words the training notes never used ("railway", "journey", "snacks") or used in another sense ("return"). TF-IDF can only match words and letter groups it has seen in 156 notes.
**Change:** represent each note by its `all-MiniLM-L6-v2` sentence vector (already used for semantic search since Version 3) and train the logistic regression on those. Tried first in `experiment_embeddings.py` (vectors alone with C = 1, 10, 100, and TF-IDF + vectors with three weightings), then added to `train.py` as the `embeddings` variant.
**How it was chosen:** the same template-grouped CV on `train.csv` only. The vectors alone scored 1.000 ± 0.000 for every C tried, so the simplest version (vectors only, C = 1) was chosen; adding TF-IDF did not help (0.928 – 1.000 in the experiment).

| Variant | Grouped CV macro-F1 (train only) |
| --- | ---: |
| word, no stop words + char (TF-IDF fallback) | 0.785 ± 0.151 |
| **embeddings** (chosen) | **1.000 ± 0.000** |

**Result:** validation accuracy **0.88 → 1.00** (macro-F1 0.876 → 1.000), hard notes 0.83 → 0.96, out-of-scope notes flagged 9/12 → 11/12, correct validation notes wrongly flagged Uncertain 7 → 1. It also fixes the "time → Study" bias: the vector model has no time placeholder token.
**Cost:** the classifier now needs PyTorch and the 90 MB embedding model (about 10 s at start-up, already loaded for semantic search), which do not fit in the free Render plan's 512 MB. Render therefore runs the model's ONNX version with `onnxruntime` (no PyTorch): same vectors (cosine 0.9999999), same 1.000 accuracy, about 305 MB in total. The TF-IDF model is kept as the fallback for when the embedding model cannot be loaded.
**Side effect on retraining (`retrain.py`):** it deploys corrections only if the model is not worse on validation. With validation at 1.000, harm shows only when it causes mistakes there. 40 deliberately wrong corrections sent once changed nothing (the model learned 3% of them and stayed at 1.000); sent three times each, it learned 74% and dropped to 0.749, which the gate rejects (`tests/test_version4.py`).

## Search evaluation

- Query file: `data/search_queries.json` (15 queries over the 12 starter notes); `data/search_no_match_queries.json` (5 queries that should match nothing)
- Command: `python evaluate_search.py`
- **6 of the 15 queries share no content words** with their expected note (checked by the script, ignoring stop words), e.g. `money transfer` → N006, `groceries` → N012, `refund broken earphones` → N008, `housing payment` → N010.
- Queries were written before any search approach was evaluated.

| Search approach | Hit rate @3 | Hit @1 | MRR@3 | Hit@3 on the 6 no-overlap queries | No-match queries that return results |
| --- | ---: | ---: | ---: | ---: | ---: |
| Keyword baseline (content-word overlap) | 0.60 | 0.60 | 0.60 | 0.00 | 0/5 |
| TF-IDF (words + char 3–5-grams), cosine | 0.67 | 0.67 | 0.67 | 0.17 | 1/5 |
| **Hybrid: TF-IDF + category bonus from the trained classifier** (TF-IDF classifier) | **1.00** | **0.87** | **0.93** | **1.00** | 2/5 |
| *Control: category bonus only* | *0.87* | *0.40* | *0.60* | *0.83* | *1/5* |

These are the Version 1 numbers, measured with the TF-IDF classifier giving the category bonus; they are unchanged today when the TF-IDF fallback runs (`SMART_NOTES_SEARCH=hybrid python evaluate_search.py`). Since Version 3 the app searches with **semantic search** (sentence embeddings, see VERSION3.md); hybrid is its fallback. With the vector classifier giving the category bonus, hybrid scores 0.93 / 0.80 / 0.87, no-overlap 0.83, 1/5 no-match queries returning results: "homework deadlines" is no longer found, and "birthday party" no longer wrongly returns notes.

- **Approach used in the app: hybrid.** Score = TF-IDF cosine + 0.25 × P(note's category | query), where the bonus is used only when the classifier is confident about the query. Results must score above 0.20, otherwise the app says "No notes match this search well." It is the only approach that handles queries with different words but the same meaning, and it needs no extra download (an embedding model would add ~100 MB of PyTorch).
- **Caveat about the 1.00:** the control row shows that ranking by predicted category *alone* already reaches hit@3 = 0.87, because each category has only 3 of the 12 notes, so "top 3 of the right category" almost always contains the target. Hit@1 (0.87 vs 0.40) is the fairer comparison: TF-IDF puts the right note first within the category. On a larger note collection the category bonus would help much less.
- **The 0.20 relevance cut-off was chosen by looking at the scores of these same queries.** Below 0.20, TF-IDF matches were mostly shared word endings ("ment" in "appointment" / "assignment"). So the no-match numbers are optimistic.

**Queries that still fail:**
- `money transfer` and `housing payment`: top-3 hit, but the wrong Money note is **ranked first** (N010 rent, N002 electricity). The category bonus finds Money, but nothing in TF-IDF knows that "transfer" relates to "move … savings" or "housing" to "rent".
- `birthday party` (should match nothing) returns Shopping notes: training has "Purchase a birthday gift", so the classifier is confident the query is Shopping.
- `dentist appointment` (should match nothing) returns N005 because of the shared character n-gram "ment" (score 0.21, just above the cut-off).
- `where am I staying` (found while testing the app, not in the test set) returns nothing, though N007 (hotel) is the answer: no shared words, and the classifier is not confident the query is Travel.

## Notes that fit no category

- **Method:** `uncertain = (highest class probability of the logistic regression) < 0.50`. It comes from the model's own output; there is no keyword list. Command: `python evaluate_uncertainty.py`.
- **I did not train on `out_of_scope_examples.csv`.** All 12 notes are used only for choosing and evaluating the threshold. This means the out-of-scope numbers are measured on the same notes used to choose the threshold, so they are optimistic.

Final model (sentence embeddings):

| Setting (threshold) | Out-of-scope notes flagged | Validation notes flagged | Wrong validation predictions flagged |
| --- | ---: | ---: | ---: |
| 0.35 | 58% (7/12) | 0% (0/50) | 0/0 |
| 0.40 | 92% (11/12) | 0% (0/50) | 0/0 |
| **0.50 (chosen)** | **92% (11/12)** | **2% (1/50)** | **0/0** |
| 0.60 | 92% (11/12) | 8% (4/50) | 0/0 |
| 0.70 | 100% (12/12) | 40% (20/50) | 0/0 |

(Rows for 0.45 and 0.55 are also printed by the script.)

- **Why 0.50 is kept:** it was chosen for the TF-IDF model (table below) and was **not re-tuned** for the vector model, so these numbers are less optimistic than if it had been. Anything from 0.40 to 0.60 catches the same 11 of 12 out-of-scope notes; 0.50 flags only 1 correct note in 50. With 4 classes the lowest possible top probability is 0.25, so 0.50 reads as "the model is not even 50% sure".
- **Missed at 0.50:** "Charge the power bank tonight" (Money, 0.60), explained in the error analysis above. The three notes the TF-IDF model missed because of times and days ("Doctor's appointment on Tuesday at 4 PM", "Feed the cat before 8 AM", "Take the trash out on Thursday night") are all flagged now (0.36, 0.30, 0.28).

TF-IDF fallback (how 0.50 was chosen):

| Setting (threshold) | Out-of-scope notes flagged | Validation notes flagged | Wrong validation predictions flagged |
| --- | ---: | ---: | ---: |
| 0.40 | 58% (7/12) | 10% (5/50) | 3/6 |
| **0.50 (chosen)** | **75% (9/12)** | **20% (10/50)** | **3/6** |
| 0.60 | 92% (11/12) | 32% (16/50) | 6/6 |
| 0.70 | 92% (11/12) | 46% (23/50) | 6/6 |

- For the TF-IDF model, 0.50 catches three quarters of the out-of-scope notes while flagging one in five normal notes, and half of those flags are on notes the model actually got wrong. 0.60 catches more, but flags a third of normal notes, which starts to make the badge noise. It missed the three notes with a time or day listed above, the same "time → Study" bias as its mistake 1.

## What I would improve next

- A harder, larger validation set written by someone else: at 1.000, validation can no longer tell better models apart, and the retraining gate can only see harm that causes mistakes on it.
- Adding "Other" examples as a 5th class (with a held-out split) would likely detect out-of-scope notes such as "Charge the power bank tonight" better than a probability threshold.
- ~~Fix the time bias~~ and ~~sentence embeddings for search~~: done (vector classifier; semantic search in Version 3).
- A larger search test set written by someone other than me, and a held-out set for choosing the cut-offs.

## Limitations

- The dataset is small and synthetic. 50 validation notes means one note = 2 percentage points of accuracy. 1.000 on validation and 0.958 on 24 hard notes do not mean real users' notes will all be right; they are short, clean sentences in one author's style.
- The hard notes were written by me after the model was chosen, but I knew how the old model failed, so they are not a neutral sample either.
- Much of the vector model's ability comes from the pre-trained embedding model, which the project downloads rather than trains. The part trained on `train.csv` is the logistic regression on top.
- The uncertainty threshold and the search cut-off were both chosen on the data they are reported on, so those numbers are optimistic.
- The TF-IDF fallback (used only when the embedding model cannot be loaded) knows only words seen in 156 short notes, and is the 0.88 model described above.
