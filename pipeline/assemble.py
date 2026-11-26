"""Stage: assembly (no AI, deterministic). Builds the final film in both aspect ratios:
  picture   concat of outputs/shots/<aspect>/*.mp4 in storyboard order + black end-card segment
  voice     scene narrations, each followed by its pause
  music     outputs/music/bed.wav ducked under the voice (sidechaincompress)
  loudness  two-pass loudnorm to -14 LUFS, true peak -1 dB
  text      burned-in subtitles (<=2 lines, ~40 chars/line, vertical safe area) + AI end card
For every language: writes outputs/final/film_<lang>_16x9.mp4, film_<lang>_9x16.mp4 and subtitles_<lang>.srt.
Subtitles in the film's own language are burned in (Amharic film: Amharic, Noto Sans Ethiopic); the English text for the Amharic timing is exported as subtitles_am_en.srt.
"""
import json
import re
import subprocess
import sys
import os
import time

from common import OUTPUTS, ROOT, log_run
from storyboard import languages, load, localized

WAN = os.environ.get("VARIANT", "kenburns") == "wan"
SHOTS = OUTPUTS / ("shots_wan" if WAN else "shots")
FINAL = OUTPUTS / ("final_wan" if WAN else "final")
WORK = FINAL / "work"
ASPECTS = {"16x9": (1920, 1080), "9x16": (1080, 1920)}
MAX_LINE = 40


def run(cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True)


def ts_ass(t):
    cs = round(t * 100)
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}"


def ts_srt(t):
    ms = round(t * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def wrap(text):
    """Split into lines of <= MAX_LINE chars, balanced."""
    words, lines, cur = text.split(), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > MAX_LINE:
            lines.append(cur)
            cur = w
        else:
            cur = f"{cur} {w}".strip()
    lines.append(cur)
    return lines


def cues_for_scene(text):
    """Sentences, further split so each cue fits in two lines."""
    out = []
    for sent in re.split(r"(?<=[.?!።])\s+", text.strip()):
        lines = wrap(sent)
        if len(lines) <= 2:
            out.append(sent)
            continue
        # split at a comma near the middle if possible, else by word count
        parts = re.split(r"(?<=[,፣])\s+", sent)
        if len(parts) > 1 and all(len(wrap(p)) <= 2 for p in parts):
            out.extend(parts)
        else:
            words = sent.split()
            chunk = []
            for w in words:
                if len(wrap(" ".join(chunk + [w]))) > 2:
                    out.append(" ".join(chunk))
                    chunk = []
                chunk.append(w)
            out.append(" ".join(chunk))
    return out


def build_cues(sb, narr):
    cues, t = [], 0.0
    for sc in sb["scenes"]:
        n = narr[sc["id"]]
        parts = cues_for_scene(sc["narration"])
        speech = n["duration_s"] - 0.2  # TTS adds a little trailing silence
        total_chars = sum(len(p) for p in parts)
        s = t + 0.1
        for p in parts:
            d = speech * len(p) / total_chars
            cues.append((s, s + d - 0.05, p))
            s += d
        t += n["duration_s"] + n["pause_after_s"]
    return cues, t


def write_ass(path, w, h, cues, body_end, card, font="Noto Sans"):
    vertical = h > w
    fs, mv, ml = (60, 430, 90) if vertical else (52, 70, 160)
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {w}
PlayResY: {h}
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{font},{fs},&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,1,0,0,0,100,100,0,0,1,3,1,2,{ml},{ml},{mv},1
Style: Title,Noto Serif,{86 if vertical else 92},&H006DC4F2,&H006DC4F2,&H00000000,&H00000000,1,0,0,0,100,100,2,0,1,0,0,5,60,60,0,1
Style: Tag,Noto Serif,{50 if vertical else 46},&H00EEEEEE,&H00EEEEEE,&H00000000,&H00000000,0,1,0,0,100,100,0,0,1,0,0,5,90,90,0,1
Style: Note,Noto Sans,{34 if vertical else 30},&H00AAAAAA,&H00AAAAAA,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,0,5,90,90,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    for s, e, text in cues:
        ev.append(f"Dialogue: 0,{ts_ass(s)},{ts_ass(e)},Sub,,0,0,0,,{'\\N'.join(wrap(text))}")
    s, e = body_end, body_end + card["duration_s"]
    cx = w // 2
    title = card["title"].replace(" — ", "\\N") if vertical else card["title"]
    tag = "\\N".join(wrap(card["tagline"])) if vertical else card["tagline"]
    note = "\\N\\N".join("\\N".join(wrap(para)) for para in card["disclaimer"].split("\n"))
    fade = "{\\fad(600,400)}"
    ev.append(f"Dialogue: 1,{ts_ass(s)},{ts_ass(e)},Title,,0,0,0,,{fade}{{\\pos({cx},{int(h*0.40)})}}{title}")
    ev.append(f"Dialogue: 1,{ts_ass(s + 0.4)},{ts_ass(e)},Tag,,0,0,0,,{fade}{{\\pos({cx},{int(h*0.55)})}}{tag}")
    ev.append(f"Dialogue: 1,{ts_ass(s + 0.8)},{ts_ass(e)},Note,,0,0,0,,{fade}{{\\pos({cx},{int(h*0.72)})}}{note}")
    path.write_text(head + "\n".join(ev) + "\n")


def write_srt(path, cues):
    path.write_text("\n".join(f"{i}\n{ts_srt(s)} --> {ts_srt(e)}\n{chr(10).join(wrap(t))}\n"
                              for i, (s, e, t) in enumerate(cues, 1)))


def mix_audio(lang, narr_list, total):
    voice = WORK / f"voice_{lang}.wav"
    inputs, filt = [], []
    for i, n in enumerate(narr_list):
        inputs += ["-i", str(OUTPUTS / "narration" / n["wav"])]
        filt.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=mono,apad=pad_dur={n['pause_after_s']}[a{i}]")
    k = len(narr_list)
    filt.append("".join(f"[a{i}]" for i in range(k)) + f"concat=n={k}:v=0:a=1,apad=whole_dur={total:.3f}[v]")
    run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(filt), "-map", "[v]",
         "-t", f"{total:.3f}", str(voice)])
    premix = WORK / f"premix_{lang}.wav"
    # duck: voice is the sidechain key for the music (values from the brief's suggested starting point)
    # level-match first (voice -18 LUFS, music bed 12 LU under it), then duck, then final loudness
    fc = ("[0:a]loudnorm=I=-18:TP=-2,aformat=channel_layouts=stereo,asplit=2[vkey][vmix];"
          "[1:a]loudnorm=I=-30:TP=-8,aresample=48000[m];"
          "[m][vkey]sidechaincompress=threshold=0.02:ratio=6:attack=300:release=1500[duck];"
          "[vmix][duck]amix=inputs=2:normalize=0:duration=first[out]")
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(voice), "-i", str(OUTPUTS / "music" / lang / "bed.wav"),
         "-filter_complex", fc, "-map", "[out]", "-ar", "48000", str(premix)])
    # two-pass loudnorm
    target = "I=-14:TP=-1:LRA=11"
    p = run(["ffmpeg", "-hide_banner", "-i", str(premix), "-af", f"loudnorm={target}:print_format=json",
             "-f", "null", "-"])
    m, _ = json.JSONDecoder().raw_decode(p.stderr[p.stderr.rindex("{\n"):])
    mixed = WORK / f"mix_{lang}.wav"
    run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(premix), "-af",
         f"loudnorm={target}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
         f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true,aresample=48000",
         str(mixed)])
    return mixed, m


def build(sb, lang, src_lang):
    """One language: its own narration and timing; own-language subtitles burned in; other-language SRT beside."""
    lsb = localized(sb, lang)
    narr_list = json.loads((OUTPUTS / "narration" / lang / "manifest.json").read_text())
    narr = {n["scene"]: n for n in narr_list}
    timeline = json.loads((SHOTS / lang / "timeline.json").read_text())
    native_cues, _ = build_cues(lsb, narr)
    # burned-in subtitles are in the film's own language; the other language goes to a separate .srt
    other_cues, _ = build_cues(localized(sb, src_lang), narr)  # English text on this language's timing
    burn_cues = native_cues
    font = "Noto Sans Ethiopic" if lang != src_lang else "Noto Sans"
    pic_end = sum(s["duration_s"] for s in timeline)
    card = lsb["end_card"]
    total = pic_end + card["duration_s"]
    t0 = time.time()
    mixed, loud = mix_audio(lang, narr_list, total)
    write_srt(FINAL / f"subtitles_{lang}.srt", native_cues)
    if lang != src_lang:
        write_srt(FINAL / f"subtitles_{lang}_{src_lang}.srt", other_cues)
    for aspect, (w, h) in ASPECTS.items():
        lst = WORK / f"concat_{lang}_{aspect}.txt"
        black = WORK / f"black_{aspect}.mp4"
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
             f"color=c=0x0d0906:s={w}x{h}:r=24:d={card['duration_s']}", "-c:v", "libx264", "-crf", "18",
             "-pix_fmt", "yuv420p", str(black)])
        lst.write_text("".join(f"file '{SHOTS / lang / aspect / (s['shot'] + '.mp4')}'\n"
                               for s in timeline) + f"file '{black}'\n")
        ass = WORK / f"subs_{lang}_{aspect}.ass"
        write_ass(ass, w, h, burn_cues, pic_end, card, font)
        out = FINAL / f"film_{lang}_{aspect}.mp4"
        run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-i", str(mixed),
             "-vf", f"ass={ass}", "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "medium",
             "-crf", "20", "-pix_fmt", "yuv420p", "-r", "24", "-c:a", "aac", "-b:a", "192k",
             "-t", f"{total:.3f}", "-movflags", "+faststart", "-metadata", f"language={lang}",
             "-metadata", "comment=Made with AI: Gemini TTS narration, generated imagery. See ETHICS.md.",
             str(out)])
        print(f"  {out.relative_to(ROOT)}")
    log_run(stage="assemble", lang=lang, model="ffmpeg", ok=True, latency_s=round(time.time() - t0, 2),
            params={"duration_s": round(total, 2), "loudnorm_input_i": loud["input_i"],
                    "subtitle_cues": len(burn_cues)})
    print(f"assemble {lang}: {total:.1f}s film, premix {loud['input_i']} LUFS -> -14")


def main():
    sb = load()
    WORK.mkdir(parents=True, exist_ok=True)
    langs = languages(sb)
    for lang in (sys.argv[1:] or langs):
        build(sb, lang, langs[0])


if __name__ == "__main__":
    main()
