"""Stage: moving shots. For each shot, in both aspect ratios:
  - if outputs/clips/<shot>.mp4 exists (e.g. Wan 2.2 from Kaggle), crop/loop it to the shot length;
  - otherwise animate the keyframe with a Ken Burns move (storyboard `motion`).
Shot length = (scene narration + pause) split across the scene's shots by `weight`.
Cached by hash(source file bytes, motion, duration, aspect). Writes outputs/shots/<lang>/<aspect>/<shot>.mp4
and outputs/shots/<lang>/timeline.json (used by assemble), for every language.
"""
import hashlib
import json
import os
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor

from common import OUTPUTS, input_hash, log_run
from storyboard import languages, load

FPS = 24
ASPECTS = {"16x9": (1920, 1080), "9x16": (1080, 1920)}
WAN = os.environ.get("VARIANT", "kenburns") == "wan"   # VARIANT=wan: use Wan 2.2 clips from outputs/clips
OUT = OUTPUTS / ("shots_wan" if WAN else "shots")
CLIPS = OUTPUTS / "clips"


def file_hash(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def kenburns_filter(motion, frames, w, h):
    # crop the square keyframe to the target aspect, upscale 2x so zoompan moves smoothly
    pre = f"crop='min(iw,ih*{w}/{h})':'min(ih,iw*{h}/{w})',scale={w*2}:{h*2}:flags=lanczos"
    n = max(frames - 1, 1)
    cx, cy = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    z, x, y = {
        "push_in":   (f"1+0.12*on/{n}", cx, cy),
        "pull_out":  (f"1.12-0.12*on/{n}", cx, cy),
        "pan_left":  ("1.12", f"(iw-iw/zoom)*(1-on/{n})", cy),
        "pan_right": ("1.12", f"(iw-iw/zoom)*on/{n}", cy),
        "pan_up":    ("1.12", cx, f"(ih-ih/zoom)*(1-on/{n})"),
        "static":    (f"1.02+0.02*on/{n}", cx, cy),
    }[motion]
    return f"{pre},zoompan=z='{z}':x='{x}':y='{y}':d={frames}:s={w}x{h}:fps={FPS},format=yuv420p"


def render(job):
    sh, dur, aspect, lang = job
    w, h = ASPECTS[aspect]
    frames = round(dur * FPS)
    clip = CLIPS / f"{sh['id']}.mp4"
    src = clip if (WAN and clip.exists()) else OUTPUTS / "keyframes" / f"{sh['id']}.png"
    key = input_hash("shot", file_hash(src), sh["motion"], frames, aspect, src.suffix)
    dst = OUT / lang / aspect / f"{sh['id']}.mp4"
    stamp = dst.with_suffix(".key")
    if dst.exists() and stamp.exists() and stamp.read_text() == key:
        log_run(stage="shots", shot=sh["id"], lang=lang, aspect=aspect, cache="hit", key=key)
        return sh["id"], f"{lang} {aspect}", "cached"
    t0 = time.time()
    if src.suffix == ".mp4":
        vf = (f"scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={FPS},format=yuv420p")
        clip_len = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                         "csv=p=0", str(src)], capture_output=True, text=True, check=True).stdout)
        loop_src = src
        if clip_len < dur:
            # shot is longer than the generated clip: play it forward then backward (boomerang) and loop that,
            # which hides the seam far better than a hard restart
            loop_src = dst.with_suffix(".boomerang.mp4")
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-filter_complex",
                            f"[0:v]fps={FPS},split[a][b];[b]reverse[r];[a][r]concat=n=2:v=1[o]", "-map", "[o]",
                            "-an", "-c:v", "libx264", "-crf", "14", str(loop_src)], check=True)
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", str(loop_src), "-t", f"{dur:.3f}",
               "-vf", vf, "-an"]
        kind = "clip" if loop_src == src else "clip+boomerang"
    else:
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-i", str(src),
               "-vf", kenburns_filter(sh["motion"], frames, w, h), "-frames:v", str(frames)]
        kind = "kenburns"
    subprocess.run(cmd + ["-c:v", "libx264", "-preset", "medium", "-crf", "18", "-r", str(FPS), str(dst)],
                   check=True)
    stamp.write_text(key)
    log_run(stage="shots", shot=sh["id"], lang=lang, aspect=aspect, model=f"ffmpeg-{kind}", ok=True,
            latency_s=round(time.time() - t0, 2), params={"motion": sh["motion"], "duration_s": round(dur, 3)},
            key=key)
    return sh["id"], f"{lang} {aspect}", kind


def plan(sb, lang):
    narr = {m["scene"]: m for m in json.loads((OUTPUTS / "narration" / lang / "manifest.json").read_text())}
    timeline, jobs, t = [], [], 0.0
    for sc in sb["scenes"]:
        n = narr[sc["id"]]
        scene_len = n["duration_s"] + n["pause_after_s"]
        total_w = sum(s.get("weight", 1) for s in sc["shots"])
        for sh in sc["shots"]:
            dur = round(scene_len * sh.get("weight", 1) / total_w * FPS) / FPS
            timeline.append({"shot": sh["id"], "scene": sc["id"], "start_s": round(t, 3), "duration_s": dur})
            t += dur
            for aspect in ASPECTS:
                jobs.append((sh, dur, aspect, lang))
    for aspect in ASPECTS:
        (OUT / lang / aspect).mkdir(parents=True, exist_ok=True)
    (OUT / lang / "timeline.json").write_text(json.dumps(timeline, indent=2))
    print(f"shots {lang}: {len(timeline)} shots, {t:.1f}s of picture")
    return jobs


def main():
    sb = load()
    jobs = [j for lang in languages(sb) for j in plan(sb, lang)]
    with ThreadPoolExecutor(max_workers=4) as ex:
        for shot, where, kind in ex.map(render, jobs):
            if kind != "cached":
                print(f"  {shot} {where}: {kind}")


if __name__ == "__main__":
    main()
