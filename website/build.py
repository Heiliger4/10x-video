"""Build the showcase website (plain static files: deploy to Vercel, HF Spaces, GitHub Pages...).

Everything web lives in website/:  src/ (style.css, app.js: the design), build.py + diagram.py (this generator),
public/ (the built site that gets deployed). Run: make site    Deploy: make deploy

Generated from the repository, nothing hand-written per film. Written into website/public/:
  index.html         app shell; src/app.js renders Film, Storyboard, Pipeline, Telemetry, Journal from data.json
  data.json          storyboard, timings per language, log statistics, journal entries, architecture diagram
  docs/*.html        the markdown docs as pages
  media/             web-size films (720p), posters, keyframes, subtitles
  files/             storyboard.json, runs.jsonl, am.json (the raw evidence)
The byline is "Kidus Paulos"; override with SITE_AUTHOR="Other Name" make site.
"""
import collections
import html
import json
import os
import re
import shutil
import statistics
import subprocess
from concurrent.futures import ThreadPoolExecutor

import markdown

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import diagram  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUTPUTS = ROOT / "outputs"
SITE = ROOT / "website" / "public"
AUTHOR = os.environ.get("SITE_AUTHOR", "Kidus Paulos")
SITE_URL = "https://10x-video.vercel.app"
REPO = "https://github.com/Heiliger4/10x-video"
MEDIA = SITE / "media"
WEB = ROOT / "website" / "src"
FILMS = [("en", "9x16", "720:1280"), ("en", "16x9", "1280:720"), ("am", "9x16", "720:1280"), ("am", "16x9", "1280:720")]
DOCS = [("README", "Overview"), ("ARCHITECTURE", "Architecture"), ("DESIGN", "Design & audience"),
        ("EXPERIMENTS", "Experiments"), ("FAILURES", "Failures"), ("COSTS", "Costs"), ("ETHICS", "Ethics & labelling"),
        ("STORY", "Full narration")]
STAGE_NAMES = {"translate": "Translate", "narration": "Narration", "verify-narration": "Voice check", "verify-final": "Voice check",
               "keyframes": "Keyframes", "shots": "Shots", "music": "Music", "assemble": "Assemble",
               "smoke": "Smoke tests", "smoke-narration": "Smoke tests"}
FAIL_LABELS = [("exceeded your current quota", "Free-tier quota exceeded"), ("high demand", "Model overloaded (503)"),
               ("ZeroGPU", "ZeroGPU daily limit"), ("pre-paid credits", "Paid credits required"),
               ("deprecated", "Model removed by provider (410)"), ("sufficient permissions", "Token lacks permission (403)"),
               ("Max retries", "Network error"), ("NameResolution", "Network error"), ("not found", "Model not found")]


def run(cmd):
    return subprocess.run(cmd, check=True, capture_output=True, text=True)


def encode(job):
    lang, aspect, size = job
    src = OUTPUTS / "final" / f"film_{lang}_{aspect}.mp4"
    dst = MEDIA / f"film_{lang}_{aspect}.mp4"
    if not (dst.exists() and dst.stat().st_mtime > src.stat().st_mtime):
        run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vf", f"scale={size}", "-c:v", "libx264",
             "-preset", "veryfast", "-crf", "27", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k",
             "-movflags", "+faststart", str(dst)])
        run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "4", "-i", str(src), "-frames:v", "1", "-vf",
             f"scale={size}", "-q:v", "4", str(dst.with_suffix(".jpg"))])
    return dst.name, f"{dst.stat().st_size / 1e6:.1f} MB"


def wan_data():
    """The Kaggle / Wan 2.2 section: encode the Wan films (if built), copy the raw clips, summarise timings.json."""
    clips = OUTPUTS / "clips"
    if not (clips / "timings.json").exists():
        return {"available": False}
    t = json.loads((clips / "timings.json").read_text())
    ok = {x["shot"]: x for x in t if x["status"] == "ok"}
    failed = collections.Counter(x["status"] for x in t if x["status"] != "ok")
    (MEDIA / "clips").mkdir(parents=True, exist_ok=True)
    for shot in ok:
        shutil.copyfile(clips / f"{shot}.mp4", MEDIA / "clips" / f"{shot}.mp4")
    films, jobs = {}, []
    for lang, aspect, size in FILMS:
        src = OUTPUTS / "final_wan" / f"film_{lang}_{aspect}.mp4"
        if src.exists():
            jobs.append((lang, aspect, size, src))

    def enc(j):
        lang, aspect, size, src = j
        dst = MEDIA / f"wan_{lang}_{aspect}.mp4"
        if not (dst.exists() and dst.stat().st_mtime > src.stat().st_mtime):
            run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-vf", f"scale={size}", "-c:v", "libx264", "-preset",
                 "veryfast", "-crf", "27", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k", "-movflags", "+faststart", str(dst)])
            run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "4", "-i", str(src), "-frames:v", "1", "-vf", f"scale={size}",
                 "-q:v", "4", str(dst.with_suffix(".jpg"))])
        return lang, aspect

    with ThreadPoolExecutor(max_workers=2) as ex:
        for lang, aspect in ex.map(enc, jobs):
            films.setdefault(lang, []).append(aspect)
    first = next(iter(ok.values()))
    return {"available": True, "films": films, "model": first["model"],
            "clips": [{k: x[k] for k in ("shot", "seconds", "gpu_minutes", "size", "frames", "steps", "offload")} for x in ok.values()],
            "gpu_minutes": round(sum(x["gpu_minutes"] for x in ok.values()), 1),
            "gpu_minutes_all": round(sum(x["gpu_minutes"] for x in t), 1), "attempts": len(t), "failed": dict(failed)}


def short(msg):
    for needle, label in FAIL_LABELS:
        if needle.lower() in msg.lower():
            return label
    return re.sub(r"\s+", " ", msg)[:80]


def log_stats():
    rows = [json.loads(l) for l in (ROOT / "runs.jsonl").read_text().splitlines() if l.strip()]
    stages = collections.OrderedDict()
    models, fails = collections.Counter(), collections.defaultdict(lambda: {"n": 0, "stages": set()})
    tot = collections.Counter()
    for r in rows:
        st = STAGE_NAMES.get(r.get("stage"), r.get("stage") or "other")
        s = stages.setdefault(st, {"stage": st, "ok": 0, "fail": 0, "hits": 0, "lat": []})
        if r.get("cache") == "hit":
            s["hits"] += 1; tot["hits"] += 1
        elif r.get("ok") is True:
            s["ok"] += 1; tot["ok"] += 1
            if r.get("latency_s") is not None:
                s["lat"].append(r["latency_s"])
            if r.get("model"):
                models[(r["model"], r.get("provider") or "")] += 1
        elif r.get("ok") is False:
            s["fail"] += 1; tot["fail"] += 1
            label = short(r.get("error") or "")
            key = (label, r.get("model") or r.get("provider") or "")
            fails[key]["n"] += 1
            fails[key]["stages"].add(st)
    out = []
    for s in stages.values():
        lat = s.pop("lat")
        s["median_s"] = round(statistics.median(lat), 2) if lat else None
        s["total_s"] = round(sum(lat), 1)
        out.append(s)
    out.sort(key=lambda s: -(s["ok"] + s["fail"] + s["hits"]))
    return {"rows": len(rows), "ok": tot["ok"], "fail": tot["fail"], "hits": tot["hits"], "stages": out,
            "models": [{"model": m, "provider": p, "n": n} for (m, p), n in models.most_common(12)],
            "failures": [{"label": l, "model": m, "n": v["n"], "stages": sorted(v["stages"])}
                         for (l, m), v in sorted(fails.items(), key=lambda kv: -kv[1]["n"])[:12]]}


def md_html(text):
    return markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists"])


def journal(name, kind):
    """Split FAILURES.md / EXPERIMENTS.md at '## ' headings into cards."""
    text = (ROOT / f"{name}.md").read_text()
    out = []
    for part in re.split(r"^## ", text, flags=re.M)[1:]:
        head, _, body = part.partition("\n")
        m = re.match(r"(\d{4}-\d{2}-\d{2})\s+—\s+(.*)", head)
        e = re.match(r"(E\d+)\s+—\s+(.*)", head)
        out.append({"kind": kind, "date": m.group(1) if m else None, "id": e.group(1) if e else None,
                    "title": (m or e).group(2) if (m or e) else head, "html": md_html(body)})
    return out


def probe(path):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)]).stdout)


def build_data(sb):
    tr = json.loads((ROOT / "translations" / "am.json").read_text())
    films, scenes = {}, []
    for lang in ("en", "am"):
        narr = json.loads((OUTPUTS / "narration" / lang / "manifest.json").read_text())
        tl = json.loads((OUTPUTS / "shots" / lang / "timeline.json").read_text())
        t, sc_times = 0.0, {}
        for n in narr:
            sc_times[n["scene"]] = [round(t, 2), round(t + n["duration_s"], 2)]
            t += n["duration_s"] + n["pause_after_s"]
        films[lang] = {"duration": round(probe(MEDIA / f"film_{lang}_16x9.mp4"), 1), "scenes": sc_times,
                       "shots": {s["shot"]: [s["start_s"], s["duration_s"]] for s in tl}}
    for sc in sb["scenes"]:
        scenes.append({"id": sc["id"], "title": sc["title"],
                       "narration": {"en": sc["narration"], "am": tr["scenes"][sc["id"]]["text"]},
                       "shots": [{k: sh.get(k) for k in ("id", "size", "reason", "image_prompt", "motion_prompt",
                                                         "motion", "seed")} for sh in sc["shots"]]})
    return {"title": sb["title"], "logline": sb["logline"], "audience": sb["audience"], "intent": sb["intent"],
            "style_block": sb["style_block"], "characters": sb["characters"], "films": films, "scenes": scenes,
            "end_card": sb["end_card"], "amharic_reviewed": tr.get("reviewed", False),
            "author": AUTHOR, "repo": REPO, "links": {k: v for k, v in json.loads((WEB / "links.json").read_text()).items() if not k.startswith("_")}, "stats": log_stats(),
            "journal": {"failures": journal("FAILURES", "failure"), "experiments": journal("EXPERIMENTS", "experiment")},
            "wan": wan_data(), "docs": [{"name": n, "title": t} for n, t in DOCS if n != "STORY"], "diagram": diagram.html_block()}


MARK = ('<svg viewBox="0 0 32 32" width="30" height="30" aria-hidden="true"><rect width="32" height="32" rx="9" '
        'fill="var(--accent-fill)"/><ellipse cx="16" cy="17" rx="7" ry="9" fill="none" stroke="#fff" stroke-width="2.2" '
        'transform="rotate(25 16 17)"/><path d="M12.5 10.5c3 2.5 4 6 3.2 11" fill="none" stroke="#fff" stroke-width="2.2" '
        'stroke-linecap="round"/></svg>')

SHELL = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title>
<meta name="description" content="An AI-assisted short film about the Ethiopian legend of Kalid and the discovery of coffee, built by a reproducible pipeline.">
<meta name="theme-color" content="#0a1322">
<meta name="author" content="Kidus Paulos">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Crect width='32' height='32' rx='8' fill='%232563eb'/%3E%3Cellipse cx='16' cy='17' rx='7' ry='9' fill='none' stroke='white' stroke-width='2.4' transform='rotate(25 16 17)'/%3E%3C/svg%3E">
<meta property="og:type" content="website"><meta property="og:site_name" content="The Goat That Changed the World">
<meta property="og:title" content="{title}"><meta property="og:description" content="A film by Kidus Paulos: the Ethiopian legend of Kalid and the discovery of coffee, in English and Amharic. AI-assisted, built by a reproducible pipeline.">
<meta property="og:image" content="{site}/assets/img/og.jpg"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image"><meta name="twitter:image" content="{site}/assets/img/og.jpg">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,700&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&family=Noto+Sans+Ethiopic:wght@400;600&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{p}assets/style.css">
<script>try{{var t=localStorage.getItem('theme');if(t)document.documentElement.dataset.theme=t}}catch(e){{}}</script>
</head><body>
<a class="skip" href="#app">Skip to content</a>
<div class="shell">
<aside class="rail"><a class="brand" href="{p}index.html#film">{mark}<span><b>The Goat That Changed the World</b><small>Heritage Short</small></span></a>
<nav class="nav" aria-label="Sections">{nav}</nav>
<div class="rail-h">Documents</div><nav class="nav docs" aria-label="Documents">{docs}</nav>
{credit}
<button class="theme" id="theme" type="button" aria-label="Switch light or dark theme">Theme</button></aside>
<main id="app" tabindex="-1">{body}</main></div>
<footer class="foot">{by}<b>Made with AI.</b> Narration by Gemini text-to-speech (English) and Microsoft Ameha (Amharic), images by FLUX.1 schnell, score composed in code. The story of Kalid is a traditional legend, not a verified historical account.<span class="foot-note">Independent submission to the 10 Academy AI-Content Generation challenge. This is not an official 10 Academy website; the 10 Academy name and logo belong to their owners.</span></footer>
{script}</body></html>"""

ROUTES = [("film", "Film"), ("review", "For reviewers"), ("storyboard", "Storyboard"), ("pipeline", "Pipeline"), ("wan", "Kaggle · Wan 2.2"), ("telemetry", "Telemetry"), ("journal", "Journal")]


def page(title, body, prefix, active, script):
    nav = "".join(f'<a href="{prefix}index.html#{r}" data-route="{r}"{" aria-current=page" if r == active else ""}>{t}</a>'
                  for r, t in ROUTES)
    docs = "".join(f'<a href="{prefix}docs/{n}.html"{" aria-current=page" if n == active else ""}>{t}</a>' for n, t in DOCS)
    initials = "".join(w[0] for w in AUTHOR.split()[:2]).upper()
    credit = (f'<div class="credit"><span class="avatar" aria-hidden="true">{html.escape(initials)}</span><div>'
              f'<b>{html.escape(AUTHOR)}</b><a href="{REPO}" target="_blank" rel="noopener">Source on GitHub ↗</a></div></div>')
    by = f'<span class="foot-by">© 2026 {html.escape(AUTHOR)}</span>'
    return SHELL.format(title=html.escape(title), p=prefix, mark=MARK, nav=nav, docs=docs, body=body, script=script,
                        credit=credit, by=by, site=SITE_URL)


def doc_body(name):
    known = {n for n, _ in DOCS}
    body = md_html((ROOT / f"{name}.md").read_text())

    def fix(m):
        href, label = m.group(1), m.group(2)
        if href.startswith(("http", "#", "mailto")):
            return m.group(0)
        if href.startswith("pipeline_diagram"):
            return f'<a href="../media/{href}">{label}</a>'
        stem = href.split("#")[0].removesuffix(".md")
        return f'<a href="{stem}.html">{label}</a>' if href.endswith(".md") and stem in known else label

    body = re.sub(r'<a href="([^"]+)">(.*?)</a>', fix, body, flags=re.S)
    body = body.replace('src="pipeline_diagram.png"', 'src="../media/pipeline_diagram.png"')
    if name == "ARCHITECTURE":
        # replace the text drawing under "Stages" with the real diagram; keep the text version folded underneath
        body = re.sub(r"<pre><code>(.*?)</code></pre>", lambda m: diagram.html_block() +
                      '<details class="j" style="margin:14px 0"><summary>Text version of the diagram</summary><div class="inner">'
                      f"<pre><code>{m.group(1)}</code></pre></div></details>", body, count=1, flags=re.S)
    return '<article class="doc">' + body + "</article>"


def main():
    sb = json.loads((ROOT / "storyboard.json").read_text())
    for d in ("docs", "files", "assets", "media/shots"):
        (SITE / d).mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=2) as ex:
        for name, info in ex.map(encode, FILMS):
            print(f"  media/{name}: {info}")
    for sc in sb["scenes"]:
        for sh in sc["shots"]:
            run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(OUTPUTS / "keyframes" / f"{sh['id']}.png"),
                 "-vf", "scale=720:720", "-q:v", "4", str(MEDIA / "shots" / f"{sh['id']}.jpg")])
    for f in ("style.css", "app.js"):
        shutil.copyfile(WEB / f, SITE / "assets" / f)
    for f in ("pipeline_diagram.png", "pipeline_diagram.svg"):          # the whole-flow picture
        if (ROOT / f).exists():
            shutil.copyfile(ROOT / f, MEDIA / f)
    (SITE / "assets" / "img").mkdir(parents=True, exist_ok=True)
    for f in (WEB / "img").iterdir():
        shutil.copyfile(f, SITE / "assets" / "img" / f.name)
    data = build_data(sb)
    (SITE / "data.json").write_text(json.dumps(data, ensure_ascii=False))
    (SITE / "index.html").write_text(page(
        "The Goat That Changed the World", '<div id="loading" class="loading">Loading…</div>', "", "film",
        '<script src="assets/app.js"></script>'))
    for name, title in DOCS:
        (SITE / "docs" / f"{name}.html").write_text(page(
            f"{title} · The Goat That Changed the World", doc_body(name), "../", name,
            '<script src="../assets/app.js"></script>'))
    for src, dst in [("storyboard.json", "storyboard.json"), ("runs.jsonl", "runs.jsonl"), ("translations/am.json", "am.json")]:
        shutil.copyfile(ROOT / src, SITE / "files" / dst)
    for k, code in (("english", "en"), ("amharic", "am")):
        shutil.copyfile(OUTPUTS / "final" / f"subtitles_{code}.srt", MEDIA / f"subtitles_{k}.srt")
    (SITE / "README.md").write_text("---\ntitle: The Goat That Changed the World\nemoji: ☕\ncolorFrom: red\ncolorTo: yellow\n"
                                    "sdk: static\npinned: false\n---\n\nAI-assisted short film about the legend of Kalid.\n")
    (SITE / "vercel.json").write_text(json.dumps({"headers": [{"source": "/media/(.*)", "headers": [
        {"key": "Cache-Control", "value": "public, max-age=86400"}]}]}, indent=1))
    size = sum(p.stat().st_size for p in SITE.rglob("*") if p.is_file()) / 1e6
    print(f"site: {len(list(SITE.rglob('*.html')))} pages, {size:.0f} MB in {SITE}")


if __name__ == "__main__":
    main()
