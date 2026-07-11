"""Transcribe: Whisper over every video/voice file. One JSON per file plus a
merged day transcript. The transcript drives selection, captions, and the tweet."""
import json
import subprocess
from pathlib import Path


def run(media: dict, outbox: Path, cfg: dict) -> dict:
    tx_dir = outbox / "transcripts"
    tx_dir.mkdir(exist_ok=True)
    files = media["videos"] + media["voice_audio"]
    per_file, all_segments = {}, []

    for entry in files:
        src = Path(entry["path"])
        out_json = tx_dir / (src.stem + ".json")
        if not out_json.exists():  # resumable: skip already-transcribed files
            subprocess.run(
                ["whisper", str(src), "--model", cfg.get("model", "small"),
                 "--language", cfg.get("language", "en"),
                 "--output_format", "json", "--output_dir", str(tx_dir),
                 "--word_timestamps", "True", "--verbose", "False"],
                check=True, capture_output=True, text=True)
        with open(out_json) as f:
            data = json.load(f)
        segs = [{"file": str(src), "start": s["start"], "end": s["end"],
                 "text": s["text"].strip(), "shot_at": entry["shot_at"],
                 "words": [{"word": w["word"].strip(), "start": w["start"], "end": w["end"]}
                           for w in s.get("words", [])]}
                for s in data.get("segments", []) if s["text"].strip()]
        per_file[str(src)] = segs
        all_segments.extend(segs)

    # merged, chronological by shoot time then in-file time
    all_segments.sort(key=lambda s: (s["shot_at"], s["start"]))
    srt_path = outbox / "transcript.srt"
    with open(srt_path, "w") as f:
        for i, s in enumerate(all_segments, 1):
            f.write(f"{i}\n{_ts(s['start'])} --> {_ts(s['end'])}\n{s['text']}\n\n")

    words = sum(len(s["text"].split()) for s in all_segments)
    return {"per_file": per_file, "segments": all_segments,
            "report": {"files": len(files), "segments": len(all_segments), "words": words}}


def _ts(sec: float) -> str:
    h, rem = divmod(int(sec), 3600)
    m, s = divmod(rem, 60)
    return f"{h:02}:{m:02}:{s:02},{int((sec % 1) * 1000):03}"
