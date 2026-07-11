# Giving the Director Senses — CV & Audio Building Blocks (2026)

**The problem:** `director.py` reads only the transcript. It is *blind and deaf* — it
can't tell an on-screen laugh from a mumble, a locked shot from a whip-pan, a face
from a phone screen, or a dead pause from a punchline. This doc is the menu of
local-first (Apple Silicon Mac Studio) components that add **vision, audio
intelligence, and scene understanding** to the plan step. Every claim is sourced.
Companion to `LANDSCAPE.md` (which covers *products*; this covers *building blocks*).

---

## 1. Scene / shot detection

Snapping the director's cut points to real shot boundaries is the cheapest, highest-value
sense: it stops mid-motion cuts and gives per-shot units to score.

- **PySceneDetect** — OpenCV-based; multiple detectors (`ContentDetector` HSV-content,
  `AdaptiveDetector` rolling-average — best for handheld/moving footage, `HistogramDetector`,
  `ThresholdDetector` fades). Wraps ffmpeg for splitting. It's the **accuracy pick**: on the
  albanie shot-detection benchmark it slightly out-performed rivals on hard *sports/handheld*
  content at defaults ([benchmark](https://github.com/albanie/shot-detection-benchmarks),
  [scenedetect.com/features](https://www.scenedetect.com/features/)). Street-interview footage
  is handheld → use `AdaptiveDetector`.
- **ffmpeg `scdet`/`select='gt(scene,0.4)'` filter** — the **speed pick**: single native decode
  pass, no Python. Histogram-based benchmarks order raw throughput **ffmpeg > PySceneDetect >
  ffprobe** ([benchmark issue](https://github.com/Breakthrough/PySceneDetect/issues/7)). It only
  emits timestamps/scores — no shot database, no fade handling. All frame-diff detectors
  (both tools) struggle on **slow fades** ([benchmark](https://github.com/albanie/shot-detection-benchmarks)).
- **Recommendation:** PySceneDetect `AdaptiveDetector` for the offline plan (accuracy matters
  more than speed on ~20 min/day); it's already the scene stage inside the auto-reframe tool in §5.

## 2. Audio intelligence

The transcript throws away *how* something was said. These recover energy, reactions, and dead air.

- **Energy / excitement curve — `librosa.feature.rms`.** RMS energy = loudness/power over short
  frames; the standard cheap proxy for intensity and a documented input to broadcast "excitement
  curves" (crowd noise + up-tempo audio → high-excitement highlight)
  ([librosa docs](https://librosa.org/doc/main/generated/librosa.feature.rms.html),
  [excitement-curve patent](https://image-ppubs.uspto.gov/dirsearch-public/print/downloadPdf/11025985)).
  Pure-Python, CPU, faster than realtime. Feed the normalized curve to the director so it opens
  on the loudest/most-arresting second. **Essentia** (C++/Python) adds beat/onset/loudness (EBU R128)
  if we want music-aware pacing ([feature-extraction guide](https://rramnauth2220.github.io/blog/posts/code/200525-feature-extraction.html)).
- **Audio event detection (claps, shouts, cheers, car noise) — YAMNet or PANNs.**
  **YAMNet** (TF-Hub, MobileNet) predicts **521 AudioSet classes incl. Laughter, Applause,
  Cheering, Clapping, Shout, Vehicle** — CPU-realtime, trivial install
  ([TF tutorial](https://www.tensorflow.org/tutorials/audio/transfer_learning_audio),
  [real-time SED impl](https://github.com/robertanto/Real-Time-Sound-Event-Detection)).
  **PANNs** (CNN14, PyTorch, 527 classes) scores higher AudioSet mAP if we want accuracy over
  speed. These mark *reaction beats* — exactly the "payoff" moments street content lives on.
- **Laughter specifically** — dedicated models beat generic tagging: **omine-me/LaughterSegmentation**
  (Interspeech 2024, current SOTA) and the older **jrgillick/laughter-detection**
  ([2024 model](https://github.com/omine-me/LaughterSegmentation),
  [jrgillick](https://github.com/jrgillick/laughter-detection)). Or fold it into ASR with
  **FunAudioLLM/SenseVoice** — ASR + emotion + audio-event (incl. laughter) in one pass,
  **~15× faster than Whisper** ([SenseVoice](https://github.com/FunAudioLLM/SenseVoice)).
- **Silence / dead-air — `silero-vad`.** Millisecond-latency speech/non-speech classifier; WhisperX
  users report it **beats pyannote** as the VAD front-end
  ([whisperX-silero](https://github.com/lukaszliniewicz/whisperX_silero),
  [silero how-to](https://rajatpandit.com/agentic-ai/real-time-audio-vad/)). Gives clean
  trim points the raw transcript can't. `auto-editor` is the batteries-included CLI version for a
  first silence-cut pass.

## 3. Visual understanding — local

- **Frame interest / semantic scoring — CLIP / SigLIP.** Embed sampled frames, score against text
  prompts ("a person talking to camera", "a phone screen", "a blurry frame") via cosine similarity;
  or use the **SigLIP-based Aesthetic Predictor v2.5** (1–10 aesthetic score) to rank frames for
  thumbnails/cold-opens ([aesthetic-predictor-v2-5](https://github.com/discus0434/aesthetic-predictor-v2-5/)).
  **Apple Silicon reality:** PyTorch **MPS** is slow for SigLIP — SigLIP2-512 encoded 327 images in
  **28.9 s (ViT-B) / 91.7 s (ViT-L)** on an M1 Pro
  ([HF discussion](https://huggingface.co/visheratin/mexma-siglip2/discussions/2)). Prefer **MLX**,
  which runs ~50 % faster than llama.cpp on embedding/prefill-bound work on M-series and is the
  right backend here ([MLX embeddings study](https://contracollective.com/blog/local-embeddings-apple-silicon-nomic-bge-qwen3-m5-max-2026)).
  On a Mac Studio, sampling 1 frame/sec is fine; don't score every frame.
- **Face detection / tracking — MediaPipe vs InsightFace.** **MediaPipe BlazeFace** = ultrafast,
  6 landmarks, built for realtime; **InsightFace SCRFD** = heavier, more accurate on off-angle/small
  faces ([model comparison](https://denshub.com/en/face-detection-tracking-models/),
  [MediaPipe face detector](https://developers.google.com/mediapipe/solutions/vision/face_detector)).
  For street interviews (multiple faces, motion) SCRFD's accuracy is worth it; MediaPipe if speed wins.
  This is the input to auto-reframe (§5).
- **Blur / quality rejection — variance of Laplacian (OpenCV).** Convolve with Laplacian, take the
  variance; low variance = few edges = blurry. Threshold is dataset-specific (~50–100; tune on a few
  dozen sharp/blurry samples, take the 5–10th percentile of "sharp")
  ([PyImageSearch](https://pyimagesearch.com/2015/09/07/blur-detection-with-opencv/)). ~1 ms/frame,
  pure OpenCV. Use it to reject cold-open/thumbnail candidates before the expensive vision pass.

## 4. Visual understanding — API (the cheap "eyes")

The eyes are **not** the cost blocker — footage volume is tiny.

- **Gemini video understanding** — natively multimodal, samples video at **1 fps** by default.
  Token cost (from Google's docs): **~300 tokens/sec** at standard res (258/frame + 32/sec audio),
  or **~100 tokens/sec** with `media_resolution=low` (66/frame)
  ([video-understanding docs](https://ai.google.dev/gemini-api/docs/video-understanding)).
  **Gemini 2.5 Flash-Lite** input = **$0.10/1M tokens** (video), 50 % batch discount
  ([pricing](https://ai.google.dev/gemini-api/docs/pricing)).
  **Concrete $ for 1 h footage/day:**
  - Flash-Lite, low-res: 3600 s × 100 tok = 360k tok → **$0.036/day (~$1.1/mo)**; batch → **$0.018/day**.
  - Flash-Lite, standard-res: 1.08M tok → **$0.11/day (~$3.3/mo)**.
  - Gemini 3.1 Pro ($2/1M) low-res: **$0.72/day**; standard: **$2.16/day** — only if quality demands it.
- **Claude vision** — no native video; it ingests **sampled frames as images** billed as tokens
  (~1,300 tok per ~1 MP frame; formula tokens ≈ w×h/750). Opus 4.8 = $5/$25, Sonnet = $3/$15 per 1M
  ([Claude pricing](https://www.metacto.com/blogs/anthropic-api-pricing-a-full-breakdown-of-costs-and-integration)).
  Sampling **~200 keyframes/day** at ~1k tok = 200k tok → **$1/day Opus, $0.60 Sonnet**. So Claude is
  viable as the *reasoner over a handful of keyframes*, not a 1-fps pass.
- **Verdict:** run the vision pass on **Gemini Flash-Lite low-res** (cents/day), hand its per-clip
  visual summary + the transcript + audio-energy curve to Claude as the **edit reasoner**. This is the
  documented split (Gemini for cheap eyes, Claude for the plan) and it's a rounding error at our volume.

## 5. Auto-reframe (16:9 → 9:16 tracking the speaker)

How OpusClip/CapCut do it: 4-stage pipeline — **subject detection → tracking → crop-window
calculation → smoothing** — usually on MediaPipe face/pose, choosing stationary vs panning vs tracking
per shot ([how auto-reframe works](https://transcriptr.ai/blog/ai-auto-reframe-vertical-video),
Google's original **AutoFlip** ([research blog](https://research.google/blog/autoflip-an-open-source-framework-for-intelligent-video-reframing/))).

- **AutoFlip is dead** (MediaPipe no longer supports it). **Successors:**
  - **KazKozDev/auto-vertical-reframe** — best current OSS. Python 3.11+, runs **fully local, no cloud**.
    Pipeline: **PySceneDetect → YOLOv11-seg + ByteTrack → MediaPipe face/pose + saliency → subject-ranking
    model → smoothed pan/zoom path → ffmpeg 1080×1920**. Beta (v0.1.0, Apr 2026), 4 tuned presets
    ([repo](https://github.com/KazKozDev/auto-vertical-reframe)). **This is the drop-in reframe stage.**
  - **pyautoflip** — lighter pure-Python AutoFlip re-impl (InsightFace + MediaPipe saliency crop)
    ([pyautoflip](https://github.com/AhmedHisham1/pyautoflip)).
- **DIY ffmpeg crop-follow:** compute face-center per frame, then drive `crop@cam` x/y over time via
  **`sendcmd`** (offline scripted keyframes) + `zoompan` for push-ins
  ([sendcmd/dynamic crop](https://www.ffmpeglab.com/articles/ffmpeg-dynamic-runtime-commands.html)).
  Cheap, no ML, but you must smooth the path yourself (EMA/Kalman) or it jitters. Fine as a fallback;
  auto-vertical-reframe already does the smoothing.

## 6. Filler-word removal & tightening

- **How Descript does it:** ASR → word-level timestamps → flags `um, uh, like, you know, so, actually`
  → shows a reviewable list → deletes the word spans, with an **"avoid harsh cuts"** option that
  *skips* fillers it can't remove without clipping neighboring words (~85–90 % accurate)
  ([Descript help](https://help.descript.com/hc/en-us/articles/10164806394509-Filler-words),
  [Descript blog](https://www.descript.com/blog/article/how-to-remove-filler-words-but-know-which-to-keep)).
- **Open equivalent:** **WhisperX** gives accurate **word-level timestamps** (Whisper's own are
  unreliable; WhisperX force-aligns + VADs) ([WhisperX](https://github.com/lukaszliniewicz/whisperX_silero)).
  Then: regex the filler tokens → cut those exact word spans with ffmpeg. We already run transcription;
  this is a **free bolt-on** to the existing step.
- **Safe-trim heuristics (never cut):** never trim across a word boundary (leave ~40–80 ms pad, mirror
  Descript's harsh-cut guard); never remove a filler that carries meaning/beat ("*so*…" as a lead-in);
  don't stack a filler-cut on top of a scene cut (double discontinuity); keep intentional pauses that
  precede a punchline (cross-check the §2 energy curve before trimming a pause).

## 7. Integration ranking

| Capability | Best local tool | Install effort (macOS ARM) | Quality lift, street-interview | Build order |
|---|---|---|---|---|
| Audio energy / excitement curve | `librosa` RMS | Trivial (pip) | **High** — drives hook pick & pacing | **1** |
| Silence / dead-air trim | `silero-vad` (+`auto-editor`) | Trivial | High — tightens every clip | **2** |
| Filler-word removal | WhisperX word timestamps | Low (already transcribing) | High — cheap polish | **3** |
| Shot-boundary snapping | PySceneDetect `AdaptiveDetector` | Trivial | Med-High — kills mid-motion cuts | **4** |
| Audio events (laugh/cheer/clap) | YAMNet (or SenseVoice) | Low (TF-Hub) | High — finds reaction/payoff beats | **5** |
| Cheap vision pass (director's eyes) | Gemini 2.5 Flash-Lite low-res | Low (API key) | **Very High** — director stops being blind | **6** |
| 9:16 speaker-tracking reframe | auto-vertical-reframe | Med (YOLO+MediaPipe+torch) | High — no decapitated 9:16 | **7** |
| Frame interest / blur rejection | Laplacian-var + CLIP via MLX | Med | Med — better cold-opens/thumbs | **8** |

Build order rationale: 1–4 are near-zero-cost CPU wins that plug into stages we already run
(transcribe/ffmpeg) and immediately improve pacing and cut quality. 5–6 are the actual *senses* — the
director starts reacting to laughter and to what's on screen. 7–8 are render-side polish; do them once
the plan quality is good, since a great reframe of a bad cut is still a bad cut.

---

### 5-line summary — the 3 highest-leverage senses to add first
1. **Hearing energy — `librosa` RMS excitement curve.** Cheapest win; lets the director open on the
   most-arresting second and vary rhythm instead of guessing from text.
2. **Hearing reactions — YAMNet audio-event detection** (Laughter/Cheering/Applause/Clapping from
   AudioSet, CPU-realtime). Street content lives on reaction beats the transcript can't see.
3. **Seeing at all — Gemini 2.5 Flash-Lite low-res vision pass** (~$0.02–0.11/day for 1 h footage).
   Turns the blind director into one that knows what's actually on screen; pair it with Claude as the
   edit reasoner. (Render-side, add **auto-vertical-reframe** next for non-decapitated 9:16.)
