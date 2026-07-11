#!/usr/bin/env python3
"""AI Director — an LLM plans the edit, the pipeline renders it.

The v0 heuristic picks loud moments and captions them. This replaces the
*taste* layer: the director reads the whole day's transcript and writes an
edit plan — which moments, in what ORDER (montage across clips is the point),
what story each short tells, and the hook text — then the existing ffmpeg
engine renders it.

    python3 director.py <day-folder>            # plans + renders into outbox/<day>/director/
    python3 director.py <day-folder> --plan-only # just show the plan

Requires the `claude` CLI (any local LLM CLI could be swapped in).
"""
import argparse
import json
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

from steps import ingest, transcribe, edit

ROOT = Path(__file__).resolve().parent


def load_config() -> dict:
    for name in ("config.toml", "config.example.toml"):
        p = ROOT / name
        if p.exists():
            with open(p, "rb") as f:
                return tomllib.load(f)
    sys.exit("no config found")


PROMPT = """You are a short-form video editor for @DevBasedSolana ($BASED) — street
crypto-onboarding content. Below is today's footage: every clip's transcript with
timestamps. Your job is to design 2-4 shorts (21-35s each) that tell a STORY, not
just show a moment. Montage across different clips is encouraged — that's the whole
point of having an editor.

Editing rules (from retention research):
- The FIRST 1-3 seconds must be the most arresting moment of the short (cold open,
  mid-action). Payoff or context comes after the hook, never before.
- Answer-first structure for street content: show the reaction, then the setup.
- Each cut segment should be 2-8 seconds. Vary the rhythm.
- Only use moments that are genuinely engaging. If the footage only supports 1 good
  short, return 1. Quality over quota.
- hook_overlay: max 7 words, sentence case, no emoji, no hashtags. It appears as
  bold text at the top of the video for the first 4 seconds.

Return ONLY valid JSON, no markdown fences:
{"shorts": [
  {"title": "slug-name",
   "story": "one line: the arc this short tells",
   "hook_overlay": "text shown at top for first 4s",
   "segments": [{"file": "clip012.mov", "start": 3.2, "end": 9.8}, ...]}
], "rejected_because": "one line on what you left out and why"}

FOOTAGE:
"""


def build_footage_brief(tx: dict) -> str:
    lines = []
    for fname, segs in tx["per_file"].items():
        short = Path(fname).name
        lines.append(f"\n=== {short} ===")
        for s in segs:
            lines.append(f"  [{s['start']:.1f}-{s['end']:.1f}] {s['text']}")
    return "\n".join(lines)


def ask_director(brief: str) -> dict:
    if not shutil.which("claude"):
        sys.exit("claude CLI not found — the director needs an LLM")
    out = subprocess.run(["claude", "-p", PROMPT + brief], capture_output=True,
                         text=True, timeout=600)
    raw = out.stdout.strip()
    # tolerate accidental fences
    if raw.startswith("```"):
        raw = raw.split("```")[1].lstrip("json").strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        sys.exit(f"director returned non-JSON:\n{raw[:800]}")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("day_folder")
    ap.add_argument("--plan-only", action="store_true")
    args = ap.parse_args()
    cfg = load_config()
    day = Path(args.day_folder).expanduser().resolve()
    outbox = Path(cfg["folders"]["outbox"]).expanduser() / day.name

    media = ingest.run(day)
    tx = transcribe.run(media, outbox, cfg["transcribe"])  # cached if already done
    plan = ask_director(build_footage_brief(tx))

    (outbox / "director_plan.json").write_text(json.dumps(plan, indent=2))
    print(json.dumps(plan, indent=2))
    if args.plan_only:
        return

    # resolve file names back to full paths
    paths = {Path(v["path"]).name: v["path"] for v in media["videos"] + media["voice_audio"]}
    ddir = outbox / "director"
    ddir.mkdir(exist_ok=True)
    work = outbox / ".work"
    work.mkdir(exist_ok=True)
    for i, sh in enumerate(plan.get("shorts", []), 1):
        ranges = [{"file": paths[seg["file"]], "start": seg["start"], "end": seg["end"]}
                  for seg in sh["segments"] if seg["file"] in paths]
        if not ranges:
            continue
        name = f"dshort-{i}-{sh.get('title','cut')[:24]}.mp4"
        if cfg["edit"].get("jump_cuts", True):
            ranges = edit.tighten_ranges(tx["segments"], ranges,
                                         max_gap=float(cfg["edit"].get("jump_cut_max_gap", 0.6)))
        raw = work / f"raw-{name}"
        edit.cut_ranges(ranges, raw, work, cfg["edit"])
        srt = work / f"{name}.srt"
        has_srt = edit.srt_for_ranges(tx["segments"], ranges, srt)
        kwords = edit.words_for_ranges(tx["segments"], ranges)
        edit.burn_and_bed(raw, srt if has_srt else None, media["music"],
                          ddir / name, cfg["edit"], vertical=True, work=work,
                          kinetic_words=kwords or None,
                          hook_overlay=sh.get("hook_overlay", ""))
        print(f"rendered director/{name}  — {sh.get('story','')}")


if __name__ == "__main__":
    main()
