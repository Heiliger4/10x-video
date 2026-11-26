# Experiments

Format: hypothesis → change → result → decision. Evidence is in `runs.jsonl`, `FAILURES.md` or the files named. Entries E1–E8 and E13–E18 are done; E9 is partly done (GPU cost measured, blind preference test not run); E10–E12 are planned and have no result yet.

## E1 — Can the free Gemini key cover every stage?
- **Hypothesis:** one Gemini key can do script, narration, keyframes and music, as last year's version of this challenge allowed.
- **Change:** smoke test calling `gemini-3.8-flash`, `gemini-3.8-flash-tts`, `gemini-3.1-flash-image`, `gemini-2.5-flash-image`, `lyria-3-clip-preview` once each (`pipeline/smoke_test.py`).
- **Result:** text and TTS work. Both image models and Lyria return 429 on the first call (0 free quota). The same held after switching to a second key.
- **Decision:** Gemini for narration only; open models for pictures and music.

## E2 — Which free route still serves FLUX?
- **Hypothesis:** FLUX.1 schnell is available through HF Inference Providers with a token that has inference permission.
- **Change:** tried `hf-inference`, `fal-ai`, `together`, `replicate`, `nebius` routes, then looked up the model's live provider mapping through the HF API.
- **Result:** `hf-inference` dropped FLUX (410). Only `fal-ai` and `wavespeed` serve it, and both need pre-paid credit. The official FLUX.1-schnell **Space** works through `gradio_client` at ~13 s per image, until the ZeroGPU daily limit (7 images). Cloudflare Workers AI works at 5.2 s median.
- **Decision:** Cloudflare first, the Space second (`PROVIDERS` in `pipeline/keyframes.py`).

## E3 — How long does the full script run?
- **Hypothesis:** at the brief's rule of thumb (2–2.5 words/s), 253 words is ~100–125 s.
- **Change:** generated scenes 1–2 with voice Charon and the style "calm, warm documentary narrator, unhurried".
- **Result:** 42 words / 22.7 s and 46 words / 27.9 s, so **1.75 words/s**, slower than the rule of thumb. The full narration measured 145.6 s.
- **Decision:** I chose to keep the full text (see DESIGN.md), so the film runs 150.6 s with the end card. 1.75 words/s is now the placeholder estimate in `narration.py`.

## E4 — Does a TTS model fallback keep the run alive when quota runs out?
- **Hypothesis:** the Flash-Lite TTS model has its own quota, so listing it second in `voice.models` lets the run finish.
- **Change:** ordered list `gemini-3.8-flash-tts`, `gemini-3.8-flash-lite-tts`, `gemini-3.1-flash-tts-preview`, `gemini-2.5-flash-preview-tts`.
- **Result:** s3, s5, s6 came from Flash-Lite (5.4 s median, faster than 3.8 Flash's 11.4 s); s4 still got through on 3.8 Flash. 0 placeholder scenes.
- **Open question:** whether the voice sounds the same across the two models. Needs a listening test.

## E5 — One square keyframe for both aspect ratios
- **Hypothesis:** a 1024² image with the subject centred can be cropped to both 16:9 and 9:16 without losing the subject, halving image generation.
- **Change:** every prompt ends with the style block's "subject centred in frame"; the shot stage crops the centre before zooming.
- **Result:** 13 of 14 shots worked in both crops. s1_2 lost Kalid's head in 16:9 (he filled the frame vertically).
- **Decision:** keep the approach; fix framing in the prompt (E6).

## E6 — Fixing a bad crop in the prompt, not in the edit
- **Hypothesis:** asking for a wide shot with "whole head and face visible and plenty of space above" fixes the s1_2 crop.
- **Change:** one prompt in `storyboard.json`.
- **Result:** the new keyframe shows Kalid's full head and face in the 16:9 frame (checked a frame at 16 s). Only s1_2's keyframe and its two clips regenerated.

## E7 — Do the caches regenerate only what changed?
- **Hypothesis:** changing one prompt and filling 7 missing keyframes regenerates exactly 8 keyframes and 16 clips.
- **Change:** ran `make film` after E6 and adding Cloudflare keys.
- **Result:** narration 6/6 cache hits; keyframes 7 hits + 8 generated; shots 12 hits + 16 rendered. Whole run 4 min 22 s. The log shows each hit.

## E8 — Two-pass loudness normalisation
- **Hypothesis:** two-pass `loudnorm` lands within 0.5 LU of −14 LUFS with true peak under −1 dB.
- **Change:** measure the premix, then apply with measured values and `linear=true`.
- **Result:** premix −20.4 LUFS → final −14.2 LUFS integrated (ebur128 on `film_16x9.mp4`). Sample peak −0.7 dBFS. True peak still needs checking.

## Planned (no result yet)
- **E9 — Ken Burns vs Wan 2.2 clip:** done in part, see E17 (cost and settings measured, both cuts built). Still to run: a blind preference test with 5 people on one shot (s2_2).
- **E10 — Score candidates:** 3 ACE-Step 1.5 candidates from the `music.caption`, listened to at low volume under the narration; record why one was chosen.
- **E11 — Character consistency:** count how many of Kalid's 5 shots read as the same boy to 3 viewers, before and after adding a reference image (FLUX.2 klein edit).

## E13 — Can Gemini Flash-Lite translate the narration into Amharic?
- **Hypothesis:** a Flash-class model translates 6 short scenes into natural spoken Amharic well enough to voice.
- **Change:** `pipeline/translate.py`, temperature 0.3, prompt asking for spoken storytelling Amharic and the spelling ካልዲ. 3.8 Flash was overloaded (503) and 3.5 Flash hit its 20/day cap, so all 9 entries came from **3.5 Flash-Lite**.
- **Result:** fluent on the surface but not usable as-is: **script contamination** in 2 of 6 scenes (Hebrew letters in "እየተרוጡ", Hindi "थकान", Arabic "ፍنجል"), and wrong words ("calf herder" ጥጃ ጠባቂ for goat herder, "hard to adapt to" ለመላመድ አስቸጋሪ for lush, "leaves" ኮባዎች for cups, an invented "like horses"). The title, tagline and disclaimer were fine.
- **Decision:** corrected the six scenes by hand (machine output kept as `machine_text` in `translations/am.json`), added a script check, and marked `reviewed: false` until a native speaker checks it. A lighter model is a real quality trade-off for low-resource languages, not just a speed one.

## E14 — How long does the same story run in Amharic?
- **Hypothesis:** Amharic narration runs about the same length as the English.
- **Result:** first run 159.0 s vs 145.6 s English (+9%), with an English "calm, warm Ethiopian storyteller, unhurried" instruction — which turned out to be read aloud (E16). Without any instruction: **112.2 s** (−23% vs English). The delivery instruction, not the language, was the main driver of length. Shot lengths are re-timed per language from the narration, so the pictures still land on the right lines.

## E15 — An original score composed in code instead of an AI music model
- **Hypothesis:** with Lyria paid-only and ACE-Step out of ZeroGPU quota, a code-composed score in the tizita scale, following the storyboard's cue list, is good enough to sit under narration.
- **Change:** `pipeline/score.py` (Karplus-Strong krar, pad Dm–Bb–Dm–Asus4, 3+3+2 hand-drum pattern in s2, s3, s5, theme at s1 and s6).
- **Result:** renders in 5.5 s, deterministic, no licence questions. Spectrogram confirms the structure (drum enters at 23 s, drops out at the monastery 73–99 s, theme returns at 121 s). Level-matched 12 LU under the voice and ducked (see FAILURES.md for the loudness fix). **Not yet judged by listeners**; compare against an ACE-Step candidate (E10) in a blind test.

## E16 — Does an English style instruction leak into non-English TTS?
- **Hypothesis:** prefixing Amharic text with an English delivery instruction steers the voice without being spoken (as it does for English).
- **Change:** transcribed the first 8 s of each Amharic clip and of English s1 and s4 with `gemini-3.5-transcribe`.
- **Result:** Amharic s1 spoke the instruction aloud ("Read this Amharic text as a calm, warm Ethiopian storyteller, unhurried."); 5 other Amharic scenes and the English scenes did not. So the leak is intermittent — one in six here — which is why an automatic check matters more than a one-time listen.
- **Decision:** no instruction for Amharic; a transcript check on every new narration clip that rejects leaks (`narration.py: transcribe`, `leaked`). A native-language instruction is a possible next experiment.

## E17 — Can a free Kaggle T4 turn the keyframes into real video with Wan 2.2?
- **Hypothesis:** Wan2.2-TI2V-5B image-to-video runs on a free Kaggle T4 x2 and gives usable 2-second clips at 704 px.
- **Change:** `kaggle/wan_clips.ipynb`: 14 keyframes plus a motion prompt per shot; first at 704 px / 49 frames / 25 steps with model offload.
- **Result:** the model loaded in about 287 s but every shot ran out of GPU memory (see FAILURES.md); the first zip held only `timings.json`. A rewritten notebook steps down through smaller settings and falls back to sequential offload. What worked for all 14 shots: **480 px, 33 frames (1.4 s), 25 steps**, about **5.5 GPU minutes per clip, 77.0 GPU minutes in total**; 23 attempts failed before that.
- **Decision:** keep both cuts side by side. `make film` builds the pan/zoom cut (sharper, 1024 px pictures); `make film-wan` builds the Wan cut (real motion, softer at 480 px, each 1.4 s clip played forward then backward to fill the shot). Same narration, score and subtitles, so only the picture differs.
- **Not tested:** whether viewers prefer one cut (E9, open).

## E18 — Does a dedicated Amharic voice fix the pronunciation?
- **Hypothesis:** Gemini TTS is a general model and mispronounces Amharic; a neural voice trained for Amharic reads the same text more naturally.
- **Change:** made samples of scenes 1 and 4 with Gemini (current), Microsoft am-ET-AmehaNeural (male) and am-ET-MekdesNeural (female) through the edge-tts library, rate -8 percent. I listened as a native speaker (the text itself had already been judged good).
- **Result:** Ameha chosen. Narration for Amharic now comes from `synth_edge()` in `pipeline/narration.py`, set per language by `voice.engine_by_lang` in `storyboard.json`; English stays on Gemini. Amharic speech is 103.7 s (Gemini: 108.2 s).
- **Caveats:** edge-tts is an unofficial client of Microsoft's Edge read-aloud service, so it could change or be blocked; the official route for the same voices is Azure Speech (free tier 500,000 characters a month, needs an account). The Amharic voice is now male in both languages. Needs re-testing with the original five listeners.
