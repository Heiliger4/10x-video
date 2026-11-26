"""Generate ACE-Step 1.5 score candidates on the official HF Space (ZeroGPU) from storyboard.music.
Usage: python ace_space.py [duration_s] [seeds, e.g. 7,21,42]. Candidates go to outputs/music/candidates/."""
import json
import os
import shutil
import sys
import time

from gradio_client import Client

from common import OUTPUTS, log_run
from storyboard import load

SPACE = "ACE-Step/Ace-Step-v1.5"


def main():
    sb = load()
    dur = int(sys.argv[1]) if len(sys.argv) > 1 else 120
    seeds = sys.argv[2] if len(sys.argv) > 2 else "7,21,42"
    m = sb["music"]
    c = Client(SPACE, token=os.environ["HF_TOKEN"], verbose=False)
    ep = c.view_api(print_info=False, return_format="dict")["named_endpoints"]["/generation_wrapper"]
    kw = {p["parameter_name"]: None for p in ep["parameters"] if not p.get("parameter_has_default")}
    kw.update(simple_query_input="", param_4=m["caption"], param_5="[Instrumental]", param_6=m["bpm"],
              param_7=m["key"], param_8="4", param_9="unknown", param_12=False, param_13=seeds,
              param_15=dur, param_16=len(seeds.split(",")), param_30="flac")
    out = OUTPUTS / "music" / "candidates"
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    try:
        r = c.predict(**kw, api_name="/generation_wrapper")
    except Exception as e:
        log_run(stage="music", provider="hfspace", model="ace-step-v1.5", ok=False,
                latency_s=round(time.time() - t0, 2), error=str(e)[:300])
        sys.exit(f"ACE-Step Space failed: {str(e)[:300]}")
    lat = round(time.time() - t0, 2)
    saved = []
    for i, f in enumerate(r[:8]):
        p = f if isinstance(f, str) else (f or {}).get("path") or (f or {}).get("value")
        if p and os.path.exists(p):
            seed = seeds.split(",")[i] if i < len(seeds.split(",")) else "x"
            dst = out / f"ace_seed{seed}{os.path.splitext(p)[1]}"
            shutil.copy(p, dst)
            saved.append(dst.name)
    log_run(stage="music", provider="hfspace", model="ace-step-v1.5 (acestep-v15-xl-turbo)", ok=bool(saved),
            latency_s=lat, params={"caption": m["caption"], "bpm": m["bpm"], "key": m["key"],
                                   "duration_s": dur, "seeds": seeds}, outputs=saved)
    print(f"ACE-Step: {len(saved)} candidates in {lat}s -> {saved}")
    print("details:", json.dumps(r[9:12], default=str)[:600])


if __name__ == "__main__":
    main()
