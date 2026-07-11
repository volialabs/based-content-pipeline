# The Craft of the Cut — Mechanical Editing Techniques

What skilled human editors do frame-by-frame that automated pipelines miss. This is the
layer *below* the LLM director: once the story beats are chosen, this is the mechanical
finish that makes an edit *feel* professionally cut. Companion to `RESEARCH.md` (hooks,
captions, pacing strategy) and `LANDSCAPE.md` (tooling). Input assumed: street-interview
crypto-onboarding footage, 9:16, **zero emoji** brand. Every claim carries a source.

---

## 1. Cutting technique

The single biggest "amateur tell" is cutting on silence. Pros cut on sound and motion.

- **J-cut and L-cut (split edits) are the core dialogue move.** A **J-cut** brings the
  *next* speaker's audio in *before* their picture — the viewer hears the reply while still
  watching the first speaker, so they anticipate the cut. An **L-cut** holds the *previous*
  speaker's audio *under* the new picture — used to stay on a reaction shot. Both beat hard
  cuts because they preserve continuity without a transition effect. ([Wikipedia J-cut](https://en.wikipedia.org/wiki/J_cut), [StudioBinder](https://www.studiobinder.com/blog/how-to-edit-a-dialogue-scene/), [Epidemic Sound](https://www.epidemicsound.com/blog/j-cuts-and-l-cuts/)) For street interviews: J-cut the interviewee's answer in under the tail of the question; L-cut the questioner's voice over the answerer's reaction face. Practical overlap is ~**2-6 frames (roughly 80-200ms at 30fps)** of audio lead — enough to register, short enough to stay tight.
- **Cut on action, not between it.** Match a movement across the cut (hand rising, head
  turning) so the motion carries the eye over the splice and hides it. Reaction shots are
  the natural home for split edits. ([StudioBinder](https://www.studiobinder.com/blog/how-to-edit-a-dialogue-scene/))
- **Cut on the word, not the breath.** Land each cut on an emphasis word so the rhythm
  tracks speech. Do **not** cut all breaths flat — removing every breath makes dialogue feel
  unnatural; instead lower the breath's volume or ride an already-occurring breath into the
  next word. Words ending in "T"/"K" need a short curved fade so you keep the consonant but
  drop the trailing air. ([Audiokids](https://audiokids.it/dialogue-audio-editing-tips-and-tricks/), [Pacific Content](https://pacific-content.com/editing-um-dialogue/))
- **The "remove every pause" school (Hormozi/MrBeast).** Hormozi-style: average shot length
  **1-3s**, jump cuts between two slightly different framings, **all pauses / filler words /
  dead air removed**, each cut landing on an emphasis word. Dead air is treated as the
  retention killer. ([increditors](https://increditors.com/an-ultimate-guide-to-alex-hormozi-ali-abdaal-and-mr-beast-video-editing-style-and-methods/), [Joyspace](https://joyspace.ai/hormozi-editing-style-2026-analysis))
- **The counter-trend (breathing room).** As of 2024 MrBeast himself told creators to *stop*
  the machine-gun cutting — he slowed videos down, let scenes breathe, and leaned into
  storytelling. ([Tubefilter](https://www.tubefilter.com/2024/03/04/mrbeast-editing-style-number-of-cuts-per-video/)) Reconcile the two: **strip dead air and filler, but keep the beats of genuine emotion/reaction intact.** A held reaction face is content, a held "um" is not.
- **Opening cadence.** After the hook, cut every **3-5s**, but front-load **micro-cuts of
  0.4-1.2s in the first 2-3 shots** to "wake" the scroller. ([Vibesdrop](https://vibesdrop.com/sequencing-techniques-short-form-videos/))

---

## 2. Punch-ins and movement

Static talking-head shots die. Motion is what keeps a single-camera interview alive.

- **The "Hormozi Pulse" / punch-in alternation.** Slowly push in on the speaker during a
  serious/important line, then cut *out* to a wider framing to reset — mimicking how a
  listener leans in. Alternate the two framings on jump cuts so every cut also changes
  scale. ([increditors](https://increditors.com/an-ultimate-guide-to-alex-hormozi-ali-abdaal-and-mr-beast-video-editing-style-and-methods/), [choppity](https://www.choppity.com/tools/recreate-video-editing-style/alex-hormozi/))
- **How much zoom.** A punch-in that reads as "produced" without looking like a crop is
  roughly **+8-20%** scale (1.08x-1.20x). Instant step-in on an emphasis word; slow drift
  (Ken Burns) of ~0.1%/frame for a sustained serious beat. Keep the crop centered on the
  face/eyes.
- **Digital zoom in ffmpeg (`zoompan`).** Pre-scale higher, then ramp zoom. Instant punch is
  a hard scale change on a cut; a drift is `z='min(zoom+0.0008,1.2)'` centered with
  `x=iw/2-(iw/zoom/2):y=ih/2-(ih/zoom/2)`. Pre-`scale` to a large intermediate to avoid
  jitter. ([Creatomate](https://creatomate.com/blog/how-to-zoom-images-and-videos-using-ffmpeg), [OSTechNix](https://ostechnix.com/zoom-in-and-zoom-out-videos-using-ffmpeg/))
- **Whip / shake transition.** Blurry whip pans are the cheapest high-energy transition and
  need no plugin — a fast directional motion-blur smear on the last ~3-5 frames of clip A
  matched to the first ~3-5 of clip B. ([PremiumBeat](https://www.premiumbeat.com/blog/create-seamless-transitons-whip-pan/)) ffmpeg-approximate with a short `tblend`/`gblur` ramp plus a `crop` x/y jitter for the "shake." Reserve for topic changes, not every cut.
- **Speed ramps.** 1.5x-3x works to compress low-information motion (walking to the next
  person, B-roll establishing) while keeping it watchable; 1.5x = `setpts=0.667*PTS`, 2x =
  `setpts=0.5*PTS` (pair with `atempo=2.0` or audio drifts — ffmpeg won't warn you).
  Variable ramps via `setpts='if(lt(T,5),2,1)*PTS'`. ([RenderIO](https://renderio.dev/blogs/ffmpeg-speed-up-video/), [ffmpeg-cookbook](https://ffmpeg-cookbook.com/en/articles/change-video-speed/)) Never speed-ramp the payoff line — speed the connective tissue, not the point.

---

## 3. Sound design

Sound is half the professional feel and the half automated pipelines most often skip.

- **SFX conventions.** Viral shorts lean on three sound families: **whoosh/swoosh** on
  transitions and text entrances, **risers** building into a reveal, and **pops/ticks** on
  word or graphic entrances. Editors use short "screen-cleaner" whooshes for vlog-style cuts
  and longer swelling whooshes for bigger transitions. ([SoundDino](https://sounddino.com/en/effects/whoosh-transition/))
- **Where to source free/royalty-free.** Pixabay (whoosh, swoosh, riser — CC0-style),
  Mixkit (42 free transition SFX), Uppbeat, Film Crux (22-pack of free whooshes). ([Pixabay whoosh](https://pixabay.com/sound-effects/search/whoosh/), [Pixabay riser](https://pixabay.com/sound-effects/search/riser/), [Mixkit](https://mixkit.co/free-sound-effects/transition/), [Film Crux](https://www.filmcrux.com/free-whoosh-transition-sound-effects)) Build a small local SFX library and trigger by event type.
- **The audio "reset" on cuts (ducking).** Duck the music/ambient bed whenever the voice is
  active so dialogue always sits on top — critical on phone speakers where muddy audio is
  instantly noticeable. Tune duck depth, attack, release, threshold. ([OpenClip](https://openclip.app/learn/audio-ducking), [Boris FX](https://borisfx.com/blog/what-is-audio-ducking-and-how-is-it-used/)) ffmpeg: `sidechaincompress` with the voice as the key input.
- **Silence as emphasis.** A beat of silence *after* a hook or dramatic reveal creates
  tension — the deliberate absence of sound is a tool, not a gap to fill. ([mytasker](https://mytasker.com/blog/the-complete-guide-to-sound-design-for-video-creators))
- **Music drops timed to reveals.** A "drop" = abrupt removal of beat/bass before it returns;
  land the return (or the cut) on a drum hit. Cutting picture on the beat makes the whole
  edit feel intentional and meticulous. ([Vibesdrop](https://vibesdrop.com/sequencing-techniques-short-form-videos/), [unison](https://unison.audio/audio-ducking/)) For a payoff, drop the music out under the setup line and slam it back on the answer.

---

## 4. Text and graphics beyond captions

Captions are covered in `RESEARCH.md §2`. This is the *emphasis* graphics layer — and
because the brand uses **zero emoji**, every convention below is the non-emoji equivalent.

- **Arrow / circle callouts.** Draw the eye to a specific object or reaction (a face, a chart,
  a wallet balance) with an animated arrow or hand-drawn circle. This replaces the emoji
  pointer. Implement as a Pillow/PNG overlay with a short scale-in.
- **Freeze-frame + text moments.** Hold a single frame while a text card lands — used for a
  punchline, a name/label, or a "let that sink in" beat. Freeze via ffmpeg `tpad` (clone last
  frame) or hold+overlay; pair with a whoosh or pop on the text entrance.
- **Progress hooks ("wait for it").** An open-loop text overlay plus a near-full progress bar
  answers "how long is this?" and nudges completion; reported **+15-30% completion**, and open
  loops **+32% watch time**. ([subtitlebee](https://subtitlebee.com/blog/8-reasons-why-having-a-progress-bar-in-your-videos-increase-video-watch-retention/), [Retention Rabbit](https://www.retentionrabbit.com/blog/youtube-hook-strategy-to-keep-viewers-watching)) Non-emoji forms: a thin progress bar burned along the top, or a plain "WAIT FOR IT" / countdown text card.
- **Emphasis word pops / keyword highlight.** Beyond the caption track, key nouns can slam in
  bigger/colored on the emphasis word (this is the Hormozi keyword-highlight extended to
  standalone graphics). ([Ascynd](https://ascynd.io/en/blog/hormozi-captions))
- **Emoji substitutes generally.** Where entertainment editors would drop a reaction emoji,
  substitute: an arrow/circle, a bold one-word text stab (e.g. "$0."), a freeze-frame, or a
  SFX sting. Same job (direct attention / punctuate), on-brand.

---

## 5. Color and polish

Quick moves that read "produced" on compressed phone footage. Chain in one ffmpeg pass.

- **Contrast + saturation lift.** A high-contrast cinematic starting point:
  `eq=contrast=1.2:brightness=-0.05:saturation=1.1`. ([Zencopa](https://zencopa.com/learn/ffmpeg-video-color-grading-and-filters-tutorial)) Brightness -1..1, contrast 0..3, saturation 0..3.
- **Sharpening for compressed sources.** `unsharp=5:5:0.8` (radius:radius:strength) recovers
  detail lost to phone-cam softness and platform re-compression. Keep strength ≤1.0 or edges
  crunch. ([Zencopa](https://zencopa.com/learn/ffmpeg-video-color-grading-and-filters-tutorial), [Freddy Ho](https://www.freddyho.com/2024/12/ffmpeg-enhance-video-quality.html))
- **Noise reduction before sharpen.** Low-light phone footage: `hqdn3d` first, then `unsharp`,
  so you don't sharpen the noise. Full chain order: `scale → hqdn3d → eq → unsharp`. ([Zencopa](https://zencopa.com/learn/ffmpeg-video-color-grading-and-filters-tutorial))
- **Vignette.** `vignette` gently darkens the edges and pulls the eye to center — a cheap
  "cinematic" cue that reads well on a phone. ([Zencopa](https://zencopa.com/learn/ffmpeg-video-color-grading-and-filters-tutorial))
- **LUTs for a consistent look.** A `.cube`/HALD-CLUT LUT applied via `lut3d` gives every clip
  the same grade — the fastest way to make dozens of separately-shot clips feel like one
  produced piece. ([Gabor Heja](https://gabor.heja.hu/blog/2024/12/10/using-ffmpeg-to-color-correct-color-grade-a-video-lut-hald-clut/)) Pick one house LUT and apply pipeline-wide.

---

## 6. Structure formulas (street-interview specific)

Documented beat templates. Timings are the seconds each beat should occupy.

- **Hook-Body-Payoff (the base).** Hook **1-3s** (bold claim / surprising result), Body 1
  **5-10s** (setup), Body 2 **5-10s** (more value), Body 3 **5-10s** (build to peak), Payoff
  **3-5s** (deliver on the hook). Total **20-40s**. ([Socialync](https://www.socialync.io/blog/short-form-video-structure-guide-2026), [Vibesdrop](https://vibesdrop.com/sequencing-techniques-short-form-videos/))
- **For reveals/demos (Hook-Escalation-Payoff).** Grab attention, raise stakes with
  micro-evidence, deliver the result. ([Vibesdrop](https://vibesdrop.com/sequencing-techniques-short-form-videos/))
- **Street-interview beat map (applying the above to on-the-street footage):**
  - **0-3s — cold open on the best answer.** Lead with the single most surprising/funny/
    confident soundbite across ALL clips, not the first question. Visual hook + verbal hook
    stacked (see `RESEARCH.md §1`). Bold ≤7-word text claim on frame.
  - **3-8s — the question / setup.** Now show what was asked, so the opener pays context.
    Punch-in on the interviewer or a wide of the scene.
  - **8-20s — escalation across people.** Cut between 2-4 respondents, each a jump-cut with a
    scale change, building from weakest to strongest take. Micro-cuts, ducked music bed.
  - **20-30s — payoff / turn.** The best reaction, the reveal, or the funniest wrong answer.
    Music drop out then back; freeze-frame + text card optional.
  - **Close.** End on the strongest line or a loop-back to the hook; no logo outro.
- **Retention stakes.** ~85% of virality is decided by 3s retention; scroll decision lands in
  ~1.5s — which is *why* the best answer goes first, not chronologically. ([Vibesdrop](https://vibesdrop.com/sequencing-techniques-short-form-videos/), and `RESEARCH.md §1`)
- **Order by beat, not by source clip.** The assembler must pick the best take of each beat
  across many clips and order chronologically *by beat* — the core cross-clip move (see
  `LANDSCAPE.md`, browser-use/video-use). ([video-use SKILL.md](https://github.com/browser-use/video-use/blob/main/SKILL.md))

---

## 7. Implementability table

Rating each technique by what it needs today. ffmpeg filter named where one does it.

| Technique | Level | How / ffmpeg filter |
|---|---|---|
| L-cut / J-cut (audio lead/lag) | **ffmpeg-only** | Offset audio vs video on the concat; overlap 2-6 frames. `adelay` / trim audio & video streams separately |
| Cut on emphasis word | **ffmpeg + transcript** | Word-level timestamps (ElevenLabs/Whisper) drive `trim`/`atrim` cut points |
| Remove pauses / filler | **ffmpeg + VAD** | Silence detect (`silencedetect`) → trim; or transcript gap removal |
| Punch-in (instant) | **ffmpeg-only** | Hard `scale`/`crop` step change on cut (1.08-1.20x, centered) |
| Punch-in drift (Ken Burns) | **ffmpeg-only** | `zoompan z='min(zoom+0.0008,1.2)'` centered |
| Framing alternation on jump cut | **ffmpeg-only** | Alternate two `crop` rects per cut |
| Whip / shake transition | **ffmpeg-only (approx)** | `gblur`/`tblend` ramp + `crop` x/y jitter over 3-5 frames |
| Speed ramp 1.5-3x | **ffmpeg-only** | `setpts=0.5*PTS` + `atempo=2.0`; variable via `setpts=if(...)` |
| Whoosh / riser / pop SFX | **ffmpeg-only** | Local SFX library + `amix`/`adelay` triggered by event |
| Audio ducking (reset on cut) | **ffmpeg-only** | `sidechaincompress` keyed off voice track |
| Silence-as-emphasis beat | **ffmpeg-only** | Insert `apad`/silence segment after hook/reveal |
| Beat-synced cuts / music drop | **ffmpeg + beat detect** | Beat times (aubio/librosa) snap cut points; mute/unmute bed |
| Burned captions (word-by-word) | **ffmpeg or Pillow** | `ass`/`subtitles` filter (styled ASS) — see RESEARCH.md |
| Arrow / circle callout | **Pillow overlay** | Render PNG, `overlay` with scale-in enable window |
| Freeze-frame + text card | **ffmpeg + Pillow** | `tpad`/frame clone hold + `overlay` text PNG |
| Progress bar / "wait for it" | **ffmpeg or Pillow** | `drawbox` animated width, or PNG strip overlay |
| Emphasis word pop graphic | **Pillow overlay** | Timed PNG `overlay`, scale-in on word |
| Contrast / saturation grade | **ffmpeg-only** | `eq=contrast=1.2:brightness=-0.05:saturation=1.1` |
| Sharpen compressed footage | **ffmpeg-only** | `unsharp=5:5:0.8` |
| Noise reduction | **ffmpeg-only** | `hqdn3d` (before unsharp) |
| Vignette | **ffmpeg-only** | `vignette` |
| House LUT (consistent look) | **ffmpeg-only** | `lut3d=house.cube` |
| Best-take selection across clips | **needs ML/LLM** | Director scores takes; not a filter |
| Story-arc ordering by beat | **needs ML/LLM** | Director job (see LANDSCAPE.md) |
| Auto reframe / face-track crop | **needs ML** | Face detect → dynamic `crop` x/y keyframes |

---

*Written 2026-07-11. The high-leverage insight: the "produced" feel is mostly ffmpeg-native
(split edits, punch-ins, ducking, SFX, grade, LUT) — only best-take selection, arc ordering,
and face-tracking genuinely need ML. The director already does the ML half; this doc is the
mechanical half it should be driving.*
