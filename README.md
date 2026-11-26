# The Goat That Changed the World

**By Kidus Paulos** · Heritage Short · AI-Content Generation challenge

A short documentary-style film about the Ethiopian legend of Kalid, the goat herder whose dancing goats led to coffee. The film is made by a code pipeline: one file, `storyboard.json`, drives six stages (translation, narration, keyframes, moving shots, music, assembly), and one command rebuilds the film from it.

**Live site:** https://10x-video.vercel.app (films, storyboard, pipeline, telemetry from `runs.jsonl`, journal, docs)

- Two languages: **English** (the original story text word for word, [STORY.md](STORY.md)) and **Amharic** (translated by Gemini into `translations/am.json`, corrected by hand and reviewed by a native speaker; voiced by Microsoft's am-ET-AmehaNeural through edge-tts, because Gemini mispronounced Amharic). Narration by Gemini TTS (English) and Microsoft am-ET-AmehaNeural (Amharic).
- Pictures: 14 FLUX.1 schnell keyframes animated with slow pans and zooms (Ken Burns), shared by both languages
- Music: an original score composed in code (`pipeline/score.py`: krar-like plucked strings in the Ethiopian *tizita* minor scale, a soft pad and hand drum, following the storyboard's cues), ducked under the voice. An ACE-Step 1.5 score replaces it when `outputs/music/score.flac` exists.
- Output per language: `outputs/final/film_<lang>_16x9.mp4` and `film_<lang>_9x16.mp4` with burned-in subtitles in the film's own language (Amharic film: Amharic), −14 LUFS, AI end card; `subtitles_<lang>.srt` and, for Amharic, `subtitles_am_en.srt` (English)
- Length: English 1:45, Amharic 1:49 (see [DESIGN.md](DESIGN.md) for why they run past the 60–90 s target)

![The whole pipeline](pipeline_diagram.png)

## Run it

Needs Linux or macOS with `ffmpeg` (with libass), `make`, and [`uv`](https://docs.astral.sh/uv/).

```bash
git clone <this repo> && cd video-maker
cp .env.example .env        # then fill in the keys below
make film
```

`make film` creates the virtualenv on first run, validates the storyboard, then runs each stage. Every stage reads `storyboard.json` and caches its outputs by a hash of its inputs, so a second run only regenerates what changed. Change one shot's `image_prompt` and only that shot's keyframe and clip are regenerated; change one scene's `narration` and only that scene's audio is re-synthesised.

Run one stage at a time with `make validate`, `make translate`, `make narration`, `make keyframes`, `make music`, `make shots`, `make assemble`. `make smoke` calls each provider once to check your keys.

### Keys (`.env`, never committed)

| Variable | Used for | Where to get it | Free? |
|---|---|---|---|
| `GEMINI_API_KEY` | translation (Gemini Flash) and English narration (Gemini TTS); Amharic narration uses edge-tts and needs no key | Google AI Studio | yes, ~10 TTS requests/day per model |
| `CF_ACCOUNT_ID`, `CF_API_TOKEN` | keyframes (FLUX.1 schnell on Workers AI) | Cloudflare dashboard → Workers AI → API token | yes, daily allowance |
| `HF_TOKEN` | keyframes fallback (FLUX.1 schnell Space, ZeroGPU) | huggingface.co/settings/tokens, fine-grained, "Make calls to Inference Providers" | yes, small daily GPU allowance |

If no image provider works, the keyframe stage writes labelled placeholder cards so the film still renders. If TTS is out of quota, the narration stage tries the next model in `voice.models` and finally writes a timed silent placeholder. Neither placeholder is cached, so the next run fills the gaps.

## What's in the repository

| Path | What it is |
|---|---|
| `storyboard.json` | The contract (English source, plus the list of `languages` to build): scenes, narration, 14 shots with prompts, seeds, motion, and a reason for each shot; voice, music brief, end card |
| `translations/am.json` | Amharic narration and end card, each entry tied to a hash of the English it came from; hand corrections survive reruns |
| `schema/storyboard.schema.json` | JSON Schema, checked before every stage |
| `pipeline/` | One script per stage plus `common.py` (logged API client) and `storyboard.py` (validation) |
| `runs.jsonl` | One line per model call or render: stage, shot, model, parameters, latency, tokens, cache hit or error |
| `outputs/` | Generated audio, images, clips and the final films |
| `website/` | The showcase website: `src/` (design), `build.py` and `diagram.py` (generator). `make site` builds it into `website/public/` (not committed), `make deploy` publishes it to Vercel. |
| [ARCHITECTURE.md](ARCHITECTURE.md) | Stages, contracts, caching, failure handling |
| [DESIGN.md](DESIGN.md) | Audience, intent, user tests and what changed |
| [EXPERIMENTS.md](EXPERIMENTS.md) | Hypothesis → change → result |
| [FAILURES.md](FAILURES.md) | What broke, what I tried, what fixed it |
| [COSTS.md](COSTS.md) | Measured latency per stage, free-tier limits found |
| [ETHICS.md](ETHICS.md) | Consent, licences, labelling plan |

## What it costs

Nothing on the free tiers used here. A full run from an empty cache makes 9 translation calls, 12 TTS calls (6 per language) and 14 image calls and spends roughly 15 minutes of local CPU on rendering. Details in [COSTS.md](COSTS.md).

## Status

- [x] Narration, keyframes, Ken Burns shots, ducking, loudness, subtitles, end card, both aspect ratios
- [x] Amharic version (translation reviewed by a native speaker; voice switched from Gemini to Microsoft Ameha after listeners found the pronunciation mechanical)
- [x] Background score for all versions (composed in code)
- [ ] ACE-Step 1.5 score: `make score-ace` on the HF Space when the daily ZeroGPU quota allows, then copy the chosen candidate to `outputs/music/score.flac`
- [x] Image-to-video clips (Wan 2.2): `make kaggle-pack` prepares the inputs, `kaggle/wan_clips.ipynb` made 14 clips on a free Kaggle GPU (77 GPU minutes, committed in `outputs/clips/`); `make film-wan` builds a second cut into `outputs/final_wan/`. `make film` still builds the pan/zoom cut.
- [x] User test 1 (radio cut, 5 listeners) recorded in DESIGN.md
- [ ] User test 2 (near-final cut on a phone)
