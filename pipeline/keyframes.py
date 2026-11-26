"""Stage: keyframes. One square 1024x1024 still per shot, subject centred so both 16:9 and 9:16
can be cropped from it.

Providers are tried in order; the first one configured and working wins:
  cloudflare  FLUX.1 schnell on Workers AI   (needs CF_ACCOUNT_ID + CF_API_TOKEN)
  hf          FLUX.1 schnell via HF Inference (needs HF_TOKEN with "Inference Providers" permission)
  placeholder a dark card with the shot id and size, so the edit can still be timed

Real images are cached by hash(provider, model, prompt, seed, size); placeholders are never cached,
so the next run retries the real providers. Writes outputs/keyframes/<shot>.png + manifest.json.
"""
import base64
import json
import os
import shutil
import subprocess
import sys
import time

import requests

from common import OUTPUTS, input_hash, log_run
from storyboard import expand, load

OUT = OUTPUTS / "keyframes"
CACHE = OUT / "cache"
SIZE = 1024


def cloudflare(prompt, seed):
    acct, tok = os.getenv("CF_ACCOUNT_ID"), os.getenv("CF_API_TOKEN")
    if not (acct and tok):
        return None
    model = "@cf/black-forest-labs/flux-1-schnell"
    r = requests.post(f"https://api.cloudflare.com/client/v4/accounts/{acct}/ai/run/{model}",
                      headers={"Authorization": f"Bearer {tok}"},
                      # this endpoint rejects `seed`; outputs are cached by hash instead
                      json={"prompt": prompt, "steps": 8}, timeout=120)
    if r.status_code != 200:
        raise RuntimeError(f"{r.status_code} {r.text[:200]}")
    return model, base64.b64decode(r.json()["result"]["image"])


def hf(prompt, seed):
    tok = os.getenv("HF_TOKEN")
    if not tok:
        return None
    model = "black-forest-labs/FLUX.1-schnell"
    r = requests.post(f"https://router.huggingface.co/hf-inference/models/{model}",
                      headers={"Authorization": f"Bearer {tok}"},
                      json={"inputs": prompt, "parameters": {"seed": seed, "width": SIZE, "height": SIZE,
                                                             "num_inference_steps": 4}}, timeout=180)
    if r.status_code != 200 or not r.headers.get("content-type", "").startswith("image/"):
        raise RuntimeError(f"{r.status_code} {r.text[:200]}")
    return model, r.content


_space = None


def hfspace(prompt, seed):
    """FLUX.1 schnell on the official HF Space (ZeroGPU, free daily GPU allowance)."""
    global _space
    tok = os.getenv("HF_TOKEN")
    if not tok:
        return None
    from gradio_client import Client
    if _space is None:
        _space = Client("black-forest-labs/FLUX.1-schnell", token=tok, verbose=False)
    path, _ = _space.predict(prompt=prompt, seed=seed, randomize_seed=False, width=SIZE, height=SIZE,
                             num_inference_steps=4, api_name="/infer")
    with open(path, "rb") as f:
        return "black-forest-labs/FLUX.1-schnell (HF Space)", f.read()


PROVIDERS = [("cloudflare", cloudflare), ("hfspace", hfspace), ("hf", hf)]


def to_png(raw: bytes, dst):
    tmp = dst.with_suffix(".raw")
    tmp.write_bytes(raw)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp), "-vf",
                    f"scale={SIZE}:{SIZE}:force_original_aspect_ratio=increase,crop={SIZE}:{SIZE}",
                    str(dst)], check=True)
    tmp.unlink()


def placeholder(shot, scene, dst):
    label = f"{shot['id']}  ·  {shot['size']}"
    title = scene["title"].replace(":", "\\:").replace("'", "")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                    f"gradients=s={SIZE}x{SIZE}:c0=0x2b1d14:c1=0x5a3a22:x0=0:y0=0:x1={SIZE}:y1={SIZE}:d=1",
                    "-frames:v", "1", "-vf",
                    f"drawtext=font='Noto Sans':text='{label}':fontcolor=white@0.8:fontsize=44:x=(w-tw)/2:y=h/2-40,"
                    f"drawtext=font='Noto Serif':text='{title}':fontcolor=0xf2c46d:fontsize=36:x=(w-tw)/2:y=h/2+30",
                    str(dst)], check=True)


def main():
    sb = load()
    CACHE.mkdir(parents=True, exist_ok=True)
    manifest, n_placeholder = [], 0
    for sc in sb["scenes"]:
        for sh in sc["shots"]:
            prompt = f"{expand(sh['image_prompt'], sb)}. {sb['style_block']}"
            dst = OUT / f"{sh['id']}.png"
            entry = {"shot": sh["id"], "prompt": prompt, "seed": sh["seed"]}
            # cache lookup across providers
            for name, _ in PROVIDERS:
                hits = list(CACHE.glob(f"{sh['id']}_{name}_*.png"))
                key = input_hash("image", name, prompt, sh["seed"], SIZE)
                hit = CACHE / f"{sh['id']}_{name}_{key}.png"
                if hit in hits:
                    shutil.copyfile(hit, dst)
                    entry.update(kind="image", provider=name, key=key, cached=True)
                    log_run(stage="keyframes", shot=sh["id"], provider=name, cache="hit", key=key)
                    break
            else:
                errors = []
                for name, fn in PROVIDERS:
                    key = input_hash("image", name, prompt, sh["seed"], SIZE)
                    t0 = time.time()
                    try:
                        res = fn(prompt, sh["seed"])
                        if res is None:
                            continue  # provider not configured
                        model, raw = res
                        hit = CACHE / f"{sh['id']}_{name}_{key}.png"
                        to_png(raw, hit)
                        shutil.copyfile(hit, dst)
                        log_run(stage="keyframes", shot=sh["id"], provider=name, model=model, ok=True,
                                latency_s=round(time.time() - t0, 2),
                                params={"seed": sh["seed"], "size": SIZE, "prompt": prompt}, key=key)
                        entry.update(kind="image", provider=name, model=model, key=key)
                        break
                    except Exception as e:  # noqa: BLE001
                        log_run(stage="keyframes", shot=sh["id"], provider=name, ok=False,
                                latency_s=round(time.time() - t0, 2), error=str(e)[:300])
                        errors.append(f"{name}: {str(e)[:100]}")
                else:
                    placeholder(sh, sc, dst)
                    n_placeholder += 1
                    entry.update(kind="placeholder", errors=errors)
                    log_run(stage="keyframes", shot=sh["id"], ok=False, fallback="placeholder card",
                            error="; ".join(errors) or "no image provider configured")
            manifest.append(entry)
            tag = "cached" if entry.get("cached") else "NEW"
            print(f"  {sh['id']}: {entry['kind']} ({entry.get('provider', '-')}) {tag}")
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    print(f"keyframes: {len(manifest) - n_placeholder} real, {n_placeholder} placeholder")
    if n_placeholder:
        print("  set CF_ACCOUNT_ID/CF_API_TOKEN or an HF_TOKEN with Inference Providers permission in .env",
              file=sys.stderr)


if __name__ == "__main__":
    main()
