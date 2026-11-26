"""Shared helpers: Gemini REST client with retries, runs.jsonl logging, input hashing."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "runs.jsonl"
OUTPUTS = ROOT / "outputs"
load_dotenv(ROOT / ".env")

API = "https://generativelanguage.googleapis.com/v1beta"


def input_hash(*parts) -> str:
    """Stable hash of a stage's inputs, used as the cache key."""
    blob = json.dumps(parts, sort_keys=True, default=str).encode()
    return hashlib.sha256(blob).hexdigest()[:16]


def log_run(**rec) -> None:
    rec = {"ts": datetime.now(timezone.utc).isoformat(timespec="seconds"), **rec}
    with RUNS.open("a") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def gemini(model: str, body: dict, *, stage: str, shot: str | None = None,
           params: dict | None = None, retries: int = 3, timeout: int = 300) -> dict:
    """POST generateContent with retry/backoff; logs every attempt to runs.jsonl."""
    key = os.environ["GEMINI_API_KEY"]
    url = f"{API}/models/{model}:generateContent"
    last_err = None
    for attempt in range(1, retries + 1):
        t0 = time.time()
        try:
            r = requests.post(url, json=body, timeout=timeout,
                              headers={"x-goog-api-key": key})
            latency = round(time.time() - t0, 2)
            data = r.json() if r.content else {}
            ok = r.status_code == 200 and "error" not in data
            usage = data.get("usageMetadata", {})
            log_run(stage=stage, shot=shot, model=model, provider="gemini",
                    params=params or {}, attempt=attempt, status=r.status_code,
                    ok=ok, latency_s=latency,
                    tokens_in=usage.get("promptTokenCount"),
                    tokens_out=usage.get("candidatesTokenCount"),
                    error=None if ok else (data.get("error", {}).get("message") or r.text[:300]))
            if ok:
                return data
            last_err = data.get("error", {}).get("message", r.text[:300])
            if r.status_code in (400, 401, 403, 404):
                break  # not retryable
            if r.status_code == 429 and "free_tier_requests" in str(last_err):
                break  # daily free-tier cap: retrying today cannot succeed
        except requests.RequestException as e:
            last_err = str(e)
            log_run(stage=stage, shot=shot, model=model, provider="gemini",
                    params=params or {}, attempt=attempt, ok=False,
                    latency_s=round(time.time() - t0, 2), error=last_err)
        time.sleep(min(2 ** attempt * 2, 30))
    raise RuntimeError(f"{model} failed: {last_err}")


def parts(data: dict) -> list[dict]:
    return data.get("candidates", [{}])[0].get("content", {}).get("parts", [])


def text_of(data: dict) -> str:
    return "".join(p.get("text", "") for p in parts(data))


def save_speech(audio: bytes, mime: str, wav_path: Path) -> None:
    """Gemini TTS returns either a full WAV (RIFF header) or raw 24 kHz s16le PCM."""
    import subprocess
    if audio[:4] == b"RIFF":
        wav_path.write_bytes(audio)
        return
    raw = wav_path.with_suffix(".pcm")
    raw.write_bytes(audio)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", "24000", "-ac", "1",
                    "-i", str(raw), str(wav_path)], check=True)
    raw.unlink()


def inline_bytes(data: dict) -> tuple[bytes, str] | None:
    for p in parts(data):
        d = p.get("inlineData") or p.get("inline_data")
        if d:
            return base64.b64decode(d["data"]), d.get("mimeType") or d.get("mime_type", "")
    return None
