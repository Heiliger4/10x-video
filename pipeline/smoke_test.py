"""Call each provider once and log latency to runs.jsonl. Tells us early what works on this key."""
import subprocess
import sys

from common import OUTPUTS, gemini, inline_bytes, save_speech, text_of

out = OUTPUTS / "smoke"
out.mkdir(parents=True, exist_ok=True)
results = {}


def attempt(name, fn):
    try:
        results[name] = "OK  " + fn()
    except Exception as e:  # noqa: BLE001 - smoke test reports everything
        results[name] = "FAIL " + str(e)[:200]


def text():
    d = gemini("gemini-3.8-flash", {"contents": [{"parts": [{"text": "Say 'selam' in one word."}]}]},
               stage="smoke", params={"kind": "text"})
    return text_of(d).strip()[:60]


def tts(model):
    def run():
        d = gemini(model, {
            "contents": [{"parts": [{"text": "Say warmly: ሰላም፣ ይህ ሙከራ ነው። Hello, this is a test."}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": "Kore"}}}},
        }, stage="smoke", params={"kind": "tts", "voice": "Kore"})
        audio, mime = inline_bytes(d)
        wav = out / f"{model}.wav"
        save_speech(audio, mime, wav)
        dur = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                              str(wav)], capture_output=True, text=True).stdout.strip()
        return f"{mime}, {float(dur):.1f}s -> {wav.name}"
    return run


def image(model):
    def run():
        d = gemini(model, {
            "contents": [{"parts": [{"text": "A clay coffee pot (jebena) on a woven mat, warm morning light, painterly."}]}],
            "generationConfig": {"responseModalities": ["IMAGE"]},
        }, stage="smoke", params={"kind": "image"})
        b = inline_bytes(d)
        if not b:
            return "no image returned: " + text_of(d)[:80]
        (out / f"{model}.png").write_bytes(b[0])
        return f"{b[1]}, {len(b[0])//1024} KB"
    return run


def music(model):
    def run():
        d = gemini(model, {"contents": [{"parts": [{"text": "10 seconds of gentle instrumental krar and soft strings, warm, nostalgic."}]}]},
                   stage="smoke", params={"kind": "music"})
        b = inline_bytes(d)
        if not b:
            return "no audio returned: " + text_of(d)[:80]
        ext = "mp3" if "mpeg" in b[1] else "wav"
        (out / f"{model}.{ext}").write_bytes(b[0])
        return f"{b[1]}, {len(b[0])//1024} KB"
    return run


attempt("text  gemini-3.8-flash", text)
attempt("tts   gemini-3.8-flash-tts", tts("gemini-3.8-flash-tts"))
attempt("image gemini-3.1-flash-image", image("gemini-3.1-flash-image"))
attempt("image gemini-2.5-flash-image", image("gemini-2.5-flash-image"))
attempt("music lyria-3-clip-preview", music("lyria-3-clip-preview"))

for k, v in results.items():
    print(f"{k:32} {v}")
sys.exit(0)
