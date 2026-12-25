"""Gets Bacon Town Maker ready on this computer. Safe to run again whenever something looks broken.

    python setup.py                   install everything, find the best way to draw, make a short test video
    python setup.py --offline-voice   also install a voice that works without internet
    python setup.py --ears            also install exact word timing for your own recordings
    python setup.py --no-test         skip the test video

Nothing is installed outside this folder, except Python itself and a download cache (both kept by the tool "uv").
Any Python from 3.8 on can run this file. No Python at all? See .claude/skills/set-me-up/SKILL.md.
"""
import argparse
import io
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import time
import urllib.request
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.join(HERE, ".tools")
WINDOWS, MAC = os.name == "nt", sys.platform == "darwin"
PYTHON = os.path.join(TOOLS, "Scripts", "python.exe") if WINDOWS else os.path.join(TOOLS, "bin", "python")
SPACE_GB = 3


def say(text):
    print(text, flush=True)


def stop(text):
    say("\nSTOPPED: " + text)
    sys.exit(1)


def chip():
    """The real processor. A Mac with an M chip can pretend to be an Intel one."""
    m = platform.machine().lower()
    if MAC and subprocess.run(["sysctl", "-n", "hw.optional.arm64"], capture_output=True, text=True).stdout.strip() == "1":
        return "arm"
    return "arm" if m in ("arm64", "aarch64") else "intel"


def wanted():
    """(Python version, list of packages). Blender 5 doesn't exist for older Macs, so those get Blender 4.5."""
    old = MAC and chip() == "intel"
    with open(os.path.join(HERE, "requirements.txt"), encoding="utf-8") as f:
        rows = [r.split("#")[0].strip() for r in f]
    rows = [r for r in rows if r]
    return ("3.11" if old else "3.13"), [("bpy==4.5.18" if old else "bpy==5.3.1")] + rows


def get_uv():
    """uv is a small free tool that installs Python and packages."""
    found = shutil.which("uv")
    if found:
        return found
    exe = os.path.join(HERE, ".uv", "uv.exe" if WINDOWS else "uv")
    if os.path.exists(exe):
        return exe
    cpu = "aarch64" if chip() == "arm" else "x86_64"
    if WINDOWS:
        name = f"uv-{cpu}-pc-windows-msvc.zip"
    else:
        name = f"uv-{cpu}-{'apple-darwin' if MAC else 'unknown-linux-gnu'}.tar.gz"
    say("Downloading the installer tool (uv)...")
    try:
        with urllib.request.urlopen("https://github.com/astral-sh/uv/releases/latest/download/" + name, timeout=120) as r:
            data = r.read()
    except OSError as e:
        stop(f"I can't download uv ({e}). Check the internet, or install it from docs.astral.sh/uv and run this again.")
    os.makedirs(os.path.dirname(exe), exist_ok=True)
    if WINDOWS:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            inside = next(n for n in z.namelist() if n.split("/")[-1] == "uv.exe")
            content = z.read(inside)
    else:
        with tarfile.open(fileobj=io.BytesIO(data)) as t:
            inside = next(m for m in t.getmembers() if m.name.split("/")[-1] == "uv")
            content = t.extractfile(inside).read()
    with open(exe, "wb") as f:
        f.write(content)
    os.chmod(exe, 0o755)
    return exe


def run(*command, quiet=False, **kw):
    env = dict(os.environ, PYTHONUTF8="1")
    return subprocess.run(list(command), cwd=HERE, env=env, capture_output=quiet, text=True, encoding="utf-8", errors="replace", **kw)


def install(uv, version, packages):
    now = run(PYTHON, "-c", "import sys; print('%d.%d' % sys.version_info[:2])", quiet=True).stdout.strip() \
        if os.path.exists(PYTHON) else ""
    if now != version:
        say(f"Making a private Python {version} for this folder...")
        if run(uv, "venv", "--clear", "--python", version, TOOLS).returncode:
            stop("Python could not be installed. The lines above say why.")
    say("Installing Blender's drawing engine and a few helpers (about 400 MB the first time)...")
    if run(uv, "pip", "install", "--python", PYTHON, *packages).returncode:
        stop("Something could not be installed. The lines above say why. On a Mac: macOS 13 or newer is needed.")


def works(engine):
    """Draw one small picture and look whether something is really on it. Returns seconds, or None."""
    began = time.time()
    try:
        r = run(PYTHON, "bacon.py", "people", "bacon", "--engine", engine, quiet=True, timeout=400)
    except subprocess.TimeoutExpired:
        return None
    if r.returncode:
        return None
    look = run(PYTHON, "-c", "from PIL import Image, ImageStat; s = ImageStat.Stat(Image.open('characters/people.jpg').convert('L')); "
                             "print(int(s.mean[0] > 40 and s.stddev[0] > 12))", quiet=True)
    return time.time() - began if look.stdout.strip() == "1" else None


def pick_engine():
    order = ["eevee", "cycles"] if WINDOWS or MAC or (shutil.which("nvidia-smi") and os.environ.get("DISPLAY")) else ["cycles"]
    for engine in order:
        say(f"Trying to draw with {engine}...")
        took = works(engine)
        if took:
            say(f"  works ({took:.0f} seconds for the first picture)")
            return engine
        say("  doesn't work on this computer")
    r = run(PYTHON, "bacon.py", "people", "bacon", "--engine", "cycles", quiet=True)
    if "libEGL" in r.stdout or "libX" in r.stdout or "libGL" in r.stdout or "libSM" in r.stdout:
        stop("Linux is missing screen libraries. Run: sudo apt install libxi6 libxxf86vm1 libxfixes3 libxrender1 libgl1 libegl1 "
             "libxkbcommon0 libsm6")
    stop("Drawing doesn't work here yet. Last words:\n" + (r.stdout + r.stderr)[-1500:])


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--offline-voice", action="store_true")
    p.add_argument("--ears", action="store_true")
    p.add_argument("--no-test", action="store_true")
    a = p.parse_args()
    if sys.version_info < (3, 8):
        stop("This Python is too old. See .claude/skills/set-me-up/SKILL.md.")
    free = shutil.disk_usage(HERE).free / 1e9
    if free < SPACE_GB:
        stop(f"There is only {free:.1f} GB free on this disk. About {SPACE_GB} GB is needed.")
    if len(HERE) > 120 and WINDOWS:
        say("NOTE: this folder is very deep. If something fails, move it to the Desktop.")
    version, packages = wanted()
    if a.offline_voice:
        if version == "3.11":
            say("NOTE: the offline voice doesn't exist for Macs with an Intel chip. Everything else works.")
        else:
            packages.append("kokoro-onnx")
    if a.ears:
        packages.append("faster-whisper")
    uv = get_uv()
    install(uv, version, packages)

    for name, example in (("settings.json", "settings.example.json"), ("keys.env", "keys.example.env")):
        if not os.path.exists(os.path.join(HERE, name)):
            shutil.copy(os.path.join(HERE, example), os.path.join(HERE, name))
    say("Fetching Roblox hair and clothes for the characters, from Roblox...")
    run(PYTHON, "bacon.py", "dress")
    engine = pick_engine()
    path = os.path.join(HERE, "settings.json")
    with open(path, encoding="utf-8") as f:
        settings = json.load(f)
    settings["engine"] = engine
    with open(path, "w", encoding="utf-8") as f:
        json.dump(settings, f, indent=1)

    if a.no_test:
        say("\nREADY.")
        return
    say("\nMaking a short test video...")
    if run(PYTHON, "bacon.py", "make", "hello", "--quality", "draft").returncode:
        stop("The test video didn't work. The line above says why.")
    say("\nREADY. Watch the test video: stories/hello/hello_draft.mp4")


if __name__ == "__main__":
    main()
