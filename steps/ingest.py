"""Ingest: probe every file in the day folder, classify, order by shoot time.

Classification rules (v0, deliberately simple):
  - video: file with a video stream that isn't a still image
  - music: any audio file inside a `music/` subfolder
  - voice_audio: audio files anywhere else (field recorder, lav mic)
  - images: jpg/png/heic/webp — kept for thumbnails and future b-roll
"""
import json
import subprocess
from pathlib import Path

VIDEO_EXT = {".mp4", ".mov", ".m4v", ".mkv", ".avi", ".webm", ".mts"}
AUDIO_EXT = {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".aiff"}
IMAGE_EXT = {".jpg", ".jpeg", ".png", ".heic", ".webp"}


def probe(path: Path) -> dict | None:
    cmd = ["ffprobe", "-v", "quiet", "-print_format", "json",
           "-show_format", "-show_streams", str(path)]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=60)
        return json.loads(out.stdout) if out.returncode == 0 else None
    except (subprocess.TimeoutExpired, json.JSONDecodeError):
        return None


def creation_time(info: dict, path: Path) -> float:
    tags = (info.get("format") or {}).get("tags") or {}
    # container creation_time beats filesystem mtime (cards keep real shoot time)
    ct = tags.get("creation_time")
    if ct:
        try:
            from datetime import datetime
            return datetime.fromisoformat(ct.replace("Z", "+00:00")).timestamp()
        except ValueError:
            pass
    return path.stat().st_mtime


def run(day: Path) -> dict:
    videos, voice_audio, music, images, skipped = [], [], [], [], []
    for p in sorted(day.rglob("*")):
        if not p.is_file() or p.name.startswith("."):
            continue
        ext = p.suffix.lower()
        if ext in IMAGE_EXT:
            images.append(str(p))
            continue
        if ext not in VIDEO_EXT | AUDIO_EXT:
            continue
        info = probe(p)
        if info is None:
            skipped.append(p.name)
            continue
        duration = float((info.get("format") or {}).get("duration") or 0)
        entry = {"path": str(p), "duration": duration,
                 "shot_at": creation_time(info, p)}
        in_music_dir = "music" in [q.name.lower() for q in p.parents if q != day.parent]
        has_video = any(s.get("codec_type") == "video" and s.get("avg_frame_rate", "0/0") not in ("0/0", "0/1")
                        for s in info.get("streams", []))
        if has_video and ext in VIDEO_EXT:
            videos.append(entry)
        elif in_music_dir:
            music.append(entry)
        else:
            voice_audio.append(entry)

    # global pool fallback: if the day folder has no music of its own, use
    # the inbox-level music/ folder (drop tracks once, reuse every day)
    if not music:
        pool = day.parent / "music"
        if pool.is_dir():
            for p2 in sorted(pool.iterdir()):
                if p2.suffix.lower() in AUDIO_EXT:
                    info = probe(p2)
                    if info:
                        music.append({"path": str(p2),
                                      "duration": float((info.get("format") or {}).get("duration") or 0),
                                      "shot_at": p2.stat().st_mtime})

    videos.sort(key=lambda e: e["shot_at"])
    voice_audio.sort(key=lambda e: e["shot_at"])
    total_min = round(sum(v["duration"] for v in videos + voice_audio) / 60, 1)
    return {
        "videos": videos, "voice_audio": voice_audio, "music": music,
        "images": images,
        "report": {"videos": len(videos), "voice_audio": len(voice_audio),
                   "music": len(music), "images": len(images),
                   "skipped": skipped, "footage_minutes": total_min},
    }
