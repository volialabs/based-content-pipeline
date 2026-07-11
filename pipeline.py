#!/usr/bin/env python3
"""BASED Content Pipeline — raw day folder in, edited content out.

Usage:
    python3 pipeline.py <day-folder> [--out DIR] [--ai] [--model small] [--dry-run]

Reads config.toml (falls back to config.example.toml) for everything else.
Never posts anything. You are always the last step.
"""
import argparse
import json
import shutil
import sys
import time
import tomllib
from pathlib import Path

from steps import ingest, transcribe, select, edit, thumbnail, tweet

ROOT = Path(__file__).resolve().parent


def load_config() -> dict:
    for name in ("config.toml", "config.example.toml"):
        p = ROOT / name
        if p.exists():
            with open(p, "rb") as f:
                cfg = tomllib.load(f)
            cfg["_config_file"] = name
            return cfg
    sys.exit("no config.toml or config.example.toml found")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("day_folder", help="folder of raw footage (videos/audio/images, optional music/)")
    ap.add_argument("--out", help="output dir (default: <outbox>/<day-folder-name>)")
    ap.add_argument("--ai", action="store_true", help="punch up the tweet draft with local `claude` CLI")
    ap.add_argument("--model", help="override whisper model from config")
    ap.add_argument("--dry-run", action="store_true", help="plan the cuts, render nothing")
    args = ap.parse_args()

    cfg = load_config()
    day = Path(args.day_folder).expanduser().resolve()
    if not day.is_dir():
        sys.exit(f"not a folder: {day}")

    outbox = Path(args.out).expanduser() if args.out else (
        Path(cfg["folders"]["outbox"]).expanduser() / day.name)
    outbox.mkdir(parents=True, exist_ok=True)
    if args.model:
        cfg["transcribe"]["model"] = args.model

    report = {
        "day_folder": str(day), "output": str(outbox),
        "started": time.strftime("%Y-%m-%d %H:%M:%S"),
        "config_file": cfg["_config_file"], "steps": {},
    }

    def stage(name, fn, *a, **kw):
        t0 = time.time()
        print(f"[{name}] ...", flush=True)
        result = fn(*a, **kw)
        report["steps"][name] = {"seconds": round(time.time() - t0, 1),
                                 **(result.get("report", {}) if isinstance(result, dict) else {})}
        print(f"[{name}] done in {report['steps'][name]['seconds']}s")
        return result

    media = stage("ingest", ingest.run, day)
    if not media["videos"] and not media["voice_audio"]:
        sys.exit("no video or voice audio found in that folder")

    tx = stage("transcribe", transcribe.run, media, outbox, cfg["transcribe"])
    plan = stage("select", select.run, media, tx, cfg["select"])

    with open(outbox / "plan.json", "w") as f:
        json.dump(plan["report"], f, indent=2)
    with open(outbox / "candidates.jsonl", "w") as f:
        for c in plan.get("candidates", []):
            f.write(json.dumps({"day": day.name, **c}) + "\n")
    if args.dry_run:
        print(f"dry run — cut plan written to {outbox / 'plan.json'}")
        return

    rendered = stage("edit", edit.run, media, tx, plan, outbox, cfg["edit"])
    stage("thumbnail", thumbnail.run, media, plan, outbox, cfg["thumbnail"])
    stage("tweet", tweet.run, tx, plan, outbox, cfg["tweet"], use_ai=args.ai)

    report["finished"] = time.strftime("%Y-%m-%d %H:%M:%S")
    report["outputs"] = rendered["outputs"]
    with open(outbox / "report.json", "w") as f:
        json.dump(report, f, indent=2)

    print(f"\nAll output in: {outbox}")
    for o in rendered["outputs"]:
        print(f"  {o}")
    print("  thumbnail.png\n  tweet.txt\n  report.json")


if __name__ == "__main__":
    main()
