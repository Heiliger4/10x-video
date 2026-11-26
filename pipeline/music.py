"""Stage: music, for every language (each language's scenes run to different lengths).

Source, in order:
  1. outputs/music/score.(wav|mp3|flac) — a chosen ACE-Step 1.5 candidate (see ace_space.py), looped/trimmed
  2. otherwise the procedural score from score.py, composed to this language's scene timings (no AI)
Writes outputs/music/<lang>/bed.wav and manifest.json. Cached by hash(source, timings).
"""
import json
import subprocess
import time
import wave

import numpy as np

from common import OUTPUTS, input_hash, log_run
from score import SR, compose
from storyboard import languages, load, localized

OUT = OUTPUTS / "music"


def write_wav(path, stereo):
    pcm = (np.clip(stereo.T, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())


def build(sb, lang):
    out = OUT / lang
    out.mkdir(parents=True, exist_ok=True)
    narr = json.loads((OUTPUTS / "narration" / lang / "manifest.json").read_text())
    scenes, t = [], 0.0
    for n in narr:
        end = t + n["duration_s"] + n["pause_after_s"]
        scenes.append((n["scene"], round(t, 3), round(end, 3)))
        t = end
    need = t + sb["end_card"]["duration_s"]
    chosen = next((p for ext in ("wav", "mp3", "flac") if (p := OUT / f"score.{ext}").exists()), None)
    key = input_hash("music", chosen.name if chosen else "procedural", chosen.stat().st_size if chosen else 0,
                     scenes, need, sb["music"]["bpm"])
    bed, stamp = out / "bed.wav", out / "bed.key"
    if bed.exists() and stamp.exists() and stamp.read_text() == key:
        log_run(stage="music", lang=lang, cache="hit", key=key)
        print(f"music {lang}: cached")
        return
    t0 = time.time()
    if chosen:
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", str(chosen),
                        "-t", f"{need:.2f}", "-af", f"afade=t=out:st={need - 4:.2f}:d=4", "-ar", "48000", "-ac",
                        "2", str(bed)], check=True)
        kind = f"score:{chosen.name}"
    else:
        raw = out / "raw.wav"
        write_wav(raw, compose(scenes, need, bpm=sb["music"]["bpm"]))
        # gentle room reverb and fades
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-af",
                        f"aecho=0.8:0.5:60|120:0.25|0.15,highpass=f=50,afade=t=in:d=2,"
                        f"afade=t=out:st={need - 3:.2f}:d=3", str(bed)], check=True)
        raw.unlink()
        kind = "procedural score (score.py, tizita minor, no AI)"
    stamp.write_text(key)
    log_run(stage="music", lang=lang, model=kind, ok=True, latency_s=round(time.time() - t0, 2),
            params={"duration_s": round(need, 2), "bpm": sb["music"]["bpm"], "key": sb["music"]["key"]}, key=key)
    (out / "manifest.json").write_text(json.dumps({"kind": kind, "duration_s": round(need, 2),
                                                   "scenes": scenes}, indent=2))
    print(f"music {lang}: {kind}, {need:.1f}s in {time.time() - t0:.1f}s")


def main():
    sb = load()
    for lang in languages(sb):
        build(localized(sb, lang), lang)


if __name__ == "__main__":
    main()
