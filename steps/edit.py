"""Edit: render the cut plan with ffmpeg.

Outputs: daily-cut.mp4, mid-1.mp4.., shorts/short-N.mp4 (+ 9:16 verticals),
each with captions burned from the transcript and an optional ducked music bed.
Every ffmpeg command is logged so you can learn from what actually ran.
"""
import json
import random
import subprocess
from pathlib import Path

COMMANDS_LOG = []


def ff(args: list[str]) -> None:
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"] + args
    COMMANDS_LOG.append(" ".join(cmd))
    subprocess.run(cmd, check=True, capture_output=True, text=True)


def cut_ranges(ranges: list[dict], dst: Path, work: Path) -> None:
    """Cut each range losslessly-ish, then concat with re-encode for clean joins."""
    parts = []
    for i, r in enumerate(ranges):
        part = work / f"part{len(parts):03}.mp4"
        ff(["-ss", f"{r['start']:.2f}", "-to", f"{r['end']:.2f}", "-i", r["file"],
            "-af", "loudnorm=I=-16:TP=-1.5:LRA=11",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
            "-c:a", "aac", "-b:a", "192k", str(part)])
        parts.append(part)
    concat_file = work / "concat.txt"
    concat_file.write_text("".join(f"file '{p}'\n" for p in parts))
    ff(["-f", "concat", "-safe", "0", "-i", str(concat_file),
        "-c", "copy", str(dst)])


def srt_for_ranges(segments: list[dict], ranges: list[dict], dst: Path) -> bool:
    """Re-time transcript segments onto the output's timeline."""
    lines, t, n = [], 0.0, 0
    for r in ranges:
        for s in segments:
            if s["file"] == r["file"] and s["start"] >= r["start"] - 0.3 and s["end"] <= r["end"] + 0.3:
                n += 1
                a = t + max(s["start"] - r["start"], 0)
                b = t + min(s["end"] - r["start"], r["end"] - r["start"])
                lines.append(f"{n}\n{_ts(a)} --> {_ts(b)}\n{s['text']}\n")
        t += r["end"] - r["start"]
    if not lines:
        return False
    dst.write_text("\n".join(lines))
    return True


_FILTERS = None
def has_filter(name: str) -> bool:
    """Some ffmpeg builds ship without libass (no subtitles/drawtext). Detect once."""
    global _FILTERS
    if _FILTERS is None:
        out = subprocess.run(["ffmpeg", "-hide_banner", "-filters"],
                             capture_output=True, text=True)
        _FILTERS = {l.split()[1] for l in out.stdout.splitlines() if len(l.split()) > 1}
    return name in _FILTERS


def parse_srt(path: Path) -> list[tuple[float, float, str]]:
    out, block = [], []
    for line in path.read_text().splitlines() + [""]:
        if line.strip():
            block.append(line)
            continue
        if len(block) >= 3 and "-->" in block[1]:
            a, b = block[1].split("-->")
            out.append((_from_ts(a), _from_ts(b), " ".join(block[2:])))
        block = []
    return out


def caption_pngs(srt: Path, work: Path, width: int, vertical: bool) -> list[tuple[Path, float, float]]:
    """Pillow fallback when the ffmpeg build lacks libass: render each caption
    to a transparent PNG strip and overlay it with enable=between(t,a,b)."""
    from PIL import Image, ImageDraw, ImageFont
    from steps.thumbnail import font
    f = font(max(width // 24, 26))
    strips = []
    for i, (a, b, text) in enumerate(parse_srt(srt)[:200]):
        img = Image.new("RGBA", (width, max(width // 8, 100)), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        box = d.textbbox((0, 0), text, font=f)
        tw, th = box[2] - box[0], box[3] - box[1]
        while tw > width - 40:  # crude wrap: shrink instead of wrapping (v0)
            f = font(int(f.size * 0.85))
            box = d.textbbox((0, 0), text, font=f)
            tw, th = box[2] - box[0], box[3] - box[1]
        x, y = (width - tw) // 2, (img.height - th) // 2
        d.rectangle([x - 14, y - 10, x + tw + 14, y + th + 14], fill=(0, 0, 0, 170))
        d.text((x, y), text, font=f, fill=(255, 255, 255, 255))
        p = work / f"cap{i:03}-{srt.stem}.png"
        img.save(p)
        strips.append((p, a, b))
    return strips


def video_width(src: Path) -> int:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                          "-show_entries", "stream=width", "-of", "csv=p=0", str(src)],
                         capture_output=True, text=True)
    try:
        return int(out.stdout.strip().splitlines()[0])
    except (ValueError, IndexError):
        return 1280


def burn_and_bed(src: Path, srt: Path | None, music: list[dict],
                 dst: Path, cfg: dict, vertical: bool = False,
                 work: Path | None = None) -> None:
    vf = []
    if vertical:
        vf.append("crop=ih*9/16:ih,scale=1080:1920")
    extra_inputs, overlay_chain = [], ""
    if srt and cfg.get("burn_captions", True):
        if has_filter("subtitles"):
            style = "FontName=Arial,FontSize=11,Bold=1,OutlineColour=&H80000000,BorderStyle=3"
            if vertical:
                style += ",Alignment=5"  # mid-center for vertical — safe-zone research
            vf.append(f"subtitles=filename='{srt}':force_style='{style}'")
        else:
            w = 1080 if vertical else video_width(src)
            strips = caption_pngs(srt, work or srt.parent, w, vertical)
            y = "main_h*0.58" if vertical else "main_h-overlay_h-24"  # vertical: center-zone, clear of platform UI (docs/RESEARCH.md safe box)
            prev = "vbase"
            for k, (png, a, b) in enumerate(strips):
                extra_inputs += ["-i", str(png)]
                nxt = f"v{k}" if k < len(strips) - 1 else "v"
                overlay_chain += (f";[{prev}][{k + 1}:v]overlay=(main_w-overlay_w)/2:{y}"
                                  f":enable='between(t,{a:.2f},{b:.2f})'[{nxt}]")
                prev = nxt
    args = ["-i", str(src)] + extra_inputs
    filters = []
    base_label = "[vbase]" if overlay_chain else "[v]"
    if vf or overlay_chain:
        filters.append(f"[0:v]{','.join(vf) if vf else 'null'}{base_label}")
    if overlay_chain:
        filters.append(overlay_chain.lstrip(";"))
    music_input_idx = 1 + len(extra_inputs) // 2
    if music:
        bed = random.choice(music)["path"]
        db = cfg.get("music_db_under_speech", -18)
        args += ["-stream_loop", "-1", "-i", bed]
        filters.append(
            f"[{music_input_idx}:a]volume={db}dB[m];"
            f"[m][0:a]sidechaincompress=threshold=0.05:ratio=8:attack=20:release=400[duck];"
            f"[0:a][duck]amix=inputs=2:duration=first:dropout_transition=2[a]")
    if filters:
        args += ["-filter_complex", ";".join(filters)]
        args += ["-map", "[v]" if (vf or overlay_chain) else "0:v",
                 "-map", "[a]" if music else "0:a"]
    args += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
             "-c:a", "aac", "-b:a", "192k", "-shortest", str(dst)]
    ff(args)


def _from_ts(ts: str) -> float:
    h, m, rest = ts.strip().split(":")
    s, ms = rest.split(",")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000


def run(media: dict, tx: dict, plan: dict, outbox: Path, cfg: dict) -> dict:
    work = outbox / ".work"
    work.mkdir(exist_ok=True)
    shorts_dir = outbox / "shorts"
    shorts_dir.mkdir(exist_ok=True)
    music = media["music"]
    outputs = []

    def render(ranges, name, folder=outbox, vertical=False):
        raw = work / f"raw-{name}"
        cut_ranges(ranges, raw, work)
        srt = work / f"{name}.srt"
        has_srt = srt_for_ranges(tx["segments"], ranges, srt)
        final = folder / name
        burn_and_bed(raw, srt if has_srt else None, music, final, cfg, vertical, work)
        outputs.append(str(final.relative_to(outbox)))

    # daily cut: hook cold-open, then chronological
    daily_ranges = list(plan["daily"])
    if cfg.get("hook_cold_open", True) and plan["hook"] and daily_ranges:
        h = plan["hook"]
        daily_ranges.insert(0, {"file": h["file"], "start": h["start"], "end": h["end"]})
    if daily_ranges:
        render(daily_ranges, "daily-cut.mp4")

    for i, mid in enumerate(plan["mids"], 1):
        render(mid["ranges"], f"mid-{i}.mp4")

    for i, sh in enumerate(plan["shorts"], 1):
        r = [{"file": sh["file"], "start": sh["start"], "end": sh["end"]}]
        render(r, f"short-{i}.mp4", shorts_dir)
        if cfg.get("vertical", True):
            render(r, f"short-{i}-vertical.mp4", shorts_dir, vertical=True)

    (outbox / "ffmpeg_commands.log").write_text("\n\n".join(COMMANDS_LOG))
    for p in work.iterdir():
        p.unlink()
    work.rmdir()
    return {"outputs": outputs, "report": {"rendered": len(outputs),
                                           "music_bed": bool(music)}}


def _ts(sec: float) -> str:
    h, rem = divmod(int(sec), 3600)
    m, s = divmod(rem, 60)
    return f"{h:02}:{m:02}:{s:02},{int((sec % 1) * 1000):03}"
