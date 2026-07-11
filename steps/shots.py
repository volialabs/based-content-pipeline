"""Shot boundaries — so cuts never land mid-pan.

ffmpeg's scene-change score (select='gt(scene,t)') finds hard shot changes
with zero new dependencies — same reasoning that put ffmpeg+numpy RMS in
energy.py instead of librosa. PySceneDetect's AdaptiveDetector is better on
slow pans; if this misses too many boundaries on real footage, that's the
upgrade path (BACKLOG Wave 2).

Boundaries are cached per file next to the transcripts, keyed by mtime, so a
day is only scanned once.
"""
import json
import re
import subprocess
from pathlib import Path

_PTS = re.compile(r"pts_time:(\d+\.?\d*)")


def boundaries(path: str, threshold: float = 0.30) -> list[float]:
    """Timestamps (s) where a new shot starts. One full decode per file."""
    r = subprocess.run(
        ["ffmpeg", "-hide_banner", "-i", path,
         "-vf", f"select='gt(scene,{threshold})',showinfo",
         "-f", "null", "-"],
        capture_output=True, text=True)
    return [float(m) for m in _PTS.findall(r.stderr)]


def load_cached(files: list[str], cache_file: Path, threshold: float = 0.30) -> dict:
    """{file: [boundary,...]} — scans only files missing from (or stale in) the cache."""
    cache = {}
    if cache_file.exists():
        try:
            cache = json.loads(cache_file.read_text())
        except json.JSONDecodeError:
            cache = {}
    out = {}
    dirty = False
    for f in files:
        mtime = Path(f).stat().st_mtime
        hit = cache.get(f)
        if hit and hit.get("mtime") == mtime and hit.get("threshold") == threshold:
            out[f] = hit["bounds"]
            continue
        print(f"[shots] scanning {Path(f).name} for shot boundaries...")
        out[f] = boundaries(f, threshold)
        cache[f] = {"mtime": mtime, "threshold": threshold, "bounds": out[f]}
        dirty = True
    if dirty:
        cache_file.parent.mkdir(parents=True, exist_ok=True)
        cache_file.write_text(json.dumps(cache))
    return out


def snap_ranges(ranges: list[dict], bounds_by_file: dict,
                tol: float = 0.45, min_len: float = 1.6) -> list[dict]:
    """Move each range edge to the nearest shot boundary within tol seconds.

    A cut that STARTS on a fresh shot and ENDS right where the next shot
    begins reads as intentional; one that lands mid-pan reads as a glitch.
    Runs BEFORE jump-cut tightening (word-level trims stay word-aligned).
    """
    out = []
    for r in ranges:
        b = bounds_by_file.get(r["file"], [])
        s, e = r["start"], r["end"]
        if b:
            ns = min(b, key=lambda x: abs(x - s))
            if abs(ns - s) <= tol:
                s = ns
            ne = min(b, key=lambda x: abs(x - e))
            if abs(ne - e) <= tol:
                e = ne
        if e - s < min_len:  # snapping collapsed it — keep the director's edit
            s, e = r["start"], r["end"]
        out.append({**r, "start": round(s, 2), "end": round(e, 2)})
    return out
