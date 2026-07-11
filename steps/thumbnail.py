"""Thumbnail: grab the frame at the hook moment, overlay title + brand strip."""
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT_CANDIDATES = [
    "/Library/Fonts/SF-Pro-Display-Black.otf",
    "/System/Library/Fonts/Supplemental/Arial Black.ttf",
    "/System/Library/Fonts/Helvetica.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
]


def font(size: int) -> ImageFont.FreeTypeFont:
    for p in FONT_CANDIDATES:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default(size)


def run(media: dict, plan: dict, outbox: Path, cfg: dict) -> dict:
    hook = plan.get("hook")
    frame = outbox / ".hookframe.png"
    if hook:
        subprocess.run(
            ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
             "-ss", f"{hook['start']:.2f}", "-i", hook["file"],
             "-frames:v", "1", str(frame)], check=True, capture_output=True)
    elif media["images"]:
        frame = Path(media["images"][0])
    else:
        return {"report": {"note": "no frame source"}}

    im = Image.open(frame).convert("RGB")
    im.thumbnail((1600, 1600))
    w, h = im.size
    d = ImageDraw.Draw(im, "RGBA")

    title = cfg.get("title", "").upper()
    if title:
        f_big = font(max(w // 12, 48))
        pad = w // 30
        bbox = d.textbbox((0, 0), title, font=f_big)
        th = bbox[3] - bbox[1]
        d.rectangle([0, pad // 2, w, pad + th + pad], fill=(0, 0, 0, 175))
        d.text((pad, pad), title, font=f_big, fill=(255, 255, 255, 255))

    brand = cfg.get("brand", "")
    if brand:
        f_small = font(max(w // 34, 20))
        bbox = d.textbbox((0, 0), brand, font=f_small)
        bw, bh = bbox[2] - bbox[0], bbox[3] - bbox[1]
        pad = w // 40
        d.rectangle([0, h - bh - 2 * pad, w, h], fill=(0, 0, 0, 175))
        d.text((w - bw - pad, h - bh - pad - pad // 3), brand,
               font=f_small, fill=(51, 211, 137, 255))  # BASED green

    out = outbox / "thumbnail.png"
    im.save(out)
    if frame.name == ".hookframe.png":
        frame.unlink()
    return {"report": {"thumbnail": str(out), "size": f"{w}x{h}"}}
