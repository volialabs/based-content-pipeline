"""Vision — the director gets eyes.

One low-res frame per transcript segment, tiled into numbered contact sheets,
described in a single `claude` CLI call (the director already requires it —
no new API keys, no per-image cost). Descriptions ride along in the footage
brief as |v: so the director stops planning blind.

BACKLOG Wave 2 specced Gemini Flash-Lite here; no GEMINI_API_KEY exists on
this machine, and the claude CLI reads images natively, so this ships first.
Swap ask() if a Gemini key ever lands.

Cached per day in outbox/vision.json keyed by (file, start) — a rerun costs
nothing.
"""
import json
import subprocess
from pathlib import Path

GRID_COLS = 4
GRID_ROWS = 5
CELL_W = 256

PROMPT = """Read the image file(s) listed below. Each is a contact sheet of numbered
video frames from street crypto-onboarding footage. For EVERY numbered cell, write a
5-10 word literal description of what is visible: who/how many people, expressions,
setting, any action (phone in hand, handshake, laughing, walking, crowd). No
interpretation, no fluff.

Return ONLY valid JSON, no markdown fences: {"1": "description", "2": "...", ...}
Numbers are global across all sheets and printed in the corner of each cell.

Sheets:
"""


def _grab_frame(src: str, t: float, dst: Path) -> bool:
    r = subprocess.run(
        ["ffmpeg", "-y", "-v", "error", "-ss", f"{max(t, 0):.2f}", "-i", src,
         "-frames:v", "1", "-vf", f"scale={CELL_W}:-2", str(dst)],
        capture_output=True)
    return r.returncode == 0 and dst.exists()


def _sheets(frames: list[Path], work: Path) -> list[Path]:
    """Tile numbered frames into contact sheets (Pillow is already a dep)."""
    from PIL import Image, ImageDraw
    per = GRID_COLS * GRID_ROWS
    sheets = []
    for si in range(0, len(frames), per):
        batch = frames[si:si + per]
        imgs = [Image.open(p) for p in batch]
        ch = max(i.height for i in imgs)
        sheet = Image.new("RGB", (GRID_COLS * CELL_W, ((len(batch) + GRID_COLS - 1) // GRID_COLS) * ch), (12, 12, 12))
        d = ImageDraw.Draw(sheet)
        for j, img in enumerate(imgs):
            x, y = (j % GRID_COLS) * CELL_W, (j // GRID_COLS) * ch
            sheet.paste(img, (x, y))
            n = str(si + j + 1)
            d.rectangle([x + 2, y + 2, x + 14 + 11 * len(n), y + 22], fill=(0, 0, 0))
            d.text((x + 6, y + 5), n, fill=(255, 255, 60))
        p = work / f"sheet{si // per:02}.jpg"
        sheet.save(p, quality=82)
        sheets.append(p)
    return sheets


def _extract_json(raw: str) -> dict:
    """First parseable JSON object anywhere in the reply — session hooks and
    model chatter mean 'ONLY JSON' is a request, not a guarantee."""
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    if "```" in raw:  # fenced block anywhere in the prose
        for chunk in raw.split("```")[1::2]:
            chunk = chunk.lstrip("json").strip()
            try:
                return json.loads(chunk)
            except json.JSONDecodeError:
                continue
    start = raw.find("{")  # first balanced brace region
    while start != -1:
        depth = 0
        for i in range(start, len(raw)):
            if raw[i] == "{":
                depth += 1
            elif raw[i] == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(raw[start:i + 1])
                    except json.JSONDecodeError:
                        break
        start = raw.find("{", start + 1)
    return {}


import os


def ask(sheets: list[Path]) -> dict:
    prompt = PROMPT + "\n".join(str(s.resolve()) for s in sheets)
    # --add-dir: sheets live in the day's outbox, outside claude's cwd sandbox.
    # --allowedTools Read: pre-authorize the only tool the task needs, so the
    # non-interactive run never stalls on a permission prompt.
    # env scrub: when the pipeline is itself launched from a claude session,
    # inherited CLAUDE* vars make the child session misbehave.
    env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}
    try:
        r = subprocess.run(
            ["claude", "-p", "--add-dir", str(sheets[0].resolve().parent),
             "--allowedTools", "Read", prompt],
            capture_output=True, text=True, timeout=600, env=env,
            cwd=str(sheets[0].resolve().parent))
    except subprocess.TimeoutExpired:
        print("[vision] describer timed out — director stays text-only this run")
        return {}
    out = _extract_json(r.stdout.strip())
    if not out:
        print("[vision] describer returned no parseable JSON — director stays text-only this run")
    return out


def annotate_segments(tx: dict, outbox: Path, cfg: dict | None = None) -> None:
    """Attach seg['visual'] to up to max_segments segments (highest energy first)."""
    cfg = cfg or {}
    if not cfg.get("enabled", True):
        return
    cache_file = outbox / "vision.json"
    cache = {}
    if cache_file.exists():
        try:
            cache = json.loads(cache_file.read_text())
        except json.JSONDecodeError:
            cache = {}

    def key(s):
        return f"{Path(s['file']).name}|{s['start']:.1f}"

    todo = [s for s in tx["segments"] if key(s) not in cache]
    max_n = int(cfg.get("max_segments", 60))
    todo = sorted(todo, key=lambda s: s.get("energy", 0), reverse=True)[:max_n]

    if todo:
        work = outbox / ".work" / "vision"
        work.mkdir(parents=True, exist_ok=True)
        frames, framed = [], []
        for s in todo:
            mid = (s["start"] + s["end"]) / 2
            dst = work / f"f{len(frames):03}.jpg"
            if _grab_frame(s["file"], mid, dst):
                frames.append(dst)
                framed.append(s)
        if frames:
            print(f"[vision] describing {len(frames)} frames "
                  f"({(len(frames) + GRID_COLS * GRID_ROWS - 1) // (GRID_COLS * GRID_ROWS)} sheets, one claude call)...")
            desc = ask(_sheets(frames, work))
            for i, s in enumerate(framed, 1):
                if str(i) in desc:
                    cache[key(s)] = str(desc[str(i)])[:90]
            cache_file.write_text(json.dumps(cache, indent=1))

    for s in tx["segments"]:
        if key(s) in cache:
            s["visual"] = cache[key(s)]
