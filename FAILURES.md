# Failures

Each entry: what broke, what I tried, what fixed it (or the workaround). Evidence lines are in `runs.jsonl`.

## 2026-11-25 — Gemini image and music models blocked on the free tier
- **Broke:** `gemini-3.1-flash-image`, `gemini-2.5-flash-image` (Nano Banana) and `lyria-3-clip-preview` return 429 "exceeded your current quota" on the first call.
- **Tried:** two image models and one music model; all fail the same way.
- **Workaround:** keyframes must come from open models (FLUX via Hugging Face or Cloudflare Workers AI, or Kaggle). Music must come from ACE-Step on Kaggle/Colab.

## 2026-11-25 — `gemini-3.8-flash` "high demand" (503) on first call
- **Broke:** first text call failed with "model is currently experiencing high demand".
- **Fix:** retry with backoff succeeded on the next attempt; `gemini-3.5-flash` works as a fallback. `common.gemini()` retries up to 3 times.

## 2026-11-25 — Gemini TTS returns WAV, not raw PCM
- **Broke:** I assumed raw 24 kHz PCM (as older docs say) and re-wrapped it, which treated the 44-byte RIFF header as audio.
- **Fix:** `common.save_speech()` checks for a `RIFF` header and only re-wraps true raw PCM.

## 2026-11-25 — Gemini TTS free tier is only 10 requests per day
- **Broke:** after the smoke tests and two narration scenes, `gemini-3.8-flash-tts` returned 429: `generate_content_free_tier_requests, limit: 10`, retry in ~4h37m.
- **Lesson:** narration must be cached per shot by input hash and never regenerated unless its text/voice changes. One call per scene (6) fits the daily budget; one call per shot (8–12) barely does. Probes and smoke tests burn the same quota.
- **Next:** check whether `gemini-3.8-flash-lite-tts` / `gemini-3.1-flash-tts-preview` have separate daily quotas.

## 2026-11-25 — Hugging Face token lacks Inference Providers permission
- **Broke:** FLUX.1-schnell, FLUX.2-klein-4B and SDXL via `router.huggingface.co/hf-inference` all return 403 "does not have sufficient permissions to call Inference Providers".
- **Fix needed:** a fine-grained HF token with "Make calls to Inference Providers" enabled.

## 2026-11-25 — Script runs long
- Story narration is 253 words. Measured pace with voice Charon, "calm, unhurried": scene 1 = 42 words / 22.7 s, scene 2 = 46 words / 27.9 s (≈1.75 words/s). At that pace the full script is ~145 s, well over the 60–90 s target.

## 2026-11-25 — Narration served by two different TTS models
- **Broke:** `gemini-3.8-flash-tts` hit its daily quota mid-run. The narration stage fell back to `gemini-3.8-flash-lite-tts` (separate quota) for s3, s5 and s6; s4 still came from 3.8 Flash.
- **Risk:** the same voice name (Charon) may sound slightly different across the two models. Needs a listen. To regenerate on one model, delete `outputs/narration/cache/<scene>_*.wav` for those scenes once the quota resets.

## 2026-11-25 — Hugging Face: hf-inference dropped FLUX; free credits exhausted
- **Broke:** with the new token, `hf-inference` returns 410 "model deprecated" for FLUX.1-schnell. The model is now only on `fal-ai` and `wavespeed`, and both return "Purchase pre-paid credits" (free monthly credit already used).
- **Workaround:** the official `black-forest-labs/FLUX.1-schnell` Space through `gradio_client` (ZeroGPU). ~13 s per 1024² image.

## 2026-11-25 — ZeroGPU daily limit after 7 images
- **Broke:** after 7 keyframes the Space returned "You have exceeded your ZeroGPU runs limit".
- **Workaround:** keyframes stage falls back to labelled placeholder cards (not cached), so the film still renders and the next run fills in only the missing shots. Real images are cached by hash, so the 7 done are never regenerated.
- **Next:** Cloudflare Workers AI as a second free provider (`CF_ACCOUNT_ID`, `CF_API_TOKEN`), or wait for the ZeroGPU reset.

## 2026-11-25 — Cloudflare FLUX.1 schnell rejects `seed`
- **Broke:** Workers AI returned `AiError: Bad input ... '/seed' not allowed` (code 5006).
- **Fix:** dropped `seed` from the Cloudflare call. Shots made there are not seed-reproducible; reproducibility comes from the hash-keyed cache in `outputs/keyframes/cache/` instead. Shots s1_2 and s4_1–s6_2 come from Cloudflare, s1_1 and s2_1–s3_2 from the HF Space (both FLUX.1 schnell).

## 2026-11-25 — s1_2 cut off Kalid's head in the 16:9 crop
- **Broke:** the square keyframe framed Kalid tall in the frame; the centre 16:9 crop removed his head.
- **Fix:** rewrote the prompt as a wide shot with "whole head and face visible and plenty of space above". The new frame fits both crops.

## 2026-11-25 — ACE-Step 1.5 Space: ZeroGPU limit, so no AI score today
- **Broke:** `ACE-Step/Ace-Step-v1.5` Space (via `pipeline/ace_space.py`) first rejected `wav` (only `mp3`/`flac`), then returned "You have exceeded your ZeroGPU runs limit" — the same daily allowance the FLUX Space used up. Lyria is paid-only (E1). No GPU on this machine, no Kaggle account yet.
- **Workaround:** `pipeline/score.py` composes an original score in code (Karplus-Strong krar plucks in tizita minor, pad, hand drum), timed to each language's scenes and following the storyboard's cue list. The music stage uses `outputs/music/score.flac` instead whenever an ACE-Step candidate is chosen.

## 2026-11-25 — Gemini 3.8 Flash 503s and a 16-minute hang during translation
- **Broke:** translating to Amharic, `gemini-3.8-flash` returned 503 "high demand" on most attempts; one attempt hung for 983 s before failing (DNS/connection error). An earlier run died on a DNS failure.
- **Fix:** `translate.py` falls back to `gemini-3.5-flash`, which answered in ~7 s each time.
- **Next:** the request timeout (300 s) is a read timeout per chunk; a hard wall-clock limit per call would stop the 16-minute stall.

## 2026-11-25 — Music too quiet after switching to the composed score
- **Broke:** the new score came out at −29 LUFS (the old placeholder pad was louder), so a fixed `volume=0.55` would have buried it.
- **Fix:** level-match before mixing, as the brief suggests: voice `loudnorm` to −18 LUFS, music to −30 LUFS (12 LU under), then duck, then two-pass −14 LUFS. Measured on `film_en_16x9.mp4`: −14.0 LUFS integrated, speech ~−16 dB mean, music ~−30 to −37 dB in pauses, ~−22 dB under the end card.

## 2026-11-25 — Amharic narration read the English delivery instruction aloud
- **Broke:** I heard English in the Amharic film. Transcribing each clip (`gemini-3.5-transcribe`) showed Amharic scene 1 began with the spoken words "Read this Amharic text as a calm, warm Ethiopian storyteller, unhurried." The TTS treated the English style prefix as text to read. English scenes were checked the same way and were clean.
- **Fix:** Amharic gets no instruction prefix (`voice.style_by_lang.am = ""`). The narration stage now transcribes every new clip and rejects it (deletes the cache entry, tries the next model) if 3+ distinctive words of the instruction appear at the start; every transcript is logged in `runs.jsonl` (`"check": "transcript"`). Regenerated: all 6 Amharic transcripts are Amharic only.
- **Side effect:** without "unhurried" the Amharic narration runs 112.2 s instead of 159.0 s, so the Amharic film is now shorter than the English one.
- **Limit found:** `gemini-3.5-transcribe` allows 3 requests/minute on the free tier; the check waits 21 s between calls.
- **Still to listen for:** scenes now come from two TTS models (3.8 Flash-Lite TTS for s1, s3, s4; 3.1 Flash TTS preview for s2, s5, s6) because of daily quotas, so the voice may differ between scenes. The s4 transcript ("ካልዲ ባጌንዮን ነገር ተረስቶ…") suggests ባገኘው/ተደስቶ may be mispronounced.

## 2026-11-26 — Wan 2.2 on Kaggle T4: every shot ran out of memory
- **Broke:** first Kaggle run (704 px, 49 frames, 25 steps, fp16, model CPU offload). The model downloaded and loaded fine (287 s), but shot s2_2 failed with CUDA out of memory 15.5 s in, and the other 14 shots failed instantly (0.0 s each). `wan_clips.zip` contained only `timings.json`.
- **Two causes:** (1) 704×704×49 frames is too large for a 16 GB T4 with this pipeline; (2) my notebook called `empty_cache()` *inside* the `except` block, where the failed attempt's tensors were still referenced, so the memory was never released and every later shot failed too.
- **Fix (notebook v2):** free memory after leaving the except block (`gc.collect`, `empty_cache`), try smaller settings automatically (480 px/33 frames → 480/25 → 384/25 → 384/17), fall back to sequential CPU offload if all fail, remember the setting that worked, and log the traceback tail in `timings.json` so the failing step is visible.
