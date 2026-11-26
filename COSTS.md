# Costs

All numbers below are measured from `runs.jsonl` on 2026-11-25 unless marked otherwise. The machine has no GPU (14-core CPU, 30 GB RAM), so all rendering is CPU time.

## Per stage (one full run from an empty cache)

| Stage | Calls | Median latency per call | Total wall time | Where it runs | Money spent |
|---|---|---|---|---|---|
| Narration | 6 TTS calls (one per scene) | 11.4 s (3.8 Flash TTS), 5.4 s (Flash-Lite TTS) | ~1 min incl. quota retries | Gemini API, free tier | $0 |
| Keyframes | 14 image calls | 5.2 s (Cloudflare), 11.4 s (HF Space) | ~2 min | Cloudflare Workers AI / HF ZeroGPU, free | $0 |
| Music | 1 FFmpeg synthesis | 2.7 s | 3 s | local CPU | $0 |
| Shots | 28 renders (14 shots × 2 aspects) | 10.2 s each | 1 min (4 in parallel) | local CPU, FFmpeg zoompan | $0 |
| Assembly | 2 exports + 2-pass loudness | 96 s | 1.5 min | local CPU, FFmpeg | $0 |
| **Total** | **20 model calls** | | **~6 min** | | **$0** |

GPU minutes: 0 local. The HF Space used part of the free ZeroGPU daily allowance for 7 images; ZeroGPU does not report minutes per call.

A rerun with nothing changed makes **0 model calls** (all cache hits) and only repeats assembly.

## Free-tier limits I actually hit

| Service | Limit found | How I found it |
|---|---|---|
| Gemini 3.8 Flash TTS | 10 requests/day (`generate_content_free_tier_requests, limit: 10`) | 429 after smoke tests + 2 scenes |
| Gemini 3.8 Flash-Lite TTS | separate daily quota | took over when 3.8 Flash TTS ran out |
| Gemini image models (2.5 Flash Image, 3.1 Flash Image) | 0 on free tier | 429 on first call |
| Lyria 3 (music) | 0 on free tier | 429 on first call |
| Gemini 3.8 Flash (text) | 503 "high demand" on most calls today; ~70 s latency when it got through; one call hung 983 s | smoke test, translation |
| Gemini 3.5 Flash (text) | 20 requests/day (`generate_content_free_tier_requests, limit: 20`) | 429 during translation |
| Gemini 3.5 Flash-Lite (text) | worked for all 9 translation calls | — |
| Gemini 3.1 Flash TTS preview | separate daily quota; served Amharic s6 | narration fallback |
| ACE-Step 1.5 Space (ZeroGPU) | shares the same daily ZeroGPU allowance as the FLUX Space; already spent | "exceeded your ZeroGPU runs limit" |
| HF Inference Providers | free monthly credit already used; FLUX.1 schnell no longer on `hf-inference` (410) | "Purchase pre-paid credits" |
| HF ZeroGPU (FLUX.1 schnell Space) | ran out after 7 images in one day | "exceeded your ZeroGPU runs limit" |
| Cloudflare Workers AI | 7 images used, no limit hit yet | — |

## List-price equivalent

What the same run would cost on paid tiers, looked up on 26 Nov 2026 from the providers' own pricing pages. Prices change; the pages are the source, not this table.

| Item | Usage in one run | Unit price | Cost |
|---|---|---|---|
| Gemini 3.8 Flash TTS (standard) | ~3,540 audio output tokens per language (6 scenes) | $9.00 per 1M audio output tokens until 31 Dec 2026, then $18.00 (Flash-Lite TTS: $6.00, then $12.00) | about $0.03 per language (Flash-Lite: $0.02) |
| FLUX.1 schnell on Cloudflare Workers AI | 14 images at 1024 x 1024, 4 steps | $0.0000528 per 512 px tile and $0.0001056 per step ($0.011 per 1,000 neurons). The docs do not say whether tiles and steps add; I computed both ways. | about $0.0002 to $0.0006 per image, so $0.003 to $0.009 for 14 |
| Frontier alternative: Nano Banana images | 14 images at 1K | $0.0336 per 1K image (Nano Banana 2.1, standard); another snapshot of the same page shows $0.067 | about $0.47 to $0.94 for 14 |
| Frontier alternative: video model (for example Veo) | 14 clips of about 8 s | I did not find a current official per-second price; a forum post from 2025 quoted about $1.20 per 8 s clip for Veo 3 Fast, which is unverified | not confirmed: check the Veo pricing page before quoting a number |
| Wan 2.2 on Kaggle | 77.0 GPU minutes | free (Kaggle, 30 GPU hours a week) | $0 |

Sources: [Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing), [Cloudflare Workers AI pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/).

## Wan 2.2 on Kaggle (measured 2026-11-26, from `outputs/clips/timings.json`)

| Item | Value |
|---|---|
| Model | Wan-AI/Wan2.2-TI2V-5B-Diffusers, fp16, Kaggle T4 x2, sequential CPU offload |
| Clips made | 14 (one per shot) |
| Settings that worked for every shot | 480 px square, 33 frames (1.4 s at 24 fps), 25 steps |
| Time per clip | about 327 s, **5.5 GPU minutes** |
| GPU minutes for the 14 clips | **77.0** |
| Attempts that ran out of memory first | 23 (the first notebook at 704 px / 49 frames, then 480 px with model offload) |
| Model download and load | about 287 s |
| Money | $0 (Kaggle free tier, 30 GPU hours a week) |

Local CPU time for the final rebuild of both cuts (both languages, both aspect ratios): about 29 minutes wall clock (10:34 to 11:03 on 26 Nov), including re-narration.

## Not yet measured

- ACE-Step 1.5 on Kaggle: seconds per candidate score (the AI score was not made; the score is composed in code).
- Wan 2.2 at 720 px: it did not fit in a T4's memory in this setup.
