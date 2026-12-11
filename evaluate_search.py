"""Measure search quality on the 12 starter notes.

    python evaluate_search.py

hit@3  share of queries in data/search_queries.json with at least one expected
       note in the top 3 results (the required metric)
hit@1  share of queries whose first result is an expected note (stricter)
MRR@3  mean of 1/rank of the first expected note in the top 3 (0 if absent)
no-match  how many queries in data/search_no_match_queries.json, which match
       no note, wrongly return results

"category" is a control, not a real search: it ranks notes only by the
classifier's probability for the query's category. It shows how much of the
hybrid score comes from the category bonus alone.
"""
from __future__ import annotations

import json
import sys

from smart_notes.classifier import ROOT, NoteClassifier
from smart_notes.data import load_starter_notes
from smart_notes.search import APPROACHES, content_words, search
from smart_notes.store import NoteStore

EVALUATED = APPROACHES + ["category"]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    model = NoteClassifier.load()
    # Notes carry their predicted category, exactly as the app stores them.
    notes = [NoteStore._make_note(s["id"], s["text"], model, "starter") for s in load_starter_notes()]
    by_id = {n["id"]: n for n in notes}
    queries = json.loads((ROOT / "data" / "search_queries.json").read_text(encoding="utf-8"))
    no_match = json.loads((ROOT / "data" / "search_no_match_queries.json").read_text(encoding="utf-8"))

    def no_overlap(q):
        qw = set(content_words(q["query"]))
        return all(not qw & set(content_words(by_id[e]["text"])) for e in q["expected"])

    disjoint = [no_overlap(q) for q in queries]
    print(f"{len(queries)} queries, {sum(disjoint)} share no content words with their expected notes\n")

    ranks = {}  # approach -> list of rank (1-3) of first expected note, or None
    print(f" {'query':26} {'expected':15}" + "".join(f"{a:>20}" for a in APPROACHES))
    for q, dis in zip(queries, disjoint):
        cells = []
        for a in EVALUATED:
            ids = [r["id"] for r in search(q["query"], notes, model, a, top_k=3)]
            rank = next((i + 1 for i, x in enumerate(ids) if x in q["expected"]), None)
            ranks.setdefault(a, []).append(rank)
            if a in APPROACHES:
                cells.append(("ok " if rank else "-- ") + (",".join(ids) or "(none)"))
        print(f"{'*' if dis else ' '}{q['query'][:26]:26} {','.join(q['expected'])[:15]:15}"
              + "".join(f"{c:>20}" for c in cells))
    print("* = shares no content words with its expected note(s)\n")

    print("(category* = control: ranks by predicted query category only)")
    print(f"{'approach':10}{'hit@3':>7}{'hit@1':>7}{'MRR@3':>7}{'hit@3 no-overlap':>18}{'no-match returning results':>28}")
    for a in EVALUATED:
        r = ranks[a]
        hit3 = sum(x is not None for x in r) / len(r)
        hit1 = sum(x == 1 for x in r) / len(r)
        mrr = sum(1 / x for x in r if x) / len(r)
        dis_hits = [x is not None for x, d in zip(r, disjoint) if d]
        fp = [q for q in no_match if search(q, notes, model, a, top_k=3)]
        name = a + ("*" if a not in APPROACHES else "")
        print(f"{name:10}{hit3:>7.2f}{hit1:>7.2f}{mrr:>7.2f}{sum(dis_hits) / len(dis_hits):>18.2f}"
              f"{len(fp):>22}/{len(no_match)}  {fp if fp else ''}")


if __name__ == "__main__":
    main()
