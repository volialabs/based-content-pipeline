"""Tweet: draft the post for the day's video. Template by default; with
--ai, your local `claude` CLI rewrites it against your voice guide.
Never posts. The draft lands in tweet.txt for you to review."""
import shutil
import subprocess
from pathlib import Path


def template_draft(hook_text: str, receipts: str) -> str:
    hook = hook_text.strip().rstrip(".")
    lines = [f'"{hook}."', "", "Another day on the road putting crypto in real hands.",
             receipts.strip(), "", "Full cut below."]
    return "\n".join(l for l in lines if l is not None)


def run(tx: dict, plan: dict, outbox: Path, cfg: dict, use_ai: bool = False) -> dict:
    hook = (plan.get("hook") or {}).get("text", "").strip()
    if not hook and tx["segments"]:
        hook = tx["segments"][0]["text"]
    draft = template_draft(hook, cfg.get("receipts", ""))
    source = "template"

    guide = Path(cfg.get("voice_guide", "")).expanduser()
    if use_ai and shutil.which("claude") and guide.exists():
        prompt = (
            "Rewrite this tweet draft in the voice defined by the guide below. "
            "Rules from the guide are hard rules (sentence case, no hashtags, no "
            "emoji, receipts-first, never open with an ask, max 280 chars). "
            "Return ONLY the tweet text.\n\n"
            f"--- DRAFT ---\n{draft}\n\n--- CONTEXT: today's best transcript line ---\n{hook}\n\n"
            f"--- VOICE GUIDE ---\n{guide.read_text()[:8000]}"
        )
        try:
            out = subprocess.run(["claude", "-p", prompt], capture_output=True,
                                 text=True, timeout=120)
            if out.returncode == 0 and out.stdout.strip():
                draft = out.stdout.strip()[:280]
                source = "claude"
        except subprocess.TimeoutExpired:
            pass

    (outbox / "tweet.txt").write_text(draft + "\n")
    return {"report": {"source": source, "chars": len(draft)}}
