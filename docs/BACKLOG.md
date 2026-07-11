# Upgrade Backlog — ranked, receipts required

Synthesized from four research sweeps (LANDSCAPE.md, CRAFT.md, CREATORS.md,
TECH.md — all sourced). Rule: ship down the list in order of impact/effort;
every shipped item gets a build-log entry; anything that doesn't survive
contact with real footage gets killed with reasons.

Status: ✅ shipped · 🔨 building · ⬜ queued · 🔬 needs validation · 💰 paid option

## Wave 0 — already shipped
- ✅ LLM Director: story arcs + montage across clips + footage rejection with reasons (research's #1-ranked architecture)
- ✅ Kinetic word-by-word captions, active-word highlight, safe-zone placement
- ✅ Jump-cut tightening (word-gap dead-air removal, >0.6s cut)
- ✅ Punch-in alternation (1.12x every other cut)
- ✅ Music beds w/ sidechain ducking, licensed pool, attribution tracking
- ✅ Hook overlay cards (first 4s)
- ✅ Drive loop (phone → inbox → edit → outbox → phone)
- ✅ Learning flywheel (candidates logged, feedback CLI, gated trainer)

## Wave 1 — senses + polish (shipping now)
- ✅ Audio energy curve (ffmpeg+numpy RMS) — segments carry real loudness; director opens on energy, not text guesses (TECH #1)
- ✅ Director self-review pass — plan critiqued and revised before render (video-use pattern, LANDSCAPE #2-OSS)
- ✅ Finishing grade — hqdn3d + eq contrast/sat + unsharp; compressed phone footage reads "produced" (CRAFT §5)
- ✅ Re-hook-every-8s + never-end-on-outro rules in director prompt (CREATORS §2)

## Wave 2 — the director gets eyes and reactions
- ⬜ YAMNet audio events: laughter/cheer/applause beats fed to the director (TECH #5 — street content lives on reactions the transcript can't see)
- ⬜ Gemini Flash-Lite low-res vision pass (~$0.02-0.11 per day of footage): 1 frame per segment described to the director (TECH #6)
- ⬜ Filler-word removal ("um", "like") via word timestamps (TECH #3)
- ⬜ Shot-boundary snapping (PySceneDetect AdaptiveDetector) so cuts never land mid-pan (TECH #4)

## Wave 3 — craft moves (all ffmpeg-native, CRAFT §7)
- ⬜ J/L cuts: audio leads video by 2-6 frames on segment joins
- ⬜ Speed ramps on walking/b-roll segments (setpts + atempo)
- ⬜ Whoosh/pop SFX on punch-ins and reveals (free SFX pool, same licensing rules as music)
- ⬜ Beat-synced music: cut points snap to beat grid; music drop on the payoff
- ⬜ Freeze-frame + text card on the single payoff moment
- ⬜ Silence-as-emphasis: kill the music for 0.5s on the reveal

## Wave 4 — reframe + format engine
- ⬜ Speaker-tracking 9:16 auto-reframe (YOLO+MediaPipe) — no more center-crop decapitation (TECH #7)
- ⬜ Format templates from CREATORS §7: numbered series ("First wallet in every state" etc.), the director picks a format per short
- ⬜ Multi-platform variants: X-native vs TikTok-native caption styles per output
- 💰 ZapCap API ($0.10/min) as alternative caption/b-roll finisher — A/B against our Pillow captions before paying
- 💰 Reap.video ($9.99/mo) as fallback assembler — only if our director plateaus

## Wave 5 — the learning loop closes
- ⬜ Post-performance ingestion (views/likes per short) weights the selector AND the director prompt
- ⬜ Director A/B: two plans per day, Neo picks, disagreement becomes training data
- ⬜ Frame-interest scoring for thumbnail/cold-open choice (CLIP via MLX)

## Explicitly rejected (with reasons — KILL_LIST discipline)
- ❌ OpusClip/Klap/Vizard/Submagic as assemblers — they clip ONE long video; our problem is assembling MANY short clips (LANDSCAPE §1)
- ❌ MoneyPrinterTurbo/ShortGPT — stock-footage generators, can't edit real footage (LANDSCAPE §2)
- ❌ Google Photos API as source — 2025 lockdown + transcoded quality
- ❌ librosa dependency — brew-python conflict; ffmpeg+numpy RMS does the same job with zero deps
