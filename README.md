# BASED Content Pipeline

Drop a day of raw footage into a folder. Get back an edited video, captioned
clips, a titled thumbnail, and a tweet draft — ready to review and post.

Built in the open by [@DevBasedSolana](https://twitter.com/DevBasedSolana) for
the onboarding road trips (46 states, 1,000+ people onboarded face to face).
The goal: shoot all day, drop the SD card at night, wake up to a cut.

**Status: v0 — working skeleton, honest about its limits.** The edit decisions
are heuristics (loudness + speech density), not taste. It gets you from raw
footage to a reviewable draft; it does not replace an editor yet. Build log:
[voliaventures.com/devbased/pipeline](https://voliaventures.com/devbased/pipeline)

## What it does

```
drop-folder/2026-07-11/          →   output/2026-07-11/
  clip001.mp4                          daily-cut.mp4        (edited, captions burned)
  clip002.mp4                          shorts/short-1.mp4   (9:16 vertical clips)
  interview.wav                        thumbnail.png        (best frame + title)
  ...                                  tweet.txt            (draft in your voice)
                                       transcript.srt       (full day, timestamped)
                                       report.json          (what it did and why)
```

## Requirements

- macOS or Linux
- [ffmpeg](https://ffmpeg.org) (`brew install ffmpeg`)
- [OpenAI Whisper CLI](https://github.com/openai/whisper) (`pip install openai-whisper`) — models download automatically on first run
- Python 3.10+ with Pillow (`pip install pillow`)

No cloud APIs required. Everything runs on your machine. Optionally, if you
have the [Claude Code CLI](https://claude.com/claude-code) installed, pass
`--ai` and the tweet draft gets punched up by a real model using your voice
guide instead of the template.

## Quick start

```bash
git clone <this-repo>
cd based-content-pipeline
cp config.example.toml config.toml   # edit: your title style, aspect, voice guide path
python3 pipeline.py /path/to/drop-folder/2026-07-11
```

Output lands in `output/<folder-name>/`. Review, tweak, post. The pipeline
never posts anything on its own — you are always the last step.

### Watch mode (the real dream)

```bash
./watch.sh /path/to/drop-folder
```

Uses `fswatch` to run the pipeline automatically whenever a new day-folder
finishes copying. Drop the card, walk away.

## How it works (the teaching part)

1. **Ingest** (`steps/ingest.py`) — probes every video/audio file with ffprobe,
   normalizes audio loudness (EBU R128), orders by creation time.
2. **Transcribe** (`steps/transcribe.py`) — Whisper over the full day, one SRT +
   word-level JSON. This transcript drives everything downstream.
3. **Select** (`steps/select.py`) — scores every transcript segment: speech
   density (words/sec), audio energy, and keyword hits you configure (for us:
   "wallet", "first time", "Phantom", state names). Silence and dead air are
   dropped via ffmpeg `silencedetect`. Top segments become the cut list.
   *v0 honesty: this is a heuristic, not a model. It finds moments where
   someone is excited and talking fast — which on the road is usually the
   moment a first wallet opens.*
4. **Edit** (`steps/edit.py`) — ffmpeg cuts the selected ranges, concatenates,
   burns captions from the SRT, and renders a second pass of 9:16 verticals
   for the top 1–3 moments.
5. **Thumbnail** (`steps/thumbnail.py`) — grabs the frame at the highest-scoring
   moment, overlays your title text and brand strip with Pillow.
6. **Tweet** (`steps/tweet.py`) — drafts the post: hook pulled from the
   transcript's strongest line, plus your standing receipts from config.
   With `--ai`, your local Claude CLI rewrites it against your voice guide.

Every step writes what it did (and every ffmpeg command it ran) to
`report.json`, so you can learn the tools by reading what the pipeline
actually executed on your own footage.

## Config

See `config.example.toml`. The interesting knobs:

- `keywords` — words that mark a moment as interesting for YOUR content
- `max_cut_minutes` — target length of the daily cut
- `shorts_count` — how many vertical clips to render
- `voice_guide` — path to a markdown file describing your writing voice
  (used by `--ai` tweet drafting)
- `title` / `brand` — thumbnail text

## Roadmap (no promises, watch the ledger)

- [x] Music bed with auto-ducking under speech (sidechain compression, shipped v0)
- [x] Caption burn without libass — Pillow-rendered overlay fallback works on any ffmpeg build
- [ ] Scene detection so cuts land on camera changes, not mid-pan
- [ ] Speaker diarization (who's talking) for interview footage
- [ ] A real learned model for moment selection, trained on which clips
      actually performed — same philosophy as the trading model: log
      everything, learn from receipts

## License

MIT. Take it, fork it, onboard people with it.
