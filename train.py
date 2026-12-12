"""Train and evaluate the note classifier.

    python train.py

1. Evaluates two baselines (majority label, keyword rules) on validation.
2. Compares model variants (five TF-IDF variants and the sentence-embedding
   variant) with template-grouped 5-fold CV on train.csv only, and picks the
   best one (validation labels are never used for this choice). The best TF-IDF
   variant is kept as the fallback for machines without the embedding model.
3. Fits the chosen variant and the fallback on all of train.csv and reports
   validation metrics for the first model ("word"), the fallback and the final
   model.
4. Error analysis: every distinct mistake on validation, on the extra hard notes
   (data/hard_notes.csv) and on the out-of-scope notes, with evidence: feature
   contributions for TF-IDF, the most similar training notes for both.
5. Saves models/classifier.joblib (used by the app and /classify),
   models/classifier_tfidf.joblib (the fallback) and reports/metrics.json.
"""
from __future__ import annotations

import json
import sys

import numpy as np
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.model_selection import GroupKFold, StratifiedKFold, cross_val_score

from smart_notes.classifier import (DEFAULT_THRESHOLD, FALLBACK_PATH, LABELS, MODEL_PATH, ROOT, SEED,
                                    TFIDF_VARIANTS, VARIANTS, NoteClassifier, build_pipeline)
from smart_notes.data import (KeywordBaseline, MajorityBaseline, load_hard_notes, load_out_of_scope,
                              load_train, load_validation, template_key)
from smart_notes.embeddings import try_load

FIRST_MODEL = "word"


def scores(y_true, y_pred) -> dict:
    return {"accuracy": round(accuracy_score(y_true, y_pred), 4),
            "macro_f1": round(f1_score(y_true, y_pred, average="macro"), 4)}


def nearest_training_notes(pipeline, text: str, train_texts, train_labels, k: int = 3) -> list[str]:
    """The k training notes most similar to `text`, in the model's own feature space
    (TF-IDF vectors, or sentence vectors for the embedding model)."""
    features = pipeline.named_steps["features"]
    sims = cosine_similarity(features.transform([text]), features.transform(train_texts))[0]
    return [f"      {sims[i]:.2f}  [{train_labels[i]}] {train_texts[i]}" for i in np.argsort(sims)[::-1][:k]]


def explain(pipeline, variant: str, text: str, true: str, pred: str, train_texts, train_labels, k: int = 6) -> str:
    """Evidence for one mistake. TF-IDF: which features pushed `pred` over `true`.
    Both: the most similar training notes."""
    lines = []
    if variant != "embeddings":
        features = pipeline.named_steps["features"]
        clf = pipeline.named_steps["clf"]
        names = features.get_feature_names_out()
        classes = list(clf.classes_)
        diff = clf.coef_[classes.index(pred)] - clf.coef_[classes.index(true)]
        contrib = features.transform([text]).toarray()[0] * diff
        lines.append(f"    features pushing {pred} over {true}:")
        lines += [f"      {names[i]!r:28} {contrib[i]:+.3f}" for i in np.argsort(contrib)[::-1][:k] if contrib[i] > 0]
    lines.append("    most similar training notes:")
    lines += nearest_training_notes(pipeline, text, train_texts, train_labels)
    return "\n".join(lines)


def mistakes(model: NoteClassifier, texts, labels, Xtr, ytr, title: str) -> list[dict]:
    """Print every distinct wrong prediction (one per sentence template) with evidence."""
    print(f"\n== {title} ==")
    probs = model.predict_proba(texts)
    seen, wrong = set(), []
    for text, true, p in zip(texts, labels, probs):
        pred = LABELS[int(np.argmax(p))]
        if pred == true:
            continue
        wrong.append({"text": text, "true": true, "pred": pred, "confidence": round(float(p.max()), 2),
                      "uncertain": bool(p.max() < model.threshold)})
        if template_key(text) in seen:
            continue
        seen.add(template_key(text))
        flag = "  (flagged uncertain)" if p.max() < model.threshold else ""
        print(f"\n  {text!r}\n    true={true} predicted={pred} confidence={p.max():.2f}{flag}")
        print(explain(model.pipeline, model.variant, text, true, pred, Xtr, ytr))
    print(f"\n  {len(wrong)} wrong notes, {len(seen)} distinct templates")
    return wrong


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # notes contain "₹"; the Windows console default (cp1252) cannot print it
    train, val, hard = load_train(), load_validation(), load_hard_notes()
    Xtr, ytr = train["text"].tolist(), train["category"].tolist()
    Xva, yva = val["text"].tolist(), val["category"].tolist()
    Xhd, yhd = hard["text"].tolist(), hard["category"].tolist()
    oos = load_out_of_scope()
    groups = [template_key(t) for t in Xtr]
    print(f"train: {len(Xtr)} rows, {len(set(groups))} sentence templates | validation: {len(Xva)} rows")
    print(f"validation templates also present in train: "
          f"{sum(template_key(t) in set(groups) for t in Xva)}/{len(Xva)}\n")
    report = {"train_rows": len(Xtr), "validation_rows": len(Xva), "hard_notes_rows": len(Xhd), "seed": SEED}

    variants = VARIANTS
    if try_load() is None:
        variants = TFIDF_VARIANTS
        print("!! The sentence-embedding model is not available: comparing TF-IDF variants only.\n")

    # 1. Baselines
    print("== Baselines (validation) ==")
    for name, model in [("majority", MajorityBaseline()), ("keyword rules", KeywordBaseline())]:
        s = scores(yva, model.fit(Xtr, ytr).predict(Xva))
        report[f"baseline_{name}"] = s
        print(f"  {name:14} accuracy={s['accuracy']:.3f}  macro-F1={s['macro_f1']:.3f}")

    # 2. Model selection on train only
    print("\n== Model selection: macro-F1, 5-fold CV on train.csv ==")
    plain = cross_val_score(build_pipeline(FIRST_MODEL), Xtr, ytr, scoring="f1_macro",
                            cv=StratifiedKFold(5, shuffle=True, random_state=SEED)).mean()
    print(f"  ordinary stratified CV, '{FIRST_MODEL}': {plain:.3f}   <- optimistic: same templates in both folds")
    cv = {}
    for v in variants:
        s = cross_val_score(build_pipeline(v), Xtr, ytr, groups=groups, cv=GroupKFold(5), scoring="f1_macro")
        cv[v] = round(float(s.mean()), 4)
        print(f"  template-grouped CV, {v:15} {s.mean():.3f} (+/- {s.std():.3f})")
    chosen = max(cv, key=cv.get)
    fallback = max(TFIDF_VARIANTS, key=cv.get)
    print(f"  -> chosen variant: {chosen}   (TF-IDF fallback: {fallback})")
    report.update(cv_ordinary_first_model=round(float(plain), 4), cv_grouped=cv,
                  chosen_variant=chosen, fallback_variant=fallback)

    # 3. Validation results (and the extra hard notes)
    print("\n== Validation (50 notes) and hard notes (24 notes) ==")
    models = {"first_model": NoteClassifier(build_pipeline(FIRST_MODEL).fit(Xtr, ytr), DEFAULT_THRESHOLD, FIRST_MODEL),
              "fallback_model": NoteClassifier(build_pipeline(fallback).fit(Xtr, ytr), DEFAULT_THRESHOLD, fallback),
              "final_model": NoteClassifier(build_pipeline(chosen).fit(Xtr, ytr), DEFAULT_THRESHOLD, chosen)}
    for key, m in models.items():
        val_probs, hard_probs, oos_probs = m.predict_proba(Xva), m.predict_proba(Xhd), m.predict_proba(oos)
        val_pred = [LABELS[i] for i in val_probs.argmax(1)]
        report[key] = {"variant": m.variant, **scores(yva, val_pred),
                       "hard_notes": scores(yhd, [LABELS[i] for i in hard_probs.argmax(1)]),
                       "validation_flagged_uncertain": int((val_probs.max(1) < m.threshold).sum()),
                       "out_of_scope_flagged_uncertain": int((oos_probs.max(1) < m.threshold).sum())}
        r = report[key]
        print(f"  {key:15} {m.variant:15} validation accuracy={r['accuracy']:.3f} macro-F1={r['macro_f1']:.3f} | "
              f"hard notes accuracy={r['hard_notes']['accuracy']:.3f} | uncertain: "
              f"{r['validation_flagged_uncertain']}/{len(Xva)} validation, "
              f"{r['out_of_scope_flagged_uncertain']}/{len(oos)} out-of-scope")

    final = models["final_model"]
    pred = [LABELS[i] for i in final.predict_proba(Xva).argmax(1)]
    print(f"\nFinal model ({chosen}) on validation:")
    print(classification_report(yva, pred, labels=LABELS, digits=3, zero_division=0))
    print("confusion matrix (rows = true, columns = predicted):", LABELS)
    for label, row in zip(LABELS, confusion_matrix(yva, pred, labels=LABELS)):
        print(f"  {label:9} {row}")

    # 4. Error analysis
    report["validation_mistakes"] = mistakes(final, Xva, yva, Xtr, ytr, f"Mistakes on validation: final model ({chosen})")
    report["hard_notes_mistakes"] = mistakes(final, Xhd, yhd, Xtr, ytr, f"Mistakes on the hard notes: final model ({chosen})")
    print(f"\n== Out-of-scope notes NOT flagged uncertain: final model ({chosen}) ==")
    missed = []
    for text, p in zip(oos, final.predict_proba(oos)):
        if p.max() >= final.threshold:
            missed.append({"text": text, "pred": LABELS[int(np.argmax(p))], "confidence": round(float(p.max()), 2)})
            print(f"\n  {text!r}\n    predicted={missed[-1]['pred']} confidence={p.max():.2f} (threshold {final.threshold})")
            print("    most similar training notes:")
            print("\n".join(nearest_training_notes(final.pipeline, text, Xtr, ytr)))
    report["out_of_scope_not_flagged"] = missed
    if fallback != chosen:
        report["fallback_validation_mistakes"] = mistakes(
            models["fallback_model"], Xva, yva, Xtr, ytr, f"Mistakes on validation: TF-IDF fallback ({fallback})")

    # 5. Save
    final.save(MODEL_PATH)
    models["fallback_model"].save(FALLBACK_PATH)
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "metrics.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved model to models/classifier.joblib (variant={chosen}, uncertainty threshold={DEFAULT_THRESHOLD})")
    print(f"Saved TF-IDF fallback to models/classifier_tfidf.joblib (variant={fallback})")
    print("Saved metrics to reports/metrics.json")


if __name__ == "__main__":
    main()
