"""Measure search quality on the 12 starter notes.

    python evaluate_search.py              # test queries (the reported numbers)
    python evaluate_search.py --set dev    # development queries (used to choose
                                           # the embedding model and its cut-offs)

hit@3  share of queries with at least one expected note in the top 3 results
       (the required metric)
hit@1  share of queries whose first result is an expected note (stricter)
MRR@3  mean of 1/rank of the first expected note in the top 3 (0 if absent)
no-match  how many of the queries that match no note wrongly return results

Query sets (data/):
  test  search_queries.json + search_no_match_queries.json  (written in Version 1)
  dev   search_dev_queries.json + search_dev_no_match.json  (Version 3; paraphrases
        that share no words with their notes, e.g. "travelling", "landlord")
Choosing the model and cut-offs on dev keeps the test numbers honest.

"category" is a control, not a real search: it ranks notes only by the
classifier's probability for the query's category. It shows how much of the
hybrid score comes from the category bonus alone.
"""
from __future__ import annotations

import argparse
import json
import sys

import numpy as np

from smart_notes.classifier import ROOT, NoteClassifier
from smart_notes.data import load_starter_notes
from smart_notes.embeddings import try_load
from smart_notes.search import APPROACHES, MIN_SCORE, RELATED_SCORE, content_words, search, semantic_scores
from smart_notes.store import make_note

SETS = {"test": ("search_queries.json", "search_no_match_queries.json"),
        "dev": ("search_dev_queries.json", "search_dev_no_match.json")}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--set", choices=SETS, default="test")
    split = ap.parse_args().set

    model = NoteClassifier.load()
    embedder = try_load()
    approaches = [a for a in APPROACHES if a != "semantic" or embedder]
    evaluated = approaches + ["category"]
    # Notes carry their predicted category, exactly as the app stores them.
    notes = [make_note(s["id"], s["text"], model, "starter") for s in load_starter_notes()]
    by_id = {n["id"]: n for n in notes}
    queries = json.loads((ROOT / "data" / SETS[split][0]).read_text(encoding="utf-8"))
    no_match = json.loads((ROOT / "data" / SETS[split][1]).read_text(encoding="utf-8"))

    def run(q, a, **kw):
        return search(q, notes, model, a, top_k=3, embedder=embedder, **kw)

    def no_overlap(q):
        qw = set(content_words(q["query"]))
        return all(not qw & set(content_words(by_id[e]["text"])) for e in q["expected"])

    disjoint = [no_overlap(q) for q in queries]
    print(f"[{split} set] {len(queries)} queries, {sum(disjoint)} share no content words "
          f"with their expected notes; {len(no_match)} no-match queries\n")

    ranks = {}  # approach -> list of rank (1-3) of first expected note, or None
    print(f" {'query':26} {'expected':15}" + "".join(f"{a:>19}" for a in approaches))
    for q, dis in zip(queries, disjoint):
        cells = []
        for a in evaluated:
            ids = [r["id"] for r in run(q["query"], a)]
            rank = next((i + 1 for i, x in enumerate(ids) if x in q["expected"]), None)
            ranks.setdefault(a, []).append(rank)
            if a in approaches:
                cells.append(("ok " if rank else "-- ") + (",".join(ids) or "(none)"))
        print(f"{'*' if dis else ' '}{q['query'][:26]:26} {','.join(q['expected'])[:15]:15}"
              + "".join(f"{c:>19}" for c in cells))
    print("* = shares no content words with its expected note(s)\n")

    print("(category* = control: ranks by predicted query category only)")
    print(f"{'approach':10}{'hit@3':>7}{'hit@1':>7}{'MRR@3':>7}{'hit@3 no-overlap':>18}{'no-match returning results':>28}")
    for a in evaluated:
        r = ranks[a]
        hit3 = sum(x is not None for x in r) / len(r)
        hit1 = sum(x == 1 for x in r) / len(r)
        mrr = sum(1 / x for x in r if x) / len(r)
        dis_hits = [x is not None for x, d in zip(r, disjoint) if d]
        no_overlap_rate = f"{sum(dis_hits) / len(dis_hits):.2f}" if dis_hits else "-"
        fp = [q for q in no_match if run(q, a)]
        name = a + ("*" if a not in approaches else "")
        print(f"{name:10}{hit3:>7.2f}{hit1:>7.2f}{mrr:>7.2f}{no_overlap_rate:>18}"
              f"{len(fp):>22}/{len(no_match)}  {fp if fp else ''}")

    if embedder is None:
        print("\n(semantic search skipped: embedding model not available)")
        return

    # Semantic search shows weaker results separately as "Possibly related".
    found = sum(any(r["id"] in q["expected"] for r in run(q["query"], "semantic", include_related=True))
                for q in queries)
    weak_fp = [q for q in no_match if run(q, "semantic", include_related=True)]
    print(f"\nsemantic incl. 'Possibly related' (score > {RELATED_SCORE}): expected note shown for "
          f"{found}/{len(queries)} queries; {len(weak_fp)}/{len(no_match)} no-match queries show something")

    # Trade-off: the cut-off between "match" and "nothing".
    vecs = embedder.encode_many_cached(tuple(n["text"] for n in notes))
    q_scores = [semantic_scores(q["query"], notes, embedder, vecs) for q in queries]
    n_best = [semantic_scores(q, notes, embedder, vecs).max() for q in no_match]
    print(f"\nsemantic cut-off trade-off ({split} set; the app uses {MIN_SCORE['semantic']})")
    print(f"{'cut-off':>8}{'hit@3':>8}{'no-match returning results':>29}")
    for th in [0.20, 0.25, 0.30, 0.35, 0.40]:
        hits = 0
        for s, q in zip(q_scores, queries):
            top = [notes[i]["id"] for i in np.argsort(-s, kind="stable")[:3] if s[i] > th]
            hits += any(x in q["expected"] for x in top)
        fp = sum(b > th for b in n_best)
        mark = "  <- used" if abs(th - MIN_SCORE["semantic"]) < 1e-9 else ""
        print(f"{th:>8.2f}{hits / len(queries):>8.2f}{fp:>23}/{len(no_match)}{mark}")


if __name__ == "__main__":
    main()
