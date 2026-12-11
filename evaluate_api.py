"""Re-compute validation metrics through the running /classify endpoint.

    python evaluate_api.py --url http://localhost:8000/classify

Should print the same accuracy / macro-F1 as `python train.py` (final model)
and the same flag rates as `python evaluate_uncertainty.py` at the chosen
threshold, which shows the server uses the trained model.
"""
import argparse
import json
import sys
from urllib.request import Request, urlopen

from sklearn.metrics import accuracy_score, f1_score

from smart_notes.data import load_out_of_scope, load_validation


def classify(url: str, text: str) -> dict:
    req = Request(url, data=json.dumps({"text": text}).encode("utf-8"),
                  headers={"Content-Type": "application/json"}, method="POST")
    with urlopen(req, timeout=4) as r:
        return json.load(r)


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--url", default="http://localhost:8000/classify")
    url = p.parse_args().url
    val = load_validation()
    val_out = [classify(url, t) for t in val["text"]]
    oos_out = [classify(url, t) for t in load_out_of_scope()]
    pred = [o["category"] for o in val_out]
    print(f"validation via API: accuracy={accuracy_score(val['category'], pred):.3f}  "
          f"macro-F1={f1_score(val['category'], pred, average='macro'):.3f}")
    print(f"uncertain flags: out-of-scope {sum(o['uncertain'] for o in oos_out)}/{len(oos_out)}, "
          f"validation {sum(o['uncertain'] for o in val_out)}/{len(val_out)}")


if __name__ == "__main__":
    main()
