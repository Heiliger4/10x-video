# Architecture

## Stages

The whole flow as one picture, with the tool at each stage and the free-tier limits met on the way: [pipeline_diagram.png](pipeline_diagram.png) ([SVG](pipeline_diagram.svg)).

```
storyboard.json ──validate──┐   (every stage reads it; a schema checks it first)
                            ├─► translate ──► translations/<lang>.json        (every language after the first)
                            ├─► narration ──► outputs/narration/<lang>/<scene>.wav + manifest.json
                            │                         │ (clip lengths set the timing)
                            ├─► keyframes ──► outputs/keyframes/<shot>.png + manifest.json
                            │                         │
                            ├─► music ──────► outputs/music/<lang>/bed.wav     ◄─ scene timings
                            │                         │
                            ├─► shots ──────► outputs/shots/<lang>/{16x9,9x16}/<shot>.mp4 + timeline.json
                            │                  ◄─ keyframes, narration lengths, optional outputs/clips/<shot>.mp4
                            └─► assemble ───► outputs/final/film_<lang>_{16x9,9x16}.mp4 + subtitles_<lang>.srt
                                               ◄─ shots, timeline, narration, music, storyboard text
```

Every stage after translate loops over `storyboard.languages`, reading a localized view of the storyboard (`storyboard.localized()`): the English text replaced by the translation, after checking each translated entry's `source_hash` still matches the English. Pictures are shared; narration, music, shot timing and the final films are per language under `outputs/<stage>/<lang>/`.

Narration runs first because the voice sets the timing: professionals cut picture to the voice track. Each scene's length is its narration length plus `pause_after_s`, split across the scene's shots by `weight`.

## Contracts

`storyboard.json` is the only hand-edited input. `pipeline/storyboard.py` validates it against `schema/storyboard.schema.json` (types, required fields, shot id pattern `s<scene>_<n>`, allowed shot sizes and motions) plus two checks the schema can't express: shot ids are unique and each starts with its scene id. A stage that gets an invalid storyboard exits with code 2 before calling any model.

| Stage | Reads | Writes | Model |
|---|---|---|---|
| translate | English `scenes[].narration`, `end_card` text | `translations/<lang>.json` (text, model, `source_hash`, `reviewed`) | Gemini 3.8 Flash, falls back to 3.5 Flash |
| narration | `scenes[].narration` (localized), `voice` (`style_by_lang`) | `outputs/narration/<scene>.wav`, `manifest.json` (model, duration, pause) | Gemini 3.8 Flash TTS, falls back to Flash-Lite TTS |
| keyframes | `shots[].image_prompt`, `characters`, `style_block`, `seed` | `outputs/keyframes/<shot>.png` (1024², subject centred), `manifest.json` | FLUX.1 schnell on Cloudflare Workers AI, then the HF Space |
| music | `music`, this language's scene timings, `end_card.duration_s` | `outputs/music/<lang>/bed.wav` | chosen ACE-Step score if present, else the score composed in code (`score.py`) |
| shots | keyframes, `motion`, `weight`, narration manifest | `outputs/shots/<aspect>/<shot>.mp4`, `timeline.json` | FFmpeg `zoompan` (or a supplied video clip) |
| assemble | everything above, English text for burned subtitles, localized `end_card` | `outputs/final/film_<lang>_<aspect>.mp4`, `subtitles_<lang>.srt` | FFmpeg only |

Prompt building: `{kaldi}`, `{goats}`, `{monk}` in an `image_prompt` are replaced by the fixed character descriptions in `characters`, and `style_block` is appended to every prompt. The character sheet and look live in one place, so they can't drift between shots through re-wording.

Both aspect ratios come from one square keyframe. Every prompt asks for the subject centred, the shot stage crops the centre to 16:9 or 9:16 before zooming, so each image is generated once.

## Caching

Each stage computes a key from everything that affects its output (`common.input_hash`, SHA-256 of the JSON-serialised inputs):

| Stage | Cache key | Location |
|---|---|---|
| translate | hash of the English source text (entry kept while it matches, so hand edits survive) | `translations/<lang>.json` |
| narration | model, voice name, style instruction, scene text | `outputs/narration/cache/<scene>_<key>.wav` |
| keyframes | provider, full expanded prompt, seed, size | `outputs/keyframes/cache/<shot>_<provider>_<key>.png` |
| music | source (score file or procedural), scene timings, bpm | `outputs/music/<lang>/bed.key` |
| shots | SHA of the source image or clip, motion, frame count, aspect | `outputs/shots/<lang>/<aspect>/<shot>.key` next to the clip |

A cache hit is logged to `runs.jsonl` with `"cache": "hit"`, so the log shows what a run did *not* regenerate. Measured: after changing one prompt and filling 7 missing keyframes, the rerun regenerated exactly those 8 keyframes and their 16 clips; the other 12 clips were cache hits.

Assembly is not cached: it is deterministic and takes about 1.5 minutes.

## Failure handling

- **Retries:** `common.gemini()` retries 429/5xx with exponential backoff (4 s, 8 s, 16 s…, max 30 s). 400/401/403/404 are not retried.
- **Stale translations fail loudly:** if the English changes and `translations/<lang>.json` wasn't regenerated, every later stage stops with a message naming the scene.
- **Model fallback:** `voice.models` is an ordered list. If the first TTS model is out of quota, the next one is tried (this happened: see FAILURES.md).
- **Provider fallback:** keyframes try Cloudflare, then the HF Space, then HF Inference Providers. A provider without credentials is skipped.
- **Placeholders keep the pipeline moving:** if every provider fails, narration becomes timed silence (estimated at 1.75 words/s, the measured pace) and a keyframe becomes a labelled card. Placeholders are never cached, so the next run retries the real providers.
- **Every attempt is logged**, failures included, with the error message.
- **Secrets** come from `.env` (gitignored) through `python-dotenv`. Keys are sent in headers, never in URLs, and never logged.

## Logging (`runs.jsonl`)

One JSON object per line: `ts`, `stage`, `shot` (or scene), `provider`, `model`, `params` (seed, voice, motion, prompt…), `attempt`, `status`, `ok`, `latency_s`, `tokens_in`/`tokens_out` where the API reports them, `key` (the cache key), `cache`, `fallback`, `error`.
