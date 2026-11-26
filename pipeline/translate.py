"""Stage: translate. For every language in storyboard.languages other than the first (the source),
translate each scene's narration and the end card with Gemini, into translations/<lang>.json.

Each entry stores the hash of the English it came from. On rerun an entry is kept as-is while its
source hash matches, so hand corrections by a native speaker survive; it is retranslated only when
the English changes. Set "reviewed": true in the file once a native speaker has checked it.
"""
import json
import re
import sys

from common import ROOT, gemini, input_hash, log_run, text_of
from storyboard import load

# 3.5 Flash first: on 2026-11-25 3.8 Flash returned 503 "high demand" on most calls (FAILURES.md)
MODELS = ["gemini-3.5-flash", "gemini-3.8-flash", "gemini-3.5-flash-lite"]
NAMES = {"am": "Amharic (አማርኛ), written in Ge'ez script"}
TDIR = ROOT / "translations"
# letters from scripts that must never appear in an Amharic narration (seen in E13: Hebrew, Arabic, Devanagari)
FOREIGN = {"am": re.compile(r"[\u0590-\u05FF\u0600-\u06FF\u0900-\u097F\u0400-\u04FF]")}

PROMPT = """Translate this narration for a short documentary into natural spoken {name}.
It will be read aloud by a text-to-speech narrator to Ethiopian families, so write the way a warm
storyteller speaks, not word-for-word. Keep the meaning and every story beat. Keep it about the same
length. Write the herder's name as ካልዲ (Kaldi). Return only the translation, no notes.

{text}"""


def translate(text, lang, what):
    last = None
    for model in MODELS:
        try:
            d = gemini(model, {"contents": [{"parts": [{"text": PROMPT.format(name=NAMES.get(lang, lang), text=text)}]}],
                               "generationConfig": {"temperature": 0.3}},
                       stage="translate", shot=what, params={"lang": lang, "temperature": 0.3}, retries=2, timeout=90)
            out = text_of(d).strip()
            if out:
                return out, model
        except Exception as e:  # noqa: BLE001
            last = e
    raise RuntimeError(f"translation failed for {what}: {last}")


def main():
    sb = load()
    TDIR.mkdir(exist_ok=True)
    for lang in sb.get("languages", ["en"])[1:]:
        path = TDIR / f"{lang}.json"
        doc = json.loads(path.read_text()) if path.exists() else {"lang": lang, "reviewed": False}
        doc.setdefault("scenes", {})
        doc.setdefault("end_card", {})
        items = [("scenes", sc["id"], sc["narration"]) for sc in sb["scenes"]]
        items += [("end_card", k, sb["end_card"][k]) for k in ("title", "tagline", "disclaimer")]
        changed = 0
        for section, key, src in items:
            h = input_hash(src)
            cur = doc[section].get(key)
            if cur and cur.get("source_hash") == h:
                log_run(stage="translate", shot=key, lang=lang, cache="hit")
                continue
            text, model = translate(src, lang, key)
            doc[section][key] = {"source_hash": h, "model": model, "text": text}
            doc["reviewed"] = False
            changed += 1
            path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n")  # keep progress
            print(f"  {lang} {key}: {text[:60]}…")
        path.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
        bad = [k for sec in ("scenes", "end_card") for k, v in doc[sec].items()
               if lang in FOREIGN and FOREIGN[lang].search(v["text"])]
        if bad:
            log_run(stage="translate", lang=lang, ok=False, error=f"foreign script in {bad}")
            print(f"  WARNING {lang}: letters from another script in {bad}; fix translations/{lang}.json",
                  file=sys.stderr)
        print(f"translate {lang}: {changed} new, {len(items) - changed} kept, reviewed={doc['reviewed']}")


if __name__ == "__main__":
    main()
