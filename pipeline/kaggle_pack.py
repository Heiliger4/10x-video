"""Pack what the Kaggle GPU notebook needs: keyframes + per-shot motion prompts, in priority order.

Output: outputs/kaggle/wan_input/ (upload this folder as a Kaggle Dataset named `heritage-wan-input`)
        containing jobs.json and <shot>.png for every shot.
Priority (which shots to animate first if the GPU time runs out) is `wan_priority` in storyboard.json
if present, otherwise the default list below: the shots where real movement matters most.
"""
import json
import shutil

from common import OUTPUTS
from storyboard import expand, load

# the dancing goats are the film's motif, then the human beats, then fire/steam, then the rest
DEFAULT_PRIORITY = ["s2_2", "s3_2", "s4_2", "s5_1", "s6_2", "s5_2", "s2_1", "s1_2", "s4_3", "s2_3", "s4_1",
                    "s6_1", "s3_1", "s1_1"]
MOTION_STYLE = "smooth natural motion, gentle camera, cinematic documentary, consistent subject, 24fps"


def main():
    sb = load()
    out = OUTPUTS / "kaggle" / "wan_input"
    out.mkdir(parents=True, exist_ok=True)
    shots = {sh["id"]: sh for sc in sb["scenes"] for sh in sc["shots"]}
    order = sb.get("wan_priority", DEFAULT_PRIORITY)
    order += [s for s in shots if s not in order]
    jobs = []
    for sid in order:
        sh = shots[sid]
        shutil.copyfile(OUTPUTS / "keyframes" / f"{sid}.png", out / f"{sid}.png")
        motion = sh.get("motion_prompt", "slow gentle camera push in")
        jobs.append({"shot": sid, "image": f"{sid}.png", "seed": sh["seed"],
                     "prompt": f"{motion}. {MOTION_STYLE}",
                     "negative_prompt": sb.get("negative_prompt", "")})
    (out / "jobs.json").write_text(json.dumps(jobs, indent=2))
    mb = sum(p.stat().st_size for p in out.iterdir()) / 1e6
    print(f"packed {len(jobs)} jobs ({mb:.0f} MB) -> {out}")
    print("order:", " ".join(j["shot"] for j in jobs))


if __name__ == "__main__":
    main()
