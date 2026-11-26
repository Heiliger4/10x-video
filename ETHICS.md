# Ethics: consent, licences, labelling

## Consent

**No real person's face, likeness or voice appears in the film.**

| Who appears | Real person? | Consent needed? |
|---|---|---|
| Kalid | No. A figure of legend; his look is invented from a text description. | No |
| The monks, the coffee ceremony family, café customers | No. Generated people described only by role. | No |
| Narrator voice | No. English: Gemini TTS prebuilt voice "Charon". Amharic: Microsoft neural voice am-ET-AmehaNeural (through the unofficial edge-tts client). No voice cloning, no recording of any person. | No |

If a real family member is ever added (for example a relative's voice or a photo as a reference image), their recorded, informed consent for this use, and approval of the exact words put in their mouth, goes in this file **before** anything of them is generated.

## Historical honesty

The story of Kalid is a traditional legend, first written down centuries after the events it describes. The narration says "according to one beloved Ethiopian legend", and the end card says: *"The story of Kalid is a traditional legend, not a verified historical account."*

## Licences

| Component | Used for | Licence / terms | Notes |
|---|---|---|---|
| FLUX.1 schnell (Black Forest Labs) | all 14 keyframes | Apache 2.0 | outputs usable commercially |
| Cloudflare Workers AI | hosting FLUX.1 schnell | Cloudflare terms of service | |
| Hugging Face Space `black-forest-labs/FLUX.1-schnell` | hosting FLUX.1 schnell (7 keyframes) | HF terms; model Apache 2.0 | |
| Microsoft am-ET-AmehaNeural via edge-tts | Amharic narration | Microsoft Edge read-aloud service; the library is an unofficial client, so the service could change or block it. The official route for the same voice is Azure Speech | only the text of the public legend was sent; AI-generated voice, labelled |
| Gemini 3.8 Flash TTS / Flash-Lite TTS | English narration | Gemini API Additional Terms; Google's Generative AI Prohibited Use Policy | free-tier inputs may be used by Google to improve products, so no private family details were sent |
| FFmpeg | shots, music placeholder, assembly | LGPL/GPL | the tool's licence does not cover its outputs |
| Noto Sans / Noto Serif (+ Ethiopic) | subtitles, end card, Ge'ez script | SIL Open Font License 1.1 | |
| Score (`pipeline/score.py`) | background music in every version | original, composed in code for this film (synthesis only, no samples, no AI model) | if replaced by ACE-Step 1.5: MIT, outputs usable commercially |
| Gemini 3.8 / 3.5 Flash | Amharic translation | Gemini API Additional Terms | machine translation of a public legend; to be checked by a native speaker before release |
| The story text | narration | written by the film's author | |

## Labelling plan

- **In the film:** the Amharic version's end card shows the disclaimer in Amharic and English. The end card says "AI-assisted historical storytelling. Made with AI." The MP4 `comment` metadata says "Made with AI: Gemini TTS narration, generated imagery."
- **On upload:** switch on the platform's AI-content disclosure (YouTube "altered or synthetic content", TikTok "AI-generated", Meta "AI info").
- **Provenance:** the English Gemini TTS audio carries Google's SynthID watermark (the Amharic Microsoft voice does not); the pipeline does not strip or re-encode it away beyond normal AAC encoding. No watermark-removal steps anywhere.
- **Style:** prompts describe qualities (warm light, film grain, documentary), never a living artist's name.

## Data sent to third parties

Only the story text (a public legend), image prompts and the style block. No names, photos or voices of family members.
