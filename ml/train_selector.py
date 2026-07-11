#!/usr/bin/env python3
"""Train the moment-selector on YOUR ratings — with a hard honesty gate.

Joins ml/labels.jsonl (your keep/kill judgments) with each day's
candidates.jsonl (the features at selection time), trains a logistic
regression, and validates with LEAVE-ONE-DAY-OUT — the model never sees the
day it's tested on, so the score means something.

The model file (ml/selector_model.json) is ONLY written if the model beats
the heuristic's AUC on held-out days. If it can't beat the heuristic, the
heuristic stays — same rule as the trading desk: no deploy without receipts.

Refuses to train below 300 labels. Small-N models flatter themselves.
"""
import json
import sys
import time
import tomllib
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from steps.select import FEATURE_ORDER  # single source of truth for features

LABELS = ROOT / "ml" / "labels.jsonl"
MODEL = ROOT / "ml" / "selector_model.json"
GATE = 300


def outbox_dir() -> Path:
    for name in ("config.toml", "config.example.toml"):
        p = ROOT / name
        if p.exists():
            with open(p, "rb") as f:
                return Path(tomllib.load(f)["folders"]["outbox"]).expanduser()
    sys.exit("no config found")


def load_joined() -> list[dict]:
    if not LABELS.exists():
        sys.exit("no labels yet — rate some days first: python3 ml/feedback.py rate <day>")
    labels = [json.loads(l) for l in LABELS.read_text().splitlines() if l.strip()]
    cands = {}
    for day in {l["day"] for l in labels}:
        p = outbox_dir() / day / "candidates.jsonl"
        if not p.exists():
            continue
        for c in (json.loads(x) for x in p.read_text().splitlines() if x.strip()):
            cands[(day, c["file"], round(c["start"], 1))] = c
    rows = []
    for l in labels:
        c = None
        for dstart in (0.0, 0.1, -0.1, 0.2, -0.2, 0.5, -0.5):
            c = cands.get((l["day"], l["file"], round(l["start"] + dstart, 1)))
            if c:
                break
        if c:
            rows.append({**c, "keep": l["keep"], "day": l["day"]})
    return rows


def main() -> None:
    rows = load_joined()
    n = len(rows)
    if n < GATE:
        sys.exit(f"REFUSING to train: {n} joined labels < {GATE} gate. Keep rating — "
                 f"small-N models flatter themselves (see KILL_LIST: h2-melt).")
    days = sorted({r["day"] for r in rows})
    if len(days) < 3:
        sys.exit(f"need labels from >=3 different days for leave-one-day-out (have {len(days)})")

    X = np.array([[r[f] for f in FEATURE_ORDER] for r in rows])
    y = np.array([r["keep"] for r in rows])
    h = np.array([r["heuristic_score"] for r in rows])
    day_arr = np.array([r["day"] for r in rows])

    aucs_m, aucs_h = [], []
    for d in days:
        tr, te = day_arr != d, day_arr == d
        if len(set(y[te])) < 2:
            continue
        clf = LogisticRegression(max_iter=1000).fit(X[tr], y[tr])
        aucs_m.append(roc_auc_score(y[te], clf.predict_proba(X[te])[:, 1]))
        aucs_h.append(roc_auc_score(y[te], h[te]))
    if not aucs_m:
        sys.exit("no evaluable held-out days (labels too one-sided per day)")

    auc_m, auc_h = float(np.mean(aucs_m)), float(np.mean(aucs_h))
    print(f"labels={n} days={len(days)}  model AUC={auc_m:.3f}  heuristic AUC={auc_h:.3f}  (leave-one-day-out)")

    if auc_m <= auc_h:
        print("model does NOT beat the heuristic — not deploying. The heuristic stays.")
        if MODEL.exists():
            print(f"(existing model at {MODEL} left untouched)")
        return

    clf = LogisticRegression(max_iter=1000).fit(X, y)
    MODEL.write_text(json.dumps({
        "features": FEATURE_ORDER,
        "weights": clf.coef_[0].tolist(),
        "bias": float(clf.intercept_[0]),
        "trained_n": n, "days": len(days),
        "auc_model_lodo": round(auc_m, 4), "auc_heuristic_lodo": round(auc_h, 4),
        "trained_at": time.strftime("%Y-%m-%d %H:%M"),
    }, indent=2))
    print(f"DEPLOYED: {MODEL.name} — select.py now ranks with the learned model "
          f"({auc_m:.3f} vs {auc_h:.3f} held-out).")


if __name__ == "__main__":
    main()
