"""Load and validate storyboard.json against schema/storyboard.schema.json. Every stage calls load()."""
import json
import sys

from jsonschema import Draft202012Validator

from common import ROOT

SB = ROOT / "storyboard.json"
SCHEMA = ROOT / "schema" / "storyboard.schema.json"


def load() -> dict:
    sb = json.loads(SB.read_text())
    v = Draft202012Validator(json.loads(SCHEMA.read_text()))
    errs = sorted(v.iter_errors(sb), key=lambda e: list(e.path))
    ids = [sh["id"] for sc in sb.get("scenes", []) for sh in sc.get("shots", [])]
    if len(ids) != len(set(ids)):
        errs.append(type("E", (), {"path": ["shots"], "message": "duplicate shot ids"})())
    for sc in sb.get("scenes", []):
        for sh in sc.get("shots", []):
            if not sh["id"].startswith(sc["id"] + "_"):
                errs.append(type("E", (), {"path": [sh["id"]], "message": f"shot id must start with {sc['id']}_"})())
    if errs:
        for e in errs:
            print(f"storyboard invalid at {'/'.join(map(str, e.path))}: {e.message}", file=sys.stderr)
        sys.exit(2)
    return sb


def expand(prompt: str, sb: dict) -> str:
    for cid, desc in sb["characters"].items():
        prompt = prompt.replace("{" + cid + "}", desc)
    return prompt


if __name__ == "__main__":
    sb = load()
    shots = sum(len(s["shots"]) for s in sb["scenes"])
    words = sum(len(s["narration"].split()) for s in sb["scenes"])
    print(f"storyboard OK: {len(sb['scenes'])} scenes, {shots} shots, {words} narration words")


def languages(sb: dict) -> list[str]:
    return sb.get("languages", [sb["language"]])


def localized(sb: dict, lang: str) -> dict:
    """Storyboard with narration, end card and voice style in `lang`. Fails if the translation is stale."""
    import copy
    from common import input_hash
    out = copy.deepcopy(sb)
    out["voice"]["style"] = sb["voice"].get("style_by_lang", {}).get(lang, sb["voice"]["style"])
    if lang == languages(sb)[0]:
        return out
    path = ROOT / "translations" / f"{lang}.json"
    if not path.exists():
        sys.exit(f"missing {path.name}: run `make translate`")
    tr = json.loads(path.read_text())
    for sc in out["scenes"]:
        t = tr["scenes"].get(sc["id"])
        if not t or t["source_hash"] != input_hash(sc["narration"]):
            sys.exit(f"{path.name}: {sc['id']} is missing or out of date with storyboard.json; run `make translate`")
        sc["narration"] = t["text"]
    for k in ("title", "tagline", "disclaimer"):
        t = tr["end_card"].get(k)
        if not t or t["source_hash"] != input_hash(sb["end_card"][k]):
            sys.exit(f"{path.name}: end_card.{k} is missing or out of date; run `make translate`")
        out["end_card"][k] = t["text"]
    out["end_card"]["disclaimer"] += "\n" + sb["end_card"]["disclaimer"]  # keep the English label too
    out["language"] = lang
    return out
