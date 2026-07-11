"""Audio energy — the pipeline's first sense of hearing.

Decodes audio via ffmpeg (no extra deps) and computes a normalized RMS
loudness curve per file. Segments get an energy score, so the director can
open on the most arresting second instead of guessing from text alone.
"""
import subprocess

import numpy as np

HOP_S = 0.5  # curve resolution


def rms_curve(path: str) -> list[float]:
    """Normalized (0-1) RMS loudness every HOP_S seconds."""
    out = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-vn",
         "-f", "s16le", "-acodec", "pcm_s16le", "-ac", "1", "-ar", "16000", "-"],
        capture_output=True)
    pcm = np.frombuffer(out.stdout, dtype=np.int16).astype(np.float32) / 32768.0
    if pcm.size == 0:
        return []
    hop = int(16000 * HOP_S)
    n = max(pcm.size // hop, 1)
    rms = np.array([np.sqrt(np.mean(pcm[i * hop:(i + 1) * hop] ** 2)) for i in range(n)])
    peak = rms.max()
    return (rms / peak).round(3).tolist() if peak > 0 else rms.tolist()


def segment_energy(curve: list[float], start: float, end: float) -> float:
    """Mean energy of a time window against the file's own curve."""
    if not curve:
        return 0.0
    a, b = int(start / HOP_S), max(int(end / HOP_S), int(start / HOP_S) + 1)
    window = curve[a:b] or curve[a:a + 1]
    return round(float(np.mean(window)), 3) if window else 0.0


def annotate_segments(tx: dict) -> None:
    """Attach an 'energy' score (0-1, relative to its file) to every segment,
    and collect per-file reaction beats into tx['reactions']."""
    curves = {}
    for seg in tx["segments"]:
        f = seg["file"]
        if f not in curves:
            curves[f] = rms_curve(f)
        seg["energy"] = segment_energy(curves[f], seg["start"], seg["end"])
    tx["reactions"] = {
        f: reaction_beats(curve, [(s["start"], s["end"])
                                  for s in tx["per_file"].get(f, [])])
        for f, curve in curves.items()
    }


def reaction_beats(curve: list[float], speech_spans: list[tuple[float, float]],
                   hi: float = 0.72, min_len: float = 0.5) -> list[dict]:
    """Loud stretches with no transcribed speech — laughter, cheers, crowd hype.

    This is a proxy, not a classifier: RMS can't tell laughter from a passing
    truck. YAMNet (BACKLOG Wave 2) is the real fix; this costs zero deps and
    already points the director at the beats a transcript can't see.
    """
    beats, run_start = [], None
    for i, v in enumerate(curve + [0.0]):
        t = i * HOP_S
        loud = v >= hi
        if loud and run_start is None:
            run_start = t
        elif not loud and run_start is not None:
            a, b = run_start, t
            run_start = None
            if b - a < min_len:
                continue
            overlap = sum(max(0.0, min(b, se) - max(a, ss)) for ss, se in speech_spans)
            if overlap / (b - a) < 0.3:
                peak = max(curve[int(a / HOP_S):int(b / HOP_S) + 1] or [0])
                beats.append({"start": round(a, 1), "end": round(b, 1),
                              "peak": round(float(peak), 2)})
    return beats
