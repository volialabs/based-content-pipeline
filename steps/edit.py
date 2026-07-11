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
MUSIC_USED = {}


def ff(args: list[str]) -> None:
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error"] + args
    COMMANDS_LOG.append(" ".join(cmd))
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg failed ({r.returncode}) on {args[-1]}:\n{r.stderr[-2000:]}")


FILLERS = {"um", "uh", "erm", "uhm", "hmm", "mmm", "mm", "uh-huh", "mm-hmm"}


def _is_filler(w: dict, fillers: set) -> bool:
    return w["word"].lower().strip(".,!?…-") in fillers


def tighten_ranges(segments: list[dict], ranges: list[dict],
                   max_gap: float = 0.6, pad: float = 0.12,
                   fillers: set | None = None) -> list[dict]:
    """Jump-cut silence WITHIN ranges: any gap between spoken words longer than
    max_gap gets cut out. This is the 'remove every pause' style that makes
    edits feel produced instead of raw.

    With fillers set, filler words ('um', 'uh', ...) are dropped from the word
    stream too, and the hole they leave is cut at a much lower threshold (0.2s)
    than plain silence — an 'um' should vanish even when the pause around it is
    short. Sub-0.15s fillers stay: cutting them costs more (visible jump) than
    it saves."""
    out = []
    min_filler_cut = 0.2
    for r in ranges:
        words = [w for seg in segments if seg["file"] == r["file"]
                 for w in seg.get("words", [])
                 if w["start"] >= r["start"] - 0.2 and w["end"] <= r["end"] + 0.2]
        if not words:
            out.append(dict(r))
            continue
        words.sort(key=lambda w: w["start"])
        dropped_spans = []
        if fillers:
            kept = []
            for w in words:
                if _is_filler(w, fillers) and w["end"] - w["start"] >= 0.15:
                    dropped_spans.append((w["start"], w["end"]))
                else:
                    kept.append(w)
            words = kept
        if not words:
            out.append(dict(r))
            continue

        def hole_has_filler(a: float, b: float) -> bool:
            return any(fs < b and fe > a for fs, fe in dropped_spans)

        cur = {"file": r["file"], "start": max(r["start"], words[0]["start"] - pad),
               "end": words[0]["end"] + pad}
        for w in words[1:]:
            gap = w["start"] - cur["end"]
            if gap > max_gap or (gap > min_filler_cut and hole_has_filler(cur["end"], w["start"])):
                out.append(cur)
                cur = {"file": r["file"], "start": w["start"] - pad, "end": w["end"] + pad}
            else:
                cur["end"] = w["end"] + pad
        cur["end"] = min(cur["end"], r["end"] + 0.2)
        out.append(cur)
    return [r2 for r2 in out if r2["end"] - r2["start"] > 0.25]


def video_dims(src: str) -> tuple[int, int]:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                          "-show_entries", "stream=width,height", "-of", "csv=p=0", str(src)],
                         capture_output=True, text=True)
    try:
        w, h = out.stdout.strip().splitlines()[0].split(",")[:2]
        return int(w), int(h)
    except (ValueError, IndexError):
        return 1280, 720


def cut_ranges(ranges: list[dict], dst: Path, work: Path, cfg: dict | None = None) -> None:
    """Cut each range losslessly-ish, then concat with re-encode for clean joins."""
    parts = []
    punch = (cfg or {}).get("punch_in", True)
    zoom = float((cfg or {}).get("punch_in_zoom", 1.12))
    dims_cache: dict[str, tuple[int, int]] = {}
    for i, r in enumerate(ranges):
        part = work / f"part{len(parts):03}.mp4"
        vfargs = []
        if punch and i % 2 == 1:  # every other cut punches in — the frame never sits still
            fw, fh = dims_cache.setdefault(r["file"], video_dims(r["file"]))
            cw, ch = int(fw / zoom) // 2 * 2, int(fh / zoom) // 2 * 2
            vfargs = ["-vf", f"crop={cw}:{ch},scale={fw}:{fh}"]
        ff(["-ss", f"{r['start']:.2f}", "-to", f"{r['end']:.2f}", "-i", r["file"],
            *vfargs,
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


def words_for_ranges(segments: list[dict], ranges: list[dict]) -> list[dict]:
    """Word timestamps re-timed onto the output's timeline."""
    out, t = [], 0.0
    for r in ranges:
        for seg in segments:
            if seg["file"] != r["file"]:
                continue
            for w in seg.get("words", []):
                if w["start"] >= r["start"] - 0.2 and w["end"] <= r["end"] + 0.2:
                    out.append({"word": w["word"],
                                "start": t + max(w["start"] - r["start"], 0),
                                "end": t + min(w["end"] - r["start"], r["end"] - r["start"])})
        t += r["end"] - r["start"]
    return out


def kinetic_caption_pngs(words: list[dict], work: Path, width: int, tag: str,
                         chunk_size: int = 3) -> list[tuple[Path, float, float]]:
    """Word-by-word 'kinetic' captions (research: +15-25% watch time): 2-4 word
    all-caps chunks, active word highlighted in brand green. One PNG per word,
    shown for that word's duration."""
    from PIL import Image, ImageDraw
    from steps.thumbnail import font
    HI, WHITE = (51, 211, 137, 255), (255, 255, 255, 255)  # BASED green highlight
    strips = []
    chunks = [words[i:i + chunk_size] for i in range(0, len(words), chunk_size)]
    n = 0
    for chunk in chunks:
        texts = [w["word"].upper() for w in chunk]
        for k, w in enumerate(chunk):
            f = font(max(width // 12, 40))
            img = Image.new("RGBA", (width, max(width // 5, 160)), (0, 0, 0, 0))
            d = ImageDraw.Draw(img)
            line = " ".join(texts)
            while d.textbbox((0, 0), line, font=f)[2] > width - 60:
                f = font(int(f.size * 0.85))
            box = d.textbbox((0, 0), line, font=f)
            tw, th = box[2] - box[0], box[3] - box[1]
            x0, y0 = (width - tw) // 2, (img.height - th) // 2
            d.rounded_rectangle([x0 - 18, y0 - 14, x0 + tw + 18, y0 + th + 18],
                                radius=12, fill=(0, 0, 0, 185))
            x = x0
            for j, t in enumerate(texts):
                d.text((x, y0), t, font=f, fill=HI if j == k else WHITE,
                       stroke_width=2, stroke_fill=(0, 0, 0, 255))
                x += d.textbbox((0, 0), t + " ", font=f)[2]
            p = work / f"kin{n:03}-{tag}.png"
            img.save(p)
            end = chunk[k + 1]["start"] if k + 1 < len(chunk) else w["end"]
            strips.append((p, w["start"], max(end, w["start"] + 0.15)))
            n += 1
            if n >= 180:  # keep the ffmpeg input list sane
                return strips
    return strips


def video_width(src: Path) -> int:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                          "-show_entries", "stream=width", "-of", "csv=p=0", str(src)],
                         capture_output=True, text=True)
    try:
        return int(out.stdout.strip().splitlines()[0])
    except (ValueError, IndexError):
        return 1280


def hook_png(text: str, work: Path, width: int, tag: str) -> Path:
    """Bold hook text card for the top of the frame (first ~4s)."""
    from PIL import Image, ImageDraw
    from steps.thumbnail import font
    f = font(max(width // 11, 44))
    img = Image.new("RGBA", (width, max(width // 4, 200)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    text = text.upper()
    while d.textbbox((0, 0), text, font=f)[2] > width - 80:
        f = font(int(f.size * 0.85))
    box = d.textbbox((0, 0), text, font=f)
    tw, th = box[2] - box[0], box[3] - box[1]
    x, y = (width - tw) // 2, (img.height - th) // 2
    d.rounded_rectangle([x - 22, y - 16, x + tw + 22, y + th + 22], radius=14,
                        fill=(0, 0, 0, 200))
    d.text((x, y), text, font=f, fill=(51, 211, 137, 255),
           stroke_width=3, stroke_fill=(0, 0, 0, 255))
    p = work / f"hook-{tag}.png"
    img.save(p)
    return p


def burn_and_bed(src: Path, srt: Path | None, music: list[dict],
                 dst: Path, cfg: dict, vertical: bool = False,
                 work: Path | None = None, kinetic_words: list[dict] | None = None,
                 hook_overlay: str = "") -> None:
    vf = []
    if vertical:
        vf.append("scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920")
    if cfg.get("grade", True):
        # reads as 'produced' on compressed phone footage: denoise -> contrast/sat -> sharpen
        vf.append("hqdn3d=1.5:1.5:6:6,eq=contrast=1.06:saturation=1.14,unsharp=5:5:0.6")
    workdir = work or dst.parent
    w = 1080 if vertical else video_width(src)
    cap_y = "main_h*0.58" if vertical else "main_h-overlay_h-24"  # vertical: center safe zone

    # collect every timed overlay as (png, start, end, y_expr), then build ONE chain
    overlays: list[tuple[Path, float, float, str]] = []
    if kinetic_words and cfg.get("burn_captions", True):
        for png, a2, b2 in kinetic_caption_pngs(kinetic_words, workdir, w, dst.stem,
                                                cfg.get("kinetic_chunk_words", 3)):
            overlays.append((png, a2, b2, cap_y))
    elif srt and cfg.get("burn_captions", True):
        if has_filter("subtitles"):
            style = "FontName=Arial,FontSize=11,Bold=1,OutlineColour=&H80000000,BorderStyle=3"
            if vertical:
                style += ",Alignment=5"  # mid-center for vertical — safe-zone research
            vf.append(f"subtitles=filename='{srt}':force_style='{style}'")
        else:
            for png, a, b in caption_pngs(srt, workdir, w, vertical):
                overlays.append((png, a, b, cap_y))
    if hook_overlay:
        overlays.append((hook_png(hook_overlay, workdir, w, dst.stem), 0.0, 4.0, "main_h*0.12"))

    extra_inputs, overlay_chain = [], ""
    prev = "vbase"
    for k, (png, a, b, y) in enumerate(overlays):
        extra_inputs += ["-i", str(png)]
        nxt = f"v{k}" if k < len(overlays) - 1 else "v"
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
        MUSIC_USED[dst.name] = Path(bed).name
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

    shot_bounds = {}
    if cfg.get("shot_snap", True):
        from steps import shots
        used = sorted({r["file"] for group in
                       ([plan["daily"]] + [m["ranges"] for m in plan["mids"]] +
                        [[{"file": s["file"]}] for s in plan["shorts"]])
                       for r in group})
        shot_bounds = shots.load_cached(used, outbox / "shot_bounds.json",
                                        float(cfg.get("scene_threshold", 0.30)))

    def render(ranges, name, folder=outbox, vertical=False, kinetic=False):
        if shot_bounds:
            from steps import shots
            ranges = shots.snap_ranges(ranges, shot_bounds,
                                       tol=float(cfg.get("shot_snap_tolerance", 0.45)))
        if cfg.get("jump_cuts", True):
            ranges = tighten_ranges(tx["segments"], ranges,
                                    max_gap=float(cfg.get("jump_cut_max_gap", 0.6)),
                                    fillers=(set(cfg.get("filler_words", [])) or FILLERS)
                                    if cfg.get("remove_fillers", True) else None)
        raw = work / f"raw-{name}"
        cut_ranges(ranges, raw, work, cfg)
        srt = work / f"{name}.srt"
        has_srt = srt_for_ranges(tx["segments"], ranges, srt)
        kwords = words_for_ranges(tx["segments"], ranges) if kinetic else None
        final = folder / name
        burn_and_bed(raw, srt if has_srt else None, music, final, cfg, vertical, work,
                     kinetic_words=kwords or None)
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
        kin = cfg.get("kinetic_captions", True)
        render(r, f"short-{i}.mp4", shorts_dir, kinetic=kin)
        if cfg.get("vertical", True):
            render(r, f"short-{i}-vertical.mp4", shorts_dir, vertical=True, kinetic=kin)

    (outbox / "ffmpeg_commands.log").write_text("\n\n".join(COMMANDS_LOG))
    for p in work.iterdir():
        p.unlink()
    work.rmdir()
    return {"outputs": outputs, "report": {"rendered": len(outputs),
                                           "music_bed": bool(music),
                                           "music_used": dict(MUSIC_USED),
                                           "attribution_note": "tracks named kevinmacleod--* are CC-BY 4.0 — include the attribution line from music_pool/LICENSES.txt in the video description" if any("kevinmacleod" in v for v in MUSIC_USED.values()) else ""}}


def _ts(sec: float) -> str:
    h, rem = divmod(int(sec), 3600)
    m, s = divmod(rem, 60)
    return f"{h:02}:{m:02}:{s:02},{int((sec % 1) * 1000):03}"
