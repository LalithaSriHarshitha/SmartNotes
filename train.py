"""Train and evaluate the note classifier.

    python train.py

1. Evaluates two baselines (majority label, keyword rules) on validation.
2. Compares model variants with template-grouped 5-fold CV on train.csv only,
   and picks the best one (validation labels are never used for this choice).
3. Fits the chosen variant on all of train.csv, reports validation metrics for
   the first model ("word") and the chosen model, and explains each distinct
   mistake with feature contributions and the most similar training notes.
4. Saves models/classifier.joblib (used by the app and /classify) and
   reports/metrics.json.
"""
from __future__ import annotations

import json
import sys

import numpy as np
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.model_selection import GroupKFold, StratifiedKFold, cross_val_score

from smart_notes.classifier import DEFAULT_THRESHOLD, LABELS, ROOT, SEED, VARIANTS, NoteClassifier, build_pipeline
from smart_notes.data import KeywordBaseline, MajorityBaseline, load_train, load_validation, template_key

FIRST_MODEL = "word"


def scores(y_true, y_pred) -> dict:
    return {"accuracy": round(accuracy_score(y_true, y_pred), 4),
            "macro_f1": round(f1_score(y_true, y_pred, average="macro"), 4)}


def explain(pipeline, text: str, true: str, pred: str, train_texts, train_labels, X_train, k: int = 6) -> str:
    """Evidence for one mistake: which features pushed `pred` over `true`, and
    the most similar training notes."""
    features = pipeline.named_steps["features"]
    clf = pipeline.named_steps["clf"]
    names = features.get_feature_names_out()
    x = features.transform([text])
    classes = list(clf.classes_)
    diff = clf.coef_[classes.index(pred)] - clf.coef_[classes.index(true)]
    contrib = x.toarray()[0] * diff
    top = np.argsort(contrib)[::-1][:k]
    lines = [f"    features pushing {pred} over {true}:"]
    lines += [f"      {names[i]!r:28} {contrib[i]:+.3f}" for i in top if contrib[i] > 0]
    sims = cosine_similarity(x, X_train)[0]
    lines.append("    most similar training notes:")
    for i in np.argsort(sims)[::-1][:3]:
        lines.append(f"      {sims[i]:.2f}  [{train_labels[i]}] {train_texts[i]}")
    return "\n".join(lines)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")  # notes contain "₹"; the Windows console default (cp1252) cannot print it
    train, val = load_train(), load_validation()
    Xtr, ytr = train["text"].tolist(), train["category"].tolist()
    Xva, yva = val["text"].tolist(), val["category"].tolist()
    groups = [template_key(t) for t in Xtr]
    print(f"train: {len(Xtr)} rows, {len(set(groups))} sentence templates | validation: {len(Xva)} rows")
    print(f"validation templates also present in train: "
          f"{sum(template_key(t) in set(groups) for t in Xva)}/{len(Xva)}\n")
    report = {"train_rows": len(Xtr), "validation_rows": len(Xva), "seed": SEED}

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
    for v in VARIANTS:
        s = cross_val_score(build_pipeline(v), Xtr, ytr, groups=groups, cv=GroupKFold(5), scoring="f1_macro")
        cv[v] = round(float(s.mean()), 4)
        print(f"  template-grouped CV, {v:15} {s.mean():.3f} (+/- {s.std():.3f})")
    chosen = max(cv, key=cv.get)
    print(f"  -> chosen variant: {chosen}")
    report.update(cv_ordinary_first_model=round(float(plain), 4), cv_grouped=cv, chosen_variant=chosen)

    # 3. Validation results
    print("\n== Validation ==")
    first = build_pipeline(FIRST_MODEL).fit(Xtr, ytr)
    report["first_model"] = scores(yva, first.predict(Xva))
    final = build_pipeline(chosen).fit(Xtr, ytr)
    pred = final.predict(Xva)
    report["final_model"] = scores(yva, pred)
    for name, s in [(f"first model ({FIRST_MODEL})", report["first_model"]),
                    (f"final model ({chosen})", report["final_model"])]:
        print(f"  {name:30} accuracy={s['accuracy']:.3f}  macro-F1={s['macro_f1']:.3f}")
    print("\n" + classification_report(yva, pred, labels=LABELS, digits=3))
    print("confusion matrix (rows = true, columns = predicted):", LABELS)
    for label, row in zip(LABELS, confusion_matrix(yva, pred, labels=LABELS)):
        print(f"  {label:9} {row}")

    # 4. Error analysis: one entry per distinct template
    print("\n== Distinct mistakes on validation (final model) ==")
    X_train_feats = final.named_steps["features"].transform(Xtr)
    seen, mistakes = set(), []
    for text, true, p in zip(Xva, yva, pred):
        if true != p:
            mistakes.append({"text": text, "true": true, "pred": p})
            key = template_key(text)
            if key in seen:
                continue
            seen.add(key)
            conf = final.predict_proba([text])[0].max()
            print(f"\n  {text!r}\n    true={true} predicted={p} confidence={conf:.2f}")
            print(explain(final, text, true, p, Xtr, ytr, X_train_feats))
    print(f"\n  {len(mistakes)} wrong notes, {len(seen)} distinct templates")
    report["validation_mistakes"] = mistakes

    # 5. Save
    NoteClassifier(final, DEFAULT_THRESHOLD, chosen).save()
    (ROOT / "reports").mkdir(exist_ok=True)
    (ROOT / "reports" / "metrics.json").write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved model to models/classifier.joblib (variant={chosen}, uncertainty threshold={DEFAULT_THRESHOLD})")
    print("Saved metrics to reports/metrics.json")


if __name__ == "__main__":
    main()
