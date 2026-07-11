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

from steps import ingest, transcribe, edit, energy, shots, vision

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
- Each segment line shows [start-end|energy 0-1] — energy is real audio loudness
  relative to that clip. High-energy moments (shouts, laughter, excitement) make
  the best cold opens and payoffs. Do not open on a low-energy moment.
- Some segments carry |v: a literal description of what's ON SCREEN at that moment
  (people, expressions, action). Use it: a great line over a boring frame is a weak
  cold open; a reaction face or crowd shot is a strong one even with a plain line.
- REACTION BEATS listed under a clip are loud NON-SPEECH moments (laughter, cheers,
  crowd hype) the transcript can't show. They make killer cold opens and payoff
  endings — you may cut a segment that covers a reaction beat even though it has
  no transcript line.
- Re-hook every ~8 seconds: something must change (new speaker, new location,
  punch line, reveal) or viewers swipe.
- NEVER end with an outro or goodbye — end on the payoff beat itself.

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
            e = s.get("energy", 0)
            v = f" |v: {s['visual']}" if s.get("visual") else ""
            lines.append(f"  [{s['start']:.1f}-{s['end']:.1f}|e{e:.2f}] {s['text']}{v}")
        beats = tx.get("reactions", {}).get(fname, [])
        if beats:
            lines.append("  REACTION BEATS (loud, non-speech): " + " ".join(
                f"[{b['start']:.1f}-{b['end']:.1f} peak {b['peak']:.2f}]" for b in beats))
    return "\n".join(lines)


REVIEW_PROMPT = """You are a ruthless short-form retention editor reviewing a junior
editor's cut plan. The footage transcript and the plan are below. Fix every weakness:
hooks that don't land in 1-3s, segments over 8s, arcs without a payoff, wasted moments
with higher energy left unused, endings that trail off. Keep what works. Return the
REVISED plan as the exact same JSON schema, nothing else.

PLAN:
{plan}

FOOTAGE:
{brief}
"""


def _ask_raw(prompt: str) -> dict | None:
    out = subprocess.run(["claude", "-p", prompt], capture_output=True,
                         text=True, timeout=600)
    raw = out.stdout.strip()
    if raw.startswith("```"):
        raw = raw.split("```")[1].lstrip("json").strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        return None


def ask_director(brief: str) -> dict:
    if not shutil.which("claude"):
        sys.exit("claude CLI not found — the director needs an LLM")
    plan = _ask_raw(PROMPT + brief)
    if plan is None:
        sys.exit("director returned non-JSON")
    return plan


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
    print("[director] listening: computing audio energy curves...")
    energy.annotate_segments(tx)
    print("[director] looking: describing frames...")
    vision.annotate_segments(tx, outbox, cfg.get("vision"))  # cached per day
    brief = build_footage_brief(tx)
    plan = ask_director(brief)
    # self-review pass (the video-use pattern): the director critiques and
    # revises its own plan once before anything renders.
    print("[director] self-review pass...")
    revised = _ask_raw(REVIEW_PROMPT.format(plan=json.dumps(plan), brief=brief))
    if revised and revised.get("shorts"):
        plan = revised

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
        ecfg = cfg["edit"]
        if ecfg.get("shot_snap", True):
            bounds = shots.load_cached(sorted({r["file"] for r in ranges}),
                                       outbox / "shot_bounds.json",
                                       float(ecfg.get("scene_threshold", 0.30)))
            ranges = shots.snap_ranges(ranges, bounds,
                                       tol=float(ecfg.get("shot_snap_tolerance", 0.45)))
        if ecfg.get("jump_cuts", True):
            ranges = edit.tighten_ranges(tx["segments"], ranges,
                                         max_gap=float(ecfg.get("jump_cut_max_gap", 0.6)),
                                         fillers=(set(ecfg.get("filler_words", [])) or edit.FILLERS)
                                         if ecfg.get("remove_fillers", True) else None)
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
