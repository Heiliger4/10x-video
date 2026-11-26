"""Procedural score: an original instrumental composed in code (no AI model), timed to the scenes.

Musical choices, from storyboard.music and the cue list:
  scale   tizita minor on D (D E F A Bb), the pentatonic mode of Ethiopian songs of longing/memory
  krar    Karplus-Strong plucked strings playing a 4-bar theme and arpeggios
  pad     soft string-like chords: Dm - Bb - Dm - A(sus4)
  drum    a soft low hand drum (kebero-like) with a light 6/8-feel pattern
Each scene gets an intensity from the cues: s1 calm, s2/s3 playful (drum in), s4 reverent
(pad up, no drum), s5 warm, s6 theme returns and swells into the end card.
Deterministic: the same timings and seed give the same audio.
"""
import numpy as np

SR = 48000
D3 = 146.83
# tizita minor degrees in semitones above D: D E F A Bb
SCALE = [0, 2, 3, 7, 8]


def hz(degree, octave=0):
    o, i = divmod(degree, len(SCALE))
    return D3 * 2 ** ((SCALE[i] + 12 * (o + octave)) / 12)


def pluck(freq, dur, rng, bright=0.5):
    """Karplus-Strong string."""
    n = int(SR * dur)
    p = max(2, int(SR / freq))
    buf = rng.uniform(-1, 1, p)
    out = np.empty(n)
    decay = 0.996 - 0.004 * (1 - bright)
    for i in range(n):  # tight loop, but notes are short
        out[i] = buf[i % p]
        buf[i % p] = decay * 0.5 * (buf[i % p] + buf[(i + 1) % p])
    env = np.minimum(1, np.arange(n) / (0.003 * SR))
    return out * env


def pad_chord(freqs, dur):
    t = np.arange(int(SR * dur)) / SR
    sig = np.zeros_like(t)
    for f in freqs:
        for det in (-0.6, 0.6):  # two slightly detuned voices per note
            ff = f * 2 ** (det / 1200 * 10)
            sig += np.sin(2 * np.pi * ff * t) + 0.3 * np.sin(4 * np.pi * ff * t) + 0.12 * np.sin(6 * np.pi * ff * t)
    a, r = min(1.5, dur / 3), min(1.5, dur / 3)
    env = np.minimum(1, np.minimum(t / a, (dur - t) / r))
    return sig * env / (len(freqs) * 2.4)


def drum(rng, accent=1.0):
    n = int(SR * 0.35)
    t = np.arange(n) / SR
    f = 55 + 45 * np.exp(-t * 30)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 11)
    slap = rng.normal(0, 1, n) * np.exp(-t * 60) * 0.15
    return (body + slap) * accent


def add(track, sig, start_s, ch_gain):
    i = int(start_s * SR)
    if i >= track.shape[1]:
        return
    j = min(track.shape[1], i + len(sig))
    for c, g in enumerate(ch_gain):
        track[c, i:j] += sig[: j - i] * g


# theme: 4 bars of 4 beats, (degree, beats); degree index into extended scale
THEME = [(5, 1), (7, 1), (6, 2), (5, 1), (3, 1), (4, 2), (3, 1), (2, 1), (1, 1), (2, 1), (0, 4)]
CHORDS = [[0, 3, 7], [-4, 0, 3], [0, 3, 7], [-5, 0, 2]]  # semitones from D3: Dm, Bb, Dm, Asus4 (A D E)

# per-cue intensity: (krar density, drum on, pad gain, theme)
MOODS = {
    "calm":     (0.35, False, 0.8, True),
    "playful":  (0.8, True, 0.6, False),
    "reverent": (0.25, False, 1.1, False),
    "warm":     (0.55, True, 0.9, False),
    "finale":   (0.6, False, 1.2, True),
}
SCENE_MOOD = {"s1": "calm", "s2": "playful", "s3": "playful", "s4": "reverent", "s5": "warm", "s6": "finale"}


def compose(scenes, total_s, bpm=76, seed=11):
    """scenes: list of (scene_id, start_s, end_s). Returns stereo float array (2, n)."""
    rng = np.random.default_rng(seed)
    beat = 60 / bpm
    bar = 4 * beat
    track = np.zeros((2, int(SR * (total_s + 2))))
    # pad: continuous chord cycle, gain follows the scene
    t, k = 0.0, 0
    while t < total_s:
        sid = next((s for s, a, b in scenes if a <= t < b), scenes[-1][0])
        _, _, pg, _ = MOODS[SCENE_MOOD.get(sid, "calm")]
        freqs = [D3 * 2 ** (s / 12) for s in CHORDS[k % 4]]
        add(track, pad_chord(freqs, bar * 1.15) * 0.22 * pg, t, (0.9, 1.0))
        t += bar
        k += 1
    for sid, a, b in scenes:
        density, drums, _, theme = MOODS[SCENE_MOOD.get(sid, "calm")]
        if theme:  # theme once at the start of the scene, then arpeggios
            t = a + beat
            for deg, beats in THEME:
                if t > b:
                    break
                add(track, pluck(hz(deg), beats * beat + 0.8, rng, 0.6) * 0.32, t, (1.0, 0.8))
                t += beats * beat
        else:
            t = a
        # eighth-note arpeggio over the scene, thinned by density
        step = beat / 2
        i = 0
        while t < b:
            if rng.random() < density:
                chord = CHORDS[int(t // bar) % 4]
                deg_hz = D3 * 2 ** ((chord[i % 3] + 12) / 12)
                add(track, pluck(deg_hz, 1.2, rng, 0.4) * 0.16, t, (0.7, 1.0) if i % 2 else (1.0, 0.7))
            if drums:
                pos = i % 8
                if pos in (0, 3, 6):  # 3+3+2 feel
                    add(track, drum(rng, 1.0 if pos == 0 else 0.6) * 0.35, t, (1.0, 1.0))
            t += step
            i += 1
    # final swell: sustained Dm under the end card
    end = scenes[-1][2]
    add(track, pad_chord([D3 / 2, D3, D3 * 2 ** (3 / 12), D3 * 1.5], total_s - end + 2) * 0.35, end - 0.5,
        (1.0, 1.0))
    add(track, pluck(hz(0, 1), 4, rng, 0.7) * 0.3, end, (1.0, 1.0))
    track = track[:, : int(SR * total_s)]
    peak = np.abs(track).max() or 1
    return track / peak * 0.8
