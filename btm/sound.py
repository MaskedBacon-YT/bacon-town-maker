"""Every sound effect and all background music are made from maths, right here. Nothing is downloaded, so everything
is free to use anywhere. Your own files win: put them in my_sounds/<name>.wav, or music in stories/<name>/music.mp3."""
import glob
import math
import os

import numpy as np

from . import home
from .voice import RATE, loud_parts, read_sound, write_sound

R = np.random.default_rng(4)


def _t(s):
    return np.arange(int(s * RATE)) / RATE


def _noise(s, low=0, high=20000):
    """Noise that only has pitches between low and high."""
    n = int(s * RATE)
    f = np.fft.rfft(R.standard_normal(n))
    hz = np.fft.rfftfreq(n, 1 / RATE)
    f *= 1 / (1 + (hz / max(1, high)) ** 6) * (1 - 1 / (1 + (hz / max(1e-3, low)) ** 6) if low else 1)
    w = np.fft.irfft(f, n)
    return w / (np.abs(w).max() + 1e-9)


def _fade(s, up=.003, power=6.0):
    t = _t(s)
    return np.minimum(1, t / up) * np.exp(-power * t / s)


def _tone(s, a, b=None, shape="sine"):
    t = _t(s)
    hz = a * (b / a) ** (t / s) if b else np.full(len(t), float(a))
    ph = 2 * np.pi * np.cumsum(hz) / RATE
    return np.sin(ph) if shape == "sine" else 2 / np.pi * np.arcsin(np.sin(ph)) if shape == "soft" else np.sign(np.sin(ph)) * .6


def _bell(s, notes, power=5):
    out = np.zeros(int(s * RATE))
    for n in notes:
        for k, v in ((1, 1), (2.0, .4), (3.01, .22), (4.2, .1)):
            out += _tone(s, n * k) * v * _fade(s, power=power * (1 + .4 * k))
    return out / len(notes)


def _late(wave, seconds):
    return np.concatenate([np.zeros(int(seconds * RATE)), wave])


def _sum(*waves):
    out = np.zeros(max(map(len, waves)))
    for w in waves:
        out[:len(w)] += w
    return out


EFFECTS = {
    "step": lambda: _sum(_noise(.09, 120, 1500) * _fade(.09, .002, 7), _tone(.07, 130, 70) * _fade(.07) * .6) * .5,
    "thud": lambda: _sum(_tone(.28, 120, 42) * _fade(.28, .002, 6), _noise(.1, 60, 900) * _fade(.1) * .5),
    "bodyfall": lambda: _sum(_tone(.4, 95, 36) * _fade(.4, .002, 6), _noise(.25, 80, 1400) * _fade(.25, .002, 7) * .7,
                             _late(_tone(.2, 90, 45) * _fade(.2) * .4, .12)),
    "punch": lambda: _sum(_tone(.2, 210, 50) * _fade(.2, .001, 6), _noise(.12, 500, 5000) * _fade(.12, .001, 8) * .8),
    "slap": lambda: _noise(.13, 900, 7000) * _fade(.13, .001, 9),
    "whoosh": lambda: _noise(.36, 300, 2600) * np.sin(np.pi * _t(.36) / .36) ** 2.5 * .8,
    "cloth": lambda: _noise(.2, 700, 4500) * np.sin(np.pi * _t(.2) / .2) ** 2 * .3,
    "pop": lambda: _tone(.09, 380, 900) * _fade(.09, .002, 4) * .7,
    "poof": lambda: _sum(_noise(.45, 150, 1800) * _fade(.45, .01, 5), _tone(.14, 260, 90) * _fade(.14) * .5),
    "boing": lambda: np.sin(2 * np.pi * np.cumsum(190 + 120 * np.sin(2 * np.pi * 13 * _t(.6)) * np.exp(-4 * _t(.6))) / RATE) * _fade(.6, .004, 4) * .7,
    "ding": lambda: _bell(1.1, [1318.5]) * .6,
    "sparkle": lambda: _sum(*[_late(_bell(.5, [n]) * .35, i * .055) for i, n in enumerate((1568, 1975, 2349, 2637, 3136))]),
    "sting": lambda: _sum(_bell(1.1, [311, 330, 466], 3.5) * .5, _tone(.9, 82, 78, "soft") * _fade(.9, .004, 3) * .6),
    "rise": lambda: (_tone(.7, 180, 720, "soft") * .4 + _noise(.7, 600, 4000) * .22) * (_t(.7) / .7) ** 1.6,
    "slide_down": lambda: _tone(.6, 780, 150, "soft") * _fade(.6, .01, 2.5) * .5,
    "clink": lambda: _bell(.4, [2210, 3320], 7) * .6,
    "shutter": lambda: _sum(_noise(.03, 1500, 9000) * _fade(.03, .001, 5), _late(_noise(.05, 900, 7000) * _fade(.05, .001, 6), .07)),
    "munch": lambda: _sum(*[_late(_noise(.05, 700, 3800) * _fade(.05, .003, 5) * .6, i * .07) for i in range(3)]),
    "knock": lambda: _sum(_tone(.12, 260, 150) * _fade(.12, .001, 7), _noise(.04, 300, 2500) * _fade(.04, .001, 7) * .5),
    "door": lambda: _sum(np.sin(2 * np.pi * np.cumsum(150 + 60 * np.sin(2 * np.pi * 3 * _t(.7))) / RATE) * _noise(.7, 100, 1200) * .7,
                         _late(_tone(.2, 110, 50) * _fade(.2), .66)),
    "heartbeat": lambda: _sum(_tone(.16, 70, 42) * _fade(.16, .004, 5), _late(_tone(.18, 60, 38) * _fade(.18, .004, 5) * .8, .24)),
    "bell": lambda: _bell(3.0, [196, 233], 4) * .9,
    "blow_out": lambda: _noise(.4, 500, 3500) * np.exp(-((_t(.4) - .12) / .08) ** 2) * .8,
    "thunder": lambda: _noise(2.4, 25, 260) * _fade(2.4, .02, 4) * (1 + .5 * np.sin(2 * np.pi * 3.1 * _t(2.4))),
    "engine": lambda: (_tone(2.2, 62, 74, "soft") + _noise(2.2, 60, 500) * .5) * np.sin(np.pi * _t(2.2) / 2.2) ** 2 * .6,
    "scream": lambda: _noise(.6, 900, 2600) * _fade(.6, .01, 3) * .3,
    "glass": lambda: _sum(_noise(.1, 2000, 12000) * _fade(.1, .001, 6), *[_late(_bell(.3, [R.uniform(2200, 5200)], 8) * .35, .03 * i) for i in range(7)]),
    "wind": lambda: _noise(3, 120, 700) * np.sin(np.pi * _t(3) / 3) ** 1.5 * .5,
    "alarm": lambda: _tone(1.2, 880, None, "square") * (np.sin(2 * np.pi * 3 * _t(1.2)) > 0) * .4,
}
_ready = {}


def effect(name):
    if name not in _ready:
        own = [p for p in glob.glob(home("my_sounds", name + ".*"))]
        if own:
            _ready[name] = read_sound(own[0])
        elif name in EFFECTS:
            w = EFFECTS[name]()
            _ready[name] = (w / (np.abs(w).max() + 1e-9) * .8).astype(np.float32)
        else:
            from . import Oops
            raise Oops(f'There is no sound called "{name}". Sounds: {", ".join(sorted(EFFECTS))}. '
                       "Or put your own file in my_sounds.")
    return _ready[name]


# ---- music ---------------------------------------------------------------------------------------------------------
def _hz(n):
    return 440 * 2 ** ((n - 69) / 12)


#        beats/min, chords (midi notes), melody chance, pluck, low drum, brightness
MOODS = {
    "calm": (76, [(57, 60, 64, 69), (53, 57, 60, 65), (48, 55, 60, 64), (55, 59, 62, 67)], .55, True, False, 1500),
    "happy": (112, [(60, 64, 67, 72), (57, 60, 64, 69), (65, 69, 72, 77), (55, 59, 62, 67)], .75, True, True, 2600),
    "tense": (88, [(45, 52, 57, 60), (45, 53, 57, 60), (44, 52, 56, 59), (45, 52, 57, 60)], .35, True, True, 900),
    "sad": (66, [(57, 60, 64, 71), (53, 57, 60, 67), (55, 60, 62, 67), (52, 55, 59, 64)], .5, True, False, 1200),
    "scary": (60, [(38, 45, 50, 53), (38, 44, 50, 53), (37, 44, 49, 52), (38, 45, 50, 51)], .22, False, True, 600),
    "epic": (124, [(45, 52, 57, 64), (41, 53, 57, 60), (48, 55, 60, 64), (43, 55, 59, 62)], .5, True, True, 1800),
}


def _soften(w, hz):
    f = np.fft.rfft(w)
    f *= 1 / (1 + (np.fft.rfftfreq(len(w), 1 / RATE) / hz) ** 3)
    return np.fft.irfft(f, len(w))


def _room(w, seconds=1.6, much=.3):
    n = int(seconds * RATE)
    tail = R.standard_normal((n,)) * np.exp(-5 * np.arange(n) / n)
    size = 1 << (len(w) + n).bit_length()
    wet = np.fft.irfft(np.fft.rfft(w, size) * np.fft.rfft(_soften(tail, 2500), size), size)[:len(w)]
    return w + wet / (np.abs(wet).max() + 1e-9) * np.abs(w).max() * much


def music(mood, seconds, seed=1):
    bpm, chords, chance, pluck, drum, bright = MOODS[mood]
    rng = np.random.default_rng(seed)
    beat = 60 / bpm
    out = np.zeros(int((seconds + 4) * RATE))

    def add(w, t, v):
        a = int(t * RATE)
        b = min(len(out), a + len(w))
        if a < len(out):
            out[a:b] += w[:b - a] * v
    bar, t, prev = 0, 0.0, 72
    while t < seconds + 1:
        chord = chords[bar % 4]
        span = 4 * beat
        s = span + .9
        shape = np.minimum(1, _t(s) / .7) * np.minimum(1, (s - _t(s)) / .9)
        for n in chord:
            for cents in (-5, 4):
                add(_tone(s, _hz(n) * 2 ** (cents / 1200), None, "soft") * shape, t, .055)
        add(_tone(s, _hz(chord[0] - 12)) * shape, t, .13)
        for i in range(8):
            if pluck and rng.random() < chance:
                n = min((c + 12 * o for c in chord for o in (0, 1)), key=lambda c: abs(c - prev - rng.integers(-5, 6)))
                prev = n
                add(_bell(1.4, [_hz(n + 12)], 6), t + i * beat / 2, .06)
        if drum:
            for b in range(4) if mood in ("happy", "epic") else (0, 2.5):
                add(_tone(.3, 95, 42) * _fade(.3, .003, 5), t + b * beat, .22)
            if mood in ("happy", "epic"):
                for b in range(8):
                    add(_noise(.05, 5000, 14000) * _fade(.05, .001, 6), t + b * beat / 2, .035)
        t += span
        bar += 1
    out = _room(_soften(out, bright))[:int(seconds * RATE)]
    end = min(len(out), int(1.2 * RATE))
    out[-end:] *= np.linspace(1, 0, end)
    return out / (np.abs(out).max() + 1e-9)


# ---- mixing --------------------------------------------------------------------------------------------------------
def mix(story, path, music_level=.16):
    """Voice on top, music that steps aside while somebody speaks, effects on the action."""
    total = int((story.length + .6) * RATE)
    voice, fx = np.zeros(total), np.zeros((total, 2))
    n = 0
    for sc in story.scenes:
        for ln in sc.lines:
            p = home("stories", story.name, "work", "voice", f"{n:03d}.wav")
            if os.path.exists(p):
                w = read_sound(p)
                a = int((sc.start + ln.t0) * RATE)
                b = min(total, a + len(w))
                voice[a:b] += w[:b - a]
            n += 1
        for t, name, loud in sc.sounds + ([(0, "whoosh", .35)] if sc.number else []):
            w = effect(name)
            a = int((sc.start + t) * RATE)
            b = min(total, a + len(w))
            if a < b:
                side = R.uniform(-.25, .25)
                k = loud * R.uniform(.88, 1.08) * .42
                fx[a:b, 0] += w[:b - a] * k * (1 - side)
                fx[a:b, 1] += w[:b - a] * k * (1 + side)
    on = loud_parts(voice)
    level = np.sqrt((voice[np.repeat(on, RATE // 100)[:total].nonzero()[0]] ** 2).mean()) if on.any() else 0
    if level > 0:
        voice *= .16 / level
    own = [p for p in glob.glob(home("stories", story.name, "music.*"))]
    if own:
        m = read_sound(own[0])
        m = np.tile(m, int(np.ceil(total / max(1, len(m)))))[:total]
        m = m / (np.abs(m).max() + 1e-9)
    elif story.raw.get("music", "calm") == "none":
        m = np.zeros(total)
    else:
        mood = story.raw.get("music", "calm")
        if mood not in MOODS:
            from . import Oops
            raise Oops(f'"music" can be: {", ".join(MOODS)}, none, or your own file stories/{story.name}/music.mp3.')
        m = np.resize(music(mood, total / RATE), total)
    duck = np.repeat(np.convolve(on.astype(float), np.ones(25) / 25, "same"), RATE // 100)
    duck = np.pad(duck, (0, max(0, total - len(duck))), "edge")[:total]
    m = m * float(story.raw.get("music_loud", music_level)) * (1 - .5 * duck)
    out = np.stack([voice + m, voice + m], 1) + fx
    top = np.abs(out).max()
    out = np.tanh(out * 1.25) / math.tanh(max(1.0, top * 1.25)) * .93
    write_sound(path, out)
