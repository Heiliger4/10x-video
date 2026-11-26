"""Stage: narration. One TTS call per scene, cached by hash(text, voice, style).
Gemini TTS reads every language unless voice.engine_by_lang names another engine for that language
(Amharic uses Microsoft's am-ET-AmehaNeural through the edge-tts library: Gemini mispronounced Amharic).

The free tier allows ~10 TTS requests per day, so caching is not optional. If every model in
voice.models is out of quota, the scene gets a timed silent placeholder (estimated from word
count) so the rest of the pipeline can still run; it is replaced on the next run that succeeds.
Writes outputs/narration/<lang>/<scene>.wav and outputs/narration/<lang>/manifest.json for every language.
"""
import base64
import json
import re
import shutil
import time
import subprocess
import sys

from common import OUTPUTS, gemini, inline_bytes, input_hash, log_run, save_speech, text_of
from storyboard import languages, load, localized

WPS_ESTIMATE = 1.75  # measured: scene1 42w/22.7s, scene2 46w/27.9s (see FAILURES.md)
OUT = OUTPUTS / "narration"
CACHE = OUT / "cache"


def duration(p) -> float:
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                 str(p)], capture_output=True, text=True, check=True).stdout)


TRANSCRIBE = ["gemini-3.5-transcribe", "gemini-3.5-flash-lite"]
_last_check = [0.0]


def transcribe(wav, scene_id, lang) -> str | None:
    """Speech-to-text of a narration clip, to catch the TTS reading its instructions aloud."""
    mp3 = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(wav), "-f", "mp3", "-b:a", "48k", "-"],
                         capture_output=True, check=True).stdout
    body = {"contents": [{"parts": [
        {"inlineData": {"mimeType": "audio/mpeg", "data": base64.b64encode(mp3).decode()}},
        {"text": "Transcribe this audio exactly as spoken, in the script of the language spoken."}]}]}
    for model in TRANSCRIBE:
        wait = 21 - (time.time() - _last_check[0])  # free tier: 3 requests/minute
        if wait > 0:
            time.sleep(wait)
        _last_check[0] = time.time()
        try:
            return text_of(gemini(model, body, stage="verify-narration", shot=scene_id, params={"lang": lang},
                                  retries=2, timeout=120)).strip()
        except RuntimeError:
            continue
    return None


def leaked(transcript: str, style: str) -> bool:
    """True if the delivery instruction was spoken (3+ of its distinctive words in the first sentence)."""
    if not style.strip() or not transcript:
        return False
    words = {w for w in re.findall(r"[a-z]{5,}", style.lower())}
    head = transcript.lower()[: len(style) + 40]
    return sum(w in head for w in words) >= 3


def synth_edge(scene, cfg) -> tuple[str, str]:
    """Microsoft neural voice via edge-tts (unofficial client of the Edge read-aloud service). Returns (wav path, model)."""
    import asyncio

    import edge_tts
    voice, rate = cfg["voice"], cfg.get("rate", "+0%")
    key = input_hash("tts-edge", voice, rate, scene["narration"])
    cached = CACHE / f"{scene['id']}_{key}.wav"
    model = f"edge-tts:{voice}"
    if cached.exists():
        log_run(stage="narration", shot=scene["id"], model=model, cache="hit", key=key)
        return str(cached), model
    mp3, err, t0 = CACHE / f"{scene['id']}_{key}.mp3", None, time.time()
    for attempt in range(1, 5):
        try:
            asyncio.run(edge_tts.Communicate(scene["narration"], voice, rate=rate).save(str(mp3)))
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(mp3), "-ar", "24000", "-ac", "1", str(cached)], check=True)
            mp3.unlink(missing_ok=True)
            log_run(stage="narration", shot=scene["id"], provider="edge-tts", model=model, attempt=attempt, ok=True,
                    latency_s=round(time.time() - t0, 2), params={"voice": voice, "rate": rate}, key=key)
            return str(cached), model
        except Exception as e:  # noqa: BLE001 - the service sometimes returns no audio; retry
            err = str(e)[:150]
            log_run(stage="narration", shot=scene["id"], provider="edge-tts", model=model, attempt=attempt, ok=False, error=err)
            time.sleep(3 * attempt)
    raise RuntimeError(f"edge-tts: {err}")


def synth(scene, voice, lang="en") -> tuple[str, str]:
    """Returns (path to cached wav, model used) or raises if every model failed."""
    cfg = voice.get("engine_by_lang", {}).get(lang)
    if cfg and cfg.get("engine") == "edge":
        return synth_edge(scene, cfg)
    errors = []
    for model in voice["models"]:
        key = input_hash("tts", model, voice["voice_name"], voice["style"], scene["narration"])
        cached = CACHE / f"{scene['id']}_{key}.wav"
        if cached.exists():
            log_run(stage="narration", shot=scene["id"], model=model, cache="hit", key=key)
            return str(cached), model
    for model in voice["models"]:
        key = input_hash("tts", model, voice["voice_name"], voice["style"], scene["narration"])
        cached = CACHE / f"{scene['id']}_{key}.wav"
        try:
            d = gemini(model, {
                "contents": [{"parts": [{"text": voice["style"] + scene["narration"]}]}],
                "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {
                    "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice["voice_name"]}}}},
            }, stage="narration", shot=scene["id"], retries=2,
                params={"voice": voice["voice_name"], "style": voice["style"], "key": key})
            audio, mime = inline_bytes(d)
            save_speech(audio, mime, cached)
            heard = transcribe(cached, scene["id"], lang)
            log_run(stage="narration", shot=scene["id"], lang=lang, model=model, check="transcript",
                    transcript=(heard or "")[:400])
            if heard is not None and leaked(heard, voice["style"]):
                cached.unlink()
                raise RuntimeError("TTS read the style instruction aloud")
            return str(cached), model
        except Exception as e:  # noqa: BLE001 - fall through to next model
            errors.append(f"{model}: {str(e)[:120]}")
    raise RuntimeError("; ".join(errors))


def build(sb, lang):
    out = OUT / lang
    out.mkdir(parents=True, exist_ok=True)
    manifest, placeholders = [], 0
    for sc in sb["scenes"]:
        dst = out / f"{sc['id']}.wav"
        try:
            src, model = synth(sc, sb["voice"], lang)
            shutil.copyfile(src, dst)
            kind = "tts"
        except RuntimeError as e:
            secs = round(len(sc["narration"].split()) / WPS_ESTIMATE, 2)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                            "anullsrc=r=24000:cl=mono", "-t", str(secs), str(dst)], check=True)
            model, kind = None, "placeholder"
            placeholders += 1
            log_run(stage="narration", shot=sc["id"], lang=lang, ok=False, fallback="silent placeholder",
                    error=str(e)[:300])
            print(f"  {lang} {sc['id']}: TTS unavailable, {secs}s silent placeholder", file=sys.stderr)
        manifest.append({"scene": sc["id"], "wav": f"{lang}/{dst.name}", "kind": kind, "model": model,
                         "duration_s": round(duration(dst), 3), "pause_after_s": sc.get("pause_after_s", 0.6)})
        print(f"  {lang} {sc['id']}: {kind} ({model}) {manifest[-1]['duration_s']}s")
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    total = sum(m["duration_s"] + m["pause_after_s"] for m in manifest)
    print(f"narration {lang}: {total:.1f}s total, {placeholders} placeholder scene(s)")


def main():
    sb = load()
    CACHE.mkdir(parents=True, exist_ok=True)
    for lang in languages(sb):
        build(localized(sb, lang), lang)


if __name__ == "__main__":
    main()
