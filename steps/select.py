"""Select: turn the transcript into a cut plan.

v0 honesty: this is a heuristic, not taste. Segments are scored by speech
density, configured keywords, and excitement punctuation. Windows of adjacent
segments become shorts; clusters become mid cuts; everything selected, in
chronological order behind a cold-open hook, becomes the daily cut.
"""
import math


def score_segment(seg: dict, keywords: list[str]) -> float:
    text = seg["text"].lower()
    dur = max(seg["end"] - seg["start"], 0.5)
    wps = len(text.split()) / dur                      # speech density
    s = min(wps / 3.0, 1.5)                            # cap so fast talkers don't dominate
    s += sum(1.0 for k in keywords if k.lower() in text)
    s += 0.5 * (text.count("!") + text.count("?"))
    return s


def expand_window(segs: list[dict], i: int, lo: float, hi: float) -> tuple[int, int, float]:
    """Grow a window around segment i (same file only) until inside [lo, hi] seconds."""
    a = b = i
    def dur(a, b): return segs[b]["end"] - segs[a]["start"]
    while dur(a, b) < lo:
        left_ok = a > 0 and segs[a - 1]["file"] == segs[i]["file"]
        right_ok = b < len(segs) - 1 and segs[b + 1]["file"] == segs[i]["file"]
        if right_ok and (not left_ok or (b - i) <= (i - a)):
            b += 1
        elif left_ok:
            a -= 1
        else:
            break
        if dur(a, b) > hi:
            break
    return a, b, dur(a, b)


def run(media: dict, tx: dict, cfg: dict) -> dict:
    segs = tx["segments"]
    if not segs:
        return {"shorts": [], "mids": [], "daily": [], "hook": None,
                "report": {"note": "no speech found"}}
    keywords = cfg.get("keywords", [])
    scored = sorted(range(len(segs)),
                    key=lambda i: score_segment(segs[i], keywords), reverse=True)

    footage_hours = max(sum(v["duration"] for v in media["videos"] + media["voice_audio"]) / 3600, 0.1)
    want_shorts = max(1, math.ceil(cfg.get("shorts_per_hour", 12) * footage_hours))
    lo, hi = cfg.get("short_seconds_min", 22), cfg.get("short_seconds_max", 38)

    used, shorts = set(), []
    min_short = min(lo * 0.6, 8.0)  # degrade gracefully when takes are shorter than the target
    for i in scored:
        if len(shorts) >= want_shorts:
            break
        if i in used:
            continue
        a, b, dur = expand_window(segs, i, lo, hi)
        if dur < min_short or any(j in used for j in range(a, b + 1)):
            continue
        used.update(range(a, b + 1))
        shorts.append({"file": segs[i]["file"], "start": segs[a]["start"],
                       "end": segs[b]["end"],
                       "hook_text": segs[i]["text"][:90],
                       "score": round(score_segment(segs[i], keywords), 2)})

    # daily/mid selection is independent of shorts: top 60% of segments by
    # score, restored to chronological order (so a day with no short-able
    # takes still produces a daily cut).
    keep_n = max(1, int(len(segs) * 0.6))
    sel = sorted(set(scored[:keep_n]) | used)
    n_mids = cfg.get("mid_cuts", 2)
    mids = []
    if sel and n_mids > 0:
        per = max(len(sel) // n_mids, 1)
        for c in range(n_mids):
            chunk = sel[c * per:(c + 1) * per if c < n_mids - 1 else len(sel)]
            if not chunk:
                continue
            ranges = _contiguous_ranges(segs, chunk)
            mids.append({"ranges": ranges,
                         "minutes": round(sum(r["end"] - r["start"] for r in ranges) / 60, 1)})

    # daily cut: cold-open hook + everything selected, chronological, capped
    hook_i = scored[0]
    hook = {"file": segs[hook_i]["file"],
            "start": segs[hook_i]["start"],
            "end": min(segs[hook_i]["end"], segs[hook_i]["start"] + 8),
            "text": segs[hook_i]["text"][:120]}
    cap = cfg.get("max_cut_minutes", 18) * 60
    daily, total = [], 0.0
    for r in _contiguous_ranges(segs, sel):
        if total + (r["end"] - r["start"]) > cap:
            break
        daily.append(r)
        total += r["end"] - r["start"]

    return {"shorts": shorts, "mids": mids, "daily": daily, "hook": hook,
            "report": {"footage_hours": round(footage_hours, 2),
                       "shorts_planned": len(shorts), "mid_cuts": len(mids),
                       "daily_cut_minutes": round(total / 60, 1),
                       "hook": hook["text"],
                       "shorts": shorts, "mids": mids}}


def _contiguous_ranges(segs: list[dict], idxs: list[int]) -> list[dict]:
    """Merge selected segment indices into contiguous (file, start, end) ranges."""
    ranges = []
    for i in sorted(idxs):
        s = segs[i]
        if (ranges and ranges[-1]["file"] == s["file"]
                and s["start"] - ranges[-1]["end"] < 2.0):
            ranges[-1]["end"] = s["end"]
        else:
            ranges.append({"file": s["file"], "start": s["start"], "end": s["end"]})
    return ranges
