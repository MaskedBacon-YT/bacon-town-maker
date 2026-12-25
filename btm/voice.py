"""The narrator. Free Microsoft voices need no account. Also: an offline voice, ElevenLabs, Fish Audio, or your own
recording saved as stories/<name>/voice.mp3 (it always wins)."""
import asyncio
import base64
import glob
import json
import os
import re
import ssl
import subprocess
import urllib.request

import numpy as np

from . import Oops, home
from .story import GAP, guess_timing, plain, words_of

RATE = 48000
VOICES = {
    "guy": "en-US-GuyNeural", "story": "en-US-ChristopherNeural", "deep": "en-US-EricNeural", "calm": "en-US-BrianNeural",
    "kid": "en-US-AnaNeural", "girl": "en-US-AriaNeural", "woman": "en-US-JennyNeural", "british": "en-GB-RyanNeural",
    "korean": "ko-KR-InJoonNeural", "korean_girl": "ko-KR-SunHiNeural", "spanish": "es-MX-JorgeNeural",
    "japanese": "ja-JP-KeitaNeural", "german": "de-DE-ConradNeural", "french": "fr-FR-HenriNeural",
    "portuguese": "pt-BR-AntonioNeural", "hindi": "hi-IN-MadhurNeural",
}


def ffmpeg():
    import shutil
    own = shutil.which("ffmpeg")
    if own:
        return own
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def settings():
    path = home("settings.json")
    base = {"voice_maker": "free", "voice": "guy", "speed": 12, "quality": "good", "engine": "auto", "workers": 0}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            base.update(json.load(f))
    return base


def key(name):
    """Private keys live in keys.env on this computer only."""
    if os.environ.get(name):
        return os.environ[name]
    path = home("keys.env")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for row in f:
                k, _, v = row.strip().partition("=")
                if k.strip() == name and v.strip():
                    return v.strip().strip('"')
    raise Oops(f"This needs a key. Open the file keys.env, put it after {name}= and save. Never paste keys into a chat.")


def read_sound(path):
    run = subprocess.run([ffmpeg(), "-v", "error", "-i", path, "-ac", "1", "-ar", str(RATE), "-f", "f32le", "-"],
                         capture_output=True)
    if run.returncode or not run.stdout:
        raise Oops(f"I can't read the sound file {os.path.basename(path)}.")
    return np.frombuffer(run.stdout, np.float32).copy()


def write_sound(path, wave):
    """Save as 16-bit wav. One or two channels."""
    wave = np.asarray(wave, np.float32)
    channels = 1 if wave.ndim == 1 else wave.shape[1]
    subprocess.run([ffmpeg(), "-v", "error", "-y", "-f", "f32le", "-ac", str(channels), "-ar", str(RATE), "-i", "-", path],
                   input=np.clip(wave, -1, 1).tobytes(), check=True)


def loud_parts(wave, quiet=0.02):
    """True for every 10 ms that has a voice in it."""
    n = RATE // 100
    m = len(wave) // n
    level = np.sqrt((wave[:m * n].reshape(m, n) ** 2).mean(1)) if m else np.zeros(1)
    return level > max(1e-4, quiet * (np.percentile(level, 95) + 1e-9) * 2.5)


def trim(wave):
    on = np.flatnonzero(loud_parts(wave))
    if not len(on):
        return wave, 0.0
    a, b = max(0, on[0] - 2) * RATE // 100, min(len(wave), (on[-1] + 6) * RATE // 100)
    return wave[a:b], a / RATE


def spread(text, seconds):
    """Word times when the voice maker doesn't tell us: share the time out by word length."""
    g = guess_timing(text)
    last = g["words"][-1][2] if g["words"] else 1
    k = max(.1, seconds - .05) / max(.1, last)
    return [[w, round(a * k, 3), round(b * k, 3)] for w, a, b in g["words"]]


def fit(text, heard):
    """Match what the voice maker reports with the words of the script. heard = [(text, start, end)]."""
    out, i = [], 0
    for w in words_of(text):
        want, got, a, b = plain(w), "", None, None
        while i < len(heard) and len(got) < len(want):
            piece = plain(heard[i][0])
            got += piece
            a = heard[i][1] if a is None else a
            b = heard[i][2]
            i += 1
        if a is None or (got and got[:3] != want[:3]):
            return None
        out.append([w, round(a, 3), round(b, 3)])
    return out


# ---- voice makers: text -> (sound file bytes, [(word, start, end)] or None) -----------------------------------------
def free(text, voice, speed):
    try:
        import edge_tts
        import edge_tts.communicate as inner
    except ImportError:
        raise Oops("The free voice is not installed. Run: python setup.py")
    if os.environ.get("SSL_CERT_FILE"):                         # school and office networks with their own certificate
        inner.SSL_CTX = ssl.create_default_context(cafile=os.environ["SSL_CERT_FILE"])

    async def talk():
        sound, words = b"", []
        c = edge_tts.Communicate(text, VOICES.get(voice, voice), rate=f"{int(speed):+d}%", boundary="WordBoundary",
                                 proxy=os.environ.get("HTTPS_PROXY"))
        async for part in c.stream():
            if part["type"] == "audio":
                sound += part["data"]
            elif part["type"] == "WordBoundary":
                a = part["offset"] / 1e7
                words.append((part["text"], a, a + part["duration"] / 1e7))
        return sound, words
    for turn in range(3):
        try:
            return asyncio.run(talk())
        except Exception as e:                                  # noqa: BLE001  the service sometimes hiccups
            problem = e
    raise Oops(f"The free voice service didn't answer ({type(problem).__name__}). Check the internet, or use the offline voice.")


def _offline_model():
    base = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
    folder = home("assets", "made", "offline_voice")
    os.makedirs(folder, exist_ok=True)
    out = []
    for name in ("kokoro-v1.0.int8.onnx", "voices-v1.0.bin"):
        path = os.path.join(folder, name)
        if not os.path.exists(path):
            print(f"Downloading the offline voice once ({name})...", flush=True)
            urllib.request.urlretrieve(base + name, path + ".part")
            os.replace(path + ".part", path)
        out.append(path)
    return out


_offline = None


def offline(text, voice, speed):
    global _offline
    try:
        from kokoro_onnx import Kokoro
    except ImportError:
        raise Oops("The offline voice is not installed yet. Run: python setup.py --offline-voice")
    _offline = _offline or Kokoro(*_offline_model())
    name = {"guy": "am_michael", "story": "am_adam", "deep": "am_onyx", "calm": "am_eric", "kid": "af_sky", "girl": "af_bella",
            "woman": "af_heart", "british": "bm_george"}.get(voice, voice)
    if name not in _offline.get_voices():
        name = "am_michael"
    wave, rate = _offline.create(text, voice=name, speed=1 + speed / 100, lang="en-us")
    import io
    import wave as w
    f = io.BytesIO()
    with w.open(f, "wb") as o:
        o.setnchannels(1), o.setsampwidth(2), o.setframerate(rate)
        o.writeframes((np.clip(wave, -1, 1) * 32767).astype("<i2").tobytes())
    return f.getvalue(), None


def _ask(url, body, headers):
    req = urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json", **headers})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        raise Oops(f"The voice service said no (error {e.code}). Check the key, the voice id and your remaining credits.")
    except urllib.error.URLError:
        raise Oops("I can't reach the voice service. Check the internet.")


def elevenlabs(text, voice, speed):
    raw = json.loads(_ask(f"https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps",
                          {"text": text, "model_id": "eleven_multilingual_v2",
                           "voice_settings": {"speed": max(.7, min(1.2, 1 + speed / 100))}},
                          {"xi-api-key": key("ELEVENLABS_API_KEY")}))
    al, words, now = raw["alignment"], [], None
    for c, a, b in zip(al["characters"], al["character_start_times_seconds"], al["character_end_times_seconds"]):
        if c.isspace():
            now = None
        elif now is None:
            now = [c, a, b]
            words.append(now)
        else:
            now[0] += c
            now[2] = b
    return base64.b64decode(raw["audio_base64"]), [tuple(w) for w in words]


def fish(text, voice, speed):
    return _ask("https://api.fish.audio/v1/tts", {"text": text, "reference_id": voice, "format": "mp3",
                                                  "prosody": {"speed": 1 + speed / 100}},
                {"Authorization": "Bearer " + key("FISH_API_KEY")}), None


MAKERS = {"free": free, "offline": offline, "elevenlabs": elevenlabs, "fish": fish}


# ---- your own recording --------------------------------------------------------------------------------------------
def listen(path, texts):
    """Find every script word in a recording. Needs the "ears" add-on for exact times, otherwise it makes a fair guess."""
    wave = read_sound(path)
    script = [w for t in texts for w in words_of(t)]
    times = None
    try:
        from faster_whisper import WhisperModel
        heard = []
        parts, _ = WhisperModel("base", device="cpu", compute_type="int8").transcribe(path, word_timestamps=True)
        for p in parts:
            heard += [(plain(w.word), w.start, w.end) for w in p.words if plain(w.word)]
        import difflib
        want = [plain(w) for w in script]
        times = [None] * len(want)
        for a, b, n in difflib.SequenceMatcher(None, want, [h[0] for h in heard], False).get_matching_blocks():
            for k in range(n):
                times[a + k] = heard[b + k][1:]
        if sum(t is not None for t in times) < .6 * len(times):
            raise Oops("The recording says something different from the script. Check that they match.")
        known = [(i, t) for i, t in enumerate(times) if t]
        for i, t in enumerate(times):                           # fill the holes between words we did find
            if t is None:
                a = next(((j, k[1]) for j, k in reversed(known) if j < i), (-1, 0.0))
                b = next(((j, k[0]) for j, k in known if j > i), (len(times), len(wave) / RATE))
                s = a[1] + (b[1] - a[1]) * (i - a[0] - .8) / max(1, b[0] - a[0])
                times[i] = (max(0, s), max(0, s) + .2)
    except Oops:
        raise
    except Exception:                                           # not installed, or its model can't be downloaded
        times = None
        print("NOTE: exact word times need the listening add-on (python setup.py --ears). Using a rough guess.")
    if times is None:
        on = np.flatnonzero(loud_parts(wave)) / 100
        size = np.array([len(plain(w)) + 2.0 for w in script])
        ends = np.cumsum(size) / size.sum() * (len(on) - 1)
        starts = np.concatenate([[0], ends[:-1]])
        times = [(on[int(a)], on[int(b)]) for a, b in zip(starts, ends)]
    lines, n = [], 0
    for t in texts:
        k = len(words_of(t))
        lines.append(times[n:n + k])
        n += k
    out = []
    for i, (t, row) in enumerate(zip(texts, lines)):
        a = max(0.0, row[0][0] - .04)
        b = max(row[-1][1] + .05, lines[i + 1][0][0] - .04 - GAP) if i + 1 < len(lines) else min(len(wave) / RATE, row[-1][1] + .35)
        clip = wave[int(a * RATE):int(b * RATE)]
        out.append((clip, [[w, round(s - a, 3), round(e - a, 3)] for w, (s, e) in zip(words_of(t), row)]))
    return out


def make(name, raw, texts):
    """Make (or reuse) the voice for every line, and write work/timing.json."""
    folder = home("stories", name)
    work = os.path.join(folder, "work")
    os.makedirs(os.path.join(work, "voice"), exist_ok=True)
    s = settings()
    own = [p for e in ("mp3", "wav", "m4a", "ogg", "flac") for p in glob.glob(os.path.join(folder, "voice." + e))]
    out = []
    if own:
        print(f"Using your own recording: {os.path.basename(own[0])}")
        for i, (clip, words) in enumerate(listen(own[0], texts)):
            write_sound(os.path.join(work, "voice", f"{i:03d}.wav"), clip)
            out.append({"words": words, "length": round(len(clip) / RATE, 3)})
    else:
        import hashlib
        maker = raw.get("voice_maker", s["voice_maker"])
        if maker not in MAKERS:
            raise Oops(f'"voice_maker" can be: {", ".join(MAKERS)}.')
        extra = [ln for sc in raw["scenes"] for ln in sc["lines"]]
        for i, text in enumerate(texts):
            wav = os.path.join(work, "voice", f"{i:03d}.wav")
            if not re.search(r"\w", text):                      # a line without words is a silent moment
                length = float(extra[i].get("seconds", 1.0))
                write_sound(wav, np.zeros(int(length * RATE)))
                out.append({"words": [], "length": length})
                continue
            voice = extra[i].get("voice", raw.get("voice", s["voice"]))
            speed = float(extra[i].get("speed", raw.get("speed", s["speed"])))
            mark = hashlib.sha1(f"{maker}|{voice}|{speed}|{text}".encode()).hexdigest()[:16]
            keep = os.path.join(work, "voice", mark + ".json")
            if os.path.exists(keep) and os.path.exists(keep[:-5] + ".wav"):
                with open(keep, encoding="utf-8") as f:
                    info = json.load(f)
                wave = read_sound(keep[:-5] + ".wav")
            else:
                sound, heard = MAKERS[maker](text, voice, speed)
                tmp = keep[:-5] + ".tmp"
                with open(tmp, "wb") as f:
                    f.write(sound)
                wave, cut = trim(read_sound(tmp))
                os.remove(tmp)
                words = fit(text, [(w, max(0, a - cut), max(0, b - cut)) for w, a, b in heard]) if heard else None
                info = {"words": words or spread(text, len(wave) / RATE), "length": round(len(wave) / RATE, 3)}
                write_sound(keep[:-5] + ".wav", wave)
                with open(keep, "w", encoding="utf-8") as f:
                    json.dump(info, f)
            write_sound(wav, wave)
            out.append(info)
            print(f"voice {i + 1}/{len(texts)}: {info['length']:.1f}s  {text[:60]}", flush=True)
    with open(os.path.join(work, "timing.json"), "w", encoding="utf-8") as f:
        json.dump({"texts": texts, "lines": out}, f, indent=1, ensure_ascii=False)
    return out
