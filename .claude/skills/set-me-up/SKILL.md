---
name: set-me-up
description: Installs Bacon Town Maker on this computer and makes a short test video. Use for "set me up", "install", "get started", "does it work?", or whenever a command says something is missing.
---

# Set me up

Tell the person in one line what will happen: "I'll install the drawing program and make a 5 second test video. This
downloads about 400 MB and takes a few minutes."

1. Is there a Python? Try `python --version`, then `python3 --version`, then `py --version`. Anything from 3.8 on is
   fine, because setup.py brings its own.
   - Found: run `python setup.py` (with whichever name worked).
   - Not found: install the small free tool uv with its official command, then run setup with it.
     - Windows: `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`, then
       `"$HOME\.local\bin\uv.exe" run --no-project --python 3.13 setup.py`
     - Mac or Linux: `curl -LsSf https://astral.sh/uv/install.sh | sh`, then
       `~/.local/bin/uv run --no-project --python 3.13 setup.py`
   The download can be longer than one command may run, so run setup.py in the background and keep reading its output.
2. It ends with `READY`. Look at a picture yourself first: `characters/people.jpg` must show a blocky boy with the brown "bacon" hair and a denim jacket
   (or a red hoodie, when Roblox could not be reached).
3. Show the person the test video `stories/hello/hello_draft.mp4` (open it for them if you can). Say it is a quick, blurry
   version, and that you can't hear sound, so they should tell you if they hear the voice.
4. Ask what their first video is about, or offer three ideas (skill `write-a-story`).

## When something goes wrong

| it says | do this |
|---|---|
| not enough space | they free 3 GB, or move the folder to another disk |
| can't download | check the internet; school or work networks can block it, then a home network or phone hotspot helps |
| a package can't be installed on a Mac | macOS 13 or newer is needed |
| the free voice service didn't answer | try again in a minute, or `python setup.py --offline-voice`, then `"voice_maker": "offline"` in settings.json |
| drawing stops or the computer freezes | `"workers": 1` in settings.json |
| drawing is very slow | `--quality draft` while trying things out, `good` only for the end. With an NVIDIA or AMD card, try `"engine": "cycles-gpu"` against `eevee` |
| something is odd after moving the folder | delete `.tools` and run setup.py again |

Never turn off the antivirus or run things as administrator for this.
