# RESULTS

All numbers below are printed by the commands shown, and are deterministic (fixed seed, no randomness in the final model). They were last re-run on 11 Dec 2026.

## Dataset and training

- Training rows: 156 (`data/train.csv`)
- Validation rows: 50 (`data/validation.csv`), used **only** for the final measurement, never for choosing the model
- Command that reproduces these numbers: `python train.py`
- Baselines: (1) always predict the most frequent label; (2) keyword rules, with keywords taken only from the "Includes" column of `CATEGORY_GUIDE.md`
- Trained model: scikit-learn pipeline: TF-IDF word 1–2-grams (English stop words removed) **+** TF-IDF character 2–5-grams → `LogisticRegression(C=10)`. Light preprocessing: lowercase, `₹` → "rupees", times/dates/numbers → placeholder tokens (`smart_notes/classifier.py`).
- Versions: Python 3.11.9, scikit-learn 1.9.1, numpy 2.4.6, pandas 3.0.6; `random_state=42`

### An important property of the data

`train.csv` is built from **48 sentence templates**, each filled with different subjects, cities, items or days ("Book a hotel in **Chennai** for **Sunday**" / "Book a hotel in **Mumbai** for **Saturday**"). **None of the 50 validation notes uses a training template** (`train.py` checks this). So validation measures how well the model handles *new wording*, not new cities.

This makes ordinary cross-validation misleading: it puts near-copies of a sentence in both the training and the test fold. For the first model, ordinary 5-fold CV gave **0.960** macro-F1 while validation gave **0.666**. I therefore used **template-grouped CV** (`GroupKFold`: every template is in exactly one fold; `template_key()` in `smart_notes/data.py`) to choose between models. It estimated 0.565 for the first model, much closer to the truth.

## Metrics (validation dataset only)

| Approach | Accuracy | Macro-F1 |
| --- | ---: | ---: |
| Baseline: majority label (Study) | 0.300 | 0.115 |
| Baseline: keyword rules | 0.560 | 0.529 |
| First model: word TF-IDF + LogReg | 0.640 | 0.666 |
| **Final model: word (no stop words) + char TF-IDF + LogReg** | **0.880** | **0.876** |

The same 0.880 / 0.876 is reproduced through the running API with `python evaluate_api.py`.

Per category (final model):

| | precision | recall | F1 | n |
|---|---:|---:|---:|---:|
| Study | 0.833 | 1.000 | 0.909 | 15 |
| Money | 1.000 | 1.000 | 1.000 | 11 |
| Travel | 0.889 | 0.615 | 0.727 | 13 |
| Shopping | 0.833 | 0.909 | 0.870 | 11 |

Confusion matrix (rows = true, columns = predicted: Study, Money, Travel, Shopping): Study `[15 0 0 0]`, Money `[0 11 0 0]`, Travel `[3 0 8 2]`, Shopping `[0 0 1 10]`. **Travel is the weak category**: 5 of the 6 mistakes are Travel notes.

## Error analysis (final model, all 3 distinct mistakes)

The final model makes 6 wrong predictions, which come from 3 distinct templates. `python train.py` prints the evidence below for each one.

| Note | Expected | Predicted (confidence) | Reason (with evidence) |
| --- | --- | --- | --- |
| I must reach the railway station by 10 AM. (×3: 10 AM / 2 PM / 8 AM) | Travel | Study (0.57) | The time feature. Strongest feature pushing Study over Travel: `word__timetoken` **+0.274**. In training, times appear mostly in Study notes ("Attend the Python tutorial at 8 AM", "exam starts at 6 PM"). "railway" never appears in training; "station" appears once. |
| Our return journey from Jaipur is on Wednesday/Friday. (×2) | Travel | Shopping (0.36) | The word "return". `word__return` **+0.529**, by far the largest push. In training "return" occurs only in Shopping ("Return the damaged backpack to the store"). "journey" never appears in training. The note means a *return trip*, a different sense of the same word. |
| Put snacks and cleaning items in the cart. | Shopping | Travel (0.32) | No known content words. "snacks", "cleaning", "items", "cart" never occur in training, so only weak character pieces decide (`char__ ca` +0.059 from "**ca**b"/"**ca**rry", `char__in ` +0.063). The 3 most similar training notes have similarity only 0.14. The model is guessing, and it does flag this note as uncertain (0.32 < 0.50). |

**Evidence method:** for a wrong prediction, each feature's push is `feature value × (coef[predicted] − coef[true])` of the logistic regression (`explain()` in `train.py`). We also list the most cosine-similar training notes. For example, the nearest training notes to the railway note are only 0.32 similar ("Find directions from the station to our hotel"), which confirms that it is new wording.

Mistakes of the **first model**, which the fix removed: 15 of its 18 errors were predicted **Travel**, for notes such as "I need to study mathematics for next week" and "Check the credit card balance on Sunday". Evidence (same `explain()` method): for the study note, the features pushing Travel over Study were `word__to` **+1.81** and `word__for` +0.69, and nothing else. The word "study" never appears in `train.csv`, and "to" is frequent in Travel templates ("Arrange a cab **to** the airport", "Plan the route **to** Mumbai"). For the credit-card note it was `check the` (+0.42) from "Check the train departure time". So with word features only, filler words that the templates happen to use decide unknown notes.

## What I tried to fix, and whether it worked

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

**Result:** validation macro-F1 went from **0.666 → 0.876**, accuracy from 0.64 → 0.88. Stop-word removal was the bigger effect. The fix did **not** solve the "time → Study" problem (mistake 1), which also causes 3 missed out-of-scope notes (below).

## Search evaluation

- Query file: `data/search_queries.json` (15 queries over the 12 starter notes); `data/search_no_match_queries.json` (5 queries that should match nothing)
- Command: `python evaluate_search.py`
- **6 of the 15 queries share no content words** with their expected note (checked by the script, ignoring stop words), e.g. `money transfer` → N006, `groceries` → N012, `refund broken earphones` → N008, `housing payment` → N010.
- Queries were written before any search approach was evaluated.

| Search approach | Hit rate @3 | Hit @1 | MRR@3 | Hit@3 on the 6 no-overlap queries | No-match queries that return results |
| --- | ---: | ---: | ---: | ---: | ---: |
| Keyword baseline (content-word overlap) | 0.60 | 0.60 | 0.60 | 0.00 | 0/5 |
| TF-IDF (words + char 3–5-grams), cosine | 0.67 | 0.67 | 0.67 | 0.17 | 1/5 |
| **Hybrid: TF-IDF + category bonus from the trained classifier** (used in app) | **1.00** | **0.87** | **0.93** | **1.00** | 2/5 |
| *Control: category bonus only* | *0.87* | *0.40* | *0.60* | *0.83* | *1/5* |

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

| Setting (threshold) | Out-of-scope notes flagged | Validation notes flagged | Wrong validation predictions flagged |
| --- | ---: | ---: | ---: |
| 0.40 | 58% (7/12) | 10% (5/50) | 3/6 |
| **0.50 (chosen)** | **75% (9/12)** | **20% (10/50)** | **3/6** |
| 0.60 | 92% (11/12) | 32% (16/50) | 6/6 |
| 0.70 | 92% (11/12) | 46% (23/50) | 6/6 |

(Rows for 0.35, 0.45 and 0.55 are also printed by the script.)

- **Why 0.50:** it catches three quarters of the out-of-scope notes while flagging one in five normal notes, and half of those flags are on notes the model actually got wrong. 0.60 catches more, but flags a third of normal notes, which starts to make the badge noise. With 4 classes the lowest possible top probability is 0.25, so 0.50 reads as "the model is not even 50% sure".
- **Missed at 0.50:** "Doctor's appointment on Tuesday at 4 PM" (Study, 0.72), "Feed the cat before 8 AM" (Study, 0.59), "Take the trash out on Thursday night" (Study, 0.52). All three contain a time or day, the same "time → Study" bias as mistake 1.

## What I would improve next

- Fix the time bias: drop the `timetoken` / weekday features or down-weight them, and check with grouped CV whether that loses anything.
- More varied training data (different phrasings per category), since the biggest problem is unseen wording. Adding "Other" examples as a 5th class (with a held-out split) would likely detect out-of-scope notes better than a probability threshold.
- For search: sentence embeddings (e.g. `all-MiniLM-L6-v2`) would handle "where am I staying" → hotel; I would compare them on the same query set, using hit@1, not only hit@3.
- A larger search test set written by someone other than me, and a held-out set for choosing the 0.20 cut-off.

## Limitations

- The dataset is small and synthetic. 50 validation notes means one note = 2 percentage points of accuracy, and 6 mistakes come from only 3 templates. The real uncertainty around 0.88 is large (the grouped-CV spread across folds is ±0.15).
- The validation score is a *fair* estimate for new wording (no template overlap), which I trust more than the 0.96 ordinary CV. But it is still 50 notes made by the same author style.
- The uncertainty threshold and the search cut-off were both chosen on the data they are reported on, so those numbers are optimistic.
- The model knows only words seen in 156 short notes; everyday phrasing outside that vocabulary is mostly guessed, which is exactly why the uncertain flag matters.
