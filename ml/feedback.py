#!/usr/bin/env python3
"""Rate the pipeline's picks — this is how it learns your taste.

    python3 ml/feedback.py rate <day-folder-in-outbox>     # interactive keep/kill per short
    python3 ml/feedback.py perf <day> <short-N> --views 12400 --likes 89   # after posting
    python3 ml/feedback.py status                          # labels collected vs training gate

Labels land in ml/labels.jsonl. The selector only ever retrains from here —
your judgment (and later, real post performance) is the ground truth.
"""
import argparse
import json
import sys
import time
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LABELS = ROOT / "ml" / "labels.jsonl"
TRAIN_GATE = 300  # minimum labeled candidates before train_selector.py will run


def outbox_dir() -> Path:
    for name in ("config.toml", "config.example.toml"):
        p = ROOT / name
        if p.exists():
            with open(p, "rb") as f:
                return Path(tomllib.load(f)["folders"]["outbox"]).expanduser()
    sys.exit("no config found")


def load_candidates(day: str) -> list[dict]:
    p = outbox_dir() / day / "candidates.jsonl"
    if not p.exists():
        sys.exit(f"no candidates.jsonl in {p.parent} — run the pipeline on this day first")
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]


def append_label(row: dict) -> None:
    LABELS.parent.mkdir(exist_ok=True)
    with open(LABELS, "a") as f:
        f.write(json.dumps(row) + "\n")


def cmd_rate(day: str) -> None:
    plan = json.loads((outbox_dir() / day / "plan.json").read_text())
    shorts = plan.get("shorts", [])
    if not shorts:
        sys.exit("no shorts in this day's plan")
    print(f"Rating {len(shorts)} shorts from {day}. y = keep, n = kill, s = skip.\n")
    n_labeled = 0
    for i, sh in enumerate(shorts, 1):
        print(f"  short-{i}: \"{sh['hook_text']}\"  ({sh['file'].split('/')[-1]} @{sh['start']:.0f}s)")
        ans = input("  keep? [y/n/s] ").strip().lower()
        if ans not in ("y", "n"):
            continue
        append_label({"day": day, "file": sh["file"].split("/")[-1],
                      "start": round(sh["start"], 1), "keep": 1 if ans == "y" else 0,
                      "source": "human_rating", "ts": time.strftime("%Y-%m-%d %H:%M")})
        n_labeled += 1
    # implicit negatives: unselected candidates the human never saw stay unlabeled —
    # only explicit judgments enter the training set. No fabricated labels.
    print(f"\n{n_labeled} labels saved. ", end="")
    cmd_status()


def cmd_perf(day: str, short: str, views: int, likes: int) -> None:
    plan = json.loads((outbox_dir() / day / "plan.json").read_text())
    idx = int(short.replace("short-", "")) - 1
    sh = plan["shorts"][idx]
    append_label({"day": day, "file": sh["file"].split("/")[-1],
                  "start": round(sh["start"], 1), "keep": 1,
                  "views": views, "likes": likes, "source": "post_performance",
                  "ts": time.strftime("%Y-%m-%d %H:%M")})
    print(f"logged: {short} of {day} — {views} views / {likes} likes")


def cmd_status() -> None:
    n = len(LABELS.read_text().splitlines()) if LABELS.exists() else 0
    print(f"labels: {n} / {TRAIN_GATE} needed before training unlocks "
          f"({'READY — run ml/train_selector.py' if n >= TRAIN_GATE else 'keep rating'})")


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("rate"); r.add_argument("day")
    pf = sub.add_parser("perf"); pf.add_argument("day"); pf.add_argument("short")
    pf.add_argument("--views", type=int, required=True); pf.add_argument("--likes", type=int, default=0)
    sub.add_parser("status")
    a = ap.parse_args()
    if a.cmd == "rate": cmd_rate(a.day)
    elif a.cmd == "perf": cmd_perf(a.day, a.short, a.views, a.likes)
    else: cmd_status()
