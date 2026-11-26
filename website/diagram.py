"""Architecture diagram for the site: an SVG for wide screens and a vertical list for phones.
Colours come from the site's CSS variables (.dg-* classes in website/src/style.css), so it follows light/dark mode."""
import html

# (title, three short lines, note used on the phone layout)
STAGES = [
    ("Translate", ["English → Amharic", "Gemini Flash models", "your edits are kept"],
     "Gives the narration to the voice stage in each language."),
    ("Narration", ["Gemini speech", "one clip per scene", "transcript-checked"],
     "Its clip lengths set shot lengths and music timing."),
    ("Keyframes", ["FLUX.1 schnell", "one image per shot", "Cloudflare, then HF"],
     "Pictures feed the Shots stage."),
    ("Shots", ["pan & zoom, or Wan", "timed to the voice", "4 versions per shot"],
     "Cut to the length of the voice."),
    ("Music", ["composed in code", "tizita scale", "follows scene cues"],
     "Timed to each language's scenes."),
    ("Assemble", ["FFmpeg only", "ducking · subtitles", "−14 LUFS · end card"],
     "Mixes voice, music and shots into the final films."),
]
W, H = 1180, 600
BOX_W, GAP, X0, Y0, BOX_H = 150, 46, 25, 176, 120


def x(i):
    return X0 + i * (BOX_W + GAP)


def cx(i):
    return x(i) + BOX_W // 2


def esc(s):
    return html.escape(s)


def pill(cx_, y, text, size=12):
    w = len(text) * (size * 0.56) + 18
    return (f'<rect x="{cx_ - w / 2:.0f}" y="{y - size - 3}" width="{w:.0f}" height="{size + 10}" rx="9" class="dg-pill"/>'
            f'<text x="{cx_}" y="{y}" text-anchor="middle" class="dg-m dg-s">{esc(text)}</text>')


def svg():
    o = [f'<svg class="dg-svg" viewBox="0 0 {W} {H}" role="img" aria-labelledby="dg-t dg-d" xmlns="http://www.w3.org/2000/svg">',
         '<title id="dg-t">Pipeline architecture</title>',
         '<desc id="dg-d">storyboard.json feeds six stages: translate, narration, keyframes, shots, music and assemble. '
         'The narration length sets shot length and music timing. Every stage caches by a hash of its inputs and logs to runs.jsonl.</desc>',
         '<defs><marker id="ah" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
         '<path d="M0 0L10 5L0 10z" class="dg-ah"/></marker>'
         '<marker id="ah2" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto">'
         '<path d="M0 0L10 5L0 10z" class="dg-ah2"/></marker></defs>']
    # the contract
    o.append(f'<rect x="{W / 2 - 240}" y="16" width="480" height="76" rx="16" class="dg-hero"/>')
    o.append(f'<text x="{W / 2}" y="50" text-anchor="middle" class="dg-title dg-mono">storyboard.json</text>')
    o.append(f'<text x="{W / 2}" y="74" text-anchor="middle" class="dg-m">the contract · 6 scenes · 14 shots · checked by a JSON Schema</text>')
    # bus into every stage
    o.append(f'<path d="M{W / 2} 92 V132 M{cx(0)} 132 H{cx(5)}" class="dg-line"/>')
    o.append(f'<text x="{W / 2 + 14}" y="116" class="dg-m dg-s">every stage reads it</text>')
    for i in range(6):
        o.append(f'<path d="M{cx(i)} 132 V{Y0 - 3}" class="dg-line" marker-end="url(#ah)"/>')
    # stages
    for i, (title, lines, _) in enumerate(STAGES):
        o.append(f'<rect x="{x(i)}" y="{Y0}" width="{BOX_W}" height="{BOX_H}" rx="14" class="dg-box"/>')
        o.append(f'<circle cx="{x(i) + 22}" cy="{Y0 + 24}" r="12" class="dg-badge"/>'
                 f'<text x="{x(i) + 22}" y="{Y0 + 29}" text-anchor="middle" class="dg-bn">{i + 1}</text>')
        o.append(f'<text x="{x(i) + 42}" y="{Y0 + 29}" class="dg-title">{esc(title)}</text>')
        for k, ln in enumerate(lines):
            o.append(f'<text x="{x(i) + 14}" y="{Y0 + 58 + k * 20}" class="dg-m">{esc(ln)}</text>')
    # arrows between neighbours that really depend on each other
    mid = Y0 + BOX_H // 2
    for a, label in [(0, "text"), (2, "images"), (4, "score")]:
        o.append(f'<path d="M{x(a) + BOX_W + 3} {mid} H{x(a + 1) - 4}" class="dg-arc" marker-end="url(#ah2)"/>')
        o.append(f'<text x="{x(a) + BOX_W + GAP / 2}" y="{mid + 20}" text-anchor="middle" class="dg-m dg-s">{label}</text>')
    # the voice sets the timing: arcs from narration to shots and music, and shots to assemble
    bottom = Y0 + BOX_H
    for src, dst, depth, label in [(1, 3, 70, "voice length sets shot length"), (1, 4, 130, "scene timings set the score"),
                                   (3, 5, 70, "cut picture")]:
        sx, dx = cx(src) + (20 if depth == 130 else 0), cx(dst) + (-20 if depth == 130 else 0)
        if src == 3:
            sx = cx(3) + 20
        o.append(f'<path d="M{sx} {bottom + 2} C{sx} {bottom + depth}, {dx} {bottom + depth}, {dx} {bottom + 5}" '
                 f'class="dg-arc" marker-end="url(#ah2)"/>')
        o.append(pill((sx + dx) // 2, bottom + int(depth * 0.75) + 5, label))
    # cache + log band, and the output
    by = 452
    o.append(f'<rect x="{X0}" y="{by}" width="{W - 2 * X0}" height="62" rx="14" class="dg-band"/>')
    o.append(f'<text x="{X0 + 24}" y="{by + 27}" class="dg-title dg-sm">Cached by a hash of its inputs</text>')
    o.append(f'<text x="{X0 + 24}" y="{by + 47}" class="dg-m">change one shot and only that shot is regenerated</text>')
    o.append(f'<text x="{W / 2 + 20}" y="{by + 27}" class="dg-title dg-sm">Logged: one line per call in runs.jsonl</text>')
    o.append(f'<text x="{W / 2 + 20}" y="{by + 47}" class="dg-m">model, settings, seed, latency, cost and result</text>')
    o.append(f'<rect x="{W - 20 - 470}" y="532" width="470" height="44" rx="12" class="dg-hero"/>')
    o.append(f'<text x="{W - 20 - 235}" y="559" text-anchor="middle" class="dg-title dg-sm">English + Amharic films · 16:9 and 9:16 · subtitles</text>')
    o.append("</svg>")
    return "".join(o)


def tall():
    items = "".join(
        f'<li><span class="dg-badge-h">{i + 1}</span><div><b>{esc(t)}</b>'
        f'<span>{" · ".join(esc(l) for l in ls)}</span><em>{esc(note)}</em></div></li>'
        for i, (t, ls, note) in enumerate(STAGES))
    return (f'<div class="d-contract"><b class="mono">storyboard.json</b><span>the contract · every stage reads it · '
            f'checked by a JSON Schema</span></div><ol class="d-tall-list">{items}</ol>'
            '<div class="d-contract"><b>English + Amharic films</b><span>16:9 and 9:16 · subtitles</span></div>')


def html_block():
    return ('<figure class="diagram"><div class="d-wide">' + svg() + '</div><div class="d-tall">' + tall() +
            '</div><figcaption>The narration is made first because the voice sets the timing: shot lengths and the score '
            'are cut to it. Arrows show what feeds what; every stage reads the storyboard.</figcaption></figure>')


if __name__ == "__main__":
    print(len(html_block()), "bytes")
