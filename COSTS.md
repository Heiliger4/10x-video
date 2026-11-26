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

What the same run would cost on paid tiers. **Prices still need checking against each provider's pricing page on the day; fill the "unit price" column from there, not from memory.**

| Item | Usage in one run | Unit price (to verify) | Cost |
|---|---|---|---|
| Gemini 3.8 Flash TTS | ~380 input tokens, ~3,540 audio output tokens (from `usageMetadata`) | per 1M audio output tokens: _TODO_ | _TODO_ |
| FLUX.1 schnell (Cloudflare Workers AI paid / fal) | 14 images at 1024² | per image / per megapixel: _TODO_ | _TODO_ |
| Frontier alternative: Nano Banana images | 14 images | per image: _TODO_ | _TODO_ |
| Frontier alternative: Omni Flash video | 14 × ~10 s clips | per second: _TODO_ | _TODO_ |

## Not yet measured

- Wan 2.2 TI2V-5B on Kaggle T4: GPU minutes per 5 s clip at 480p and 720p.
- ACE-Step 1.5 on Kaggle: seconds per candidate score.
