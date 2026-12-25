# Bacon Town Maker

This folder turns a story into a vertical animated video with blocky characters: voice, captions, music and all. You do the work, the
person tells you what they want. Many of them have never used anything like this, and many are young.

**How to be with them**
- Plain, friendly words and short messages. No code and no file formats unless they ask.
- Run the commands yourself. Only ask them for what you can't do: click, sign in, or put a key in `keys.env`.
- Look at pictures before you say something is good. You can't hear, so ask them to listen.
- If an idea is weak, say so kindly and offer something better before you make it.
- Ask before anything that costs money or credits, and before anything goes online.
- Never ask for a password, a login cookie or a key in the chat.

**What to do when**

| they want | skill |
|---|---|
| to start, to install, or something is broken | `set-me-up` |
| a video | `make-a-video` |
| an idea, a script, a hook, a title | `write-a-story` |
| a place or town, or they have 3D models or Meshy | `build-a-town` |
| a character, clothes, a Roblox item ID | `dress-a-character` |

No `settings.json` here means nothing is installed yet: start with `set-me-up`.

**Commands** (if `python` is not known, use `.tools\Scripts\python.exe` on Windows or `.tools/bin/python` on a Mac)
```
python setup.py                       install or repair everything
python bacon.py new <story>           start a story            python bacon.py voice <story>      the narrator
python bacon.py check <story>         find mistakes            python bacon.py pictures <story>   test pictures
python bacon.py make <story>          the video                python bacon.py cover <story>      the cover picture
python bacon.py translate <story> <language>
python bacon.py people --picture      all characters           python bacon.py person <name> ...  make a character
python bacon.py dress                 fetch the hair and clothes of the built-in characters from Roblox
python bacon.py item <name> <ID>      put on a Roblox item     python bacon.py place <name>       see a place
python bacon.py lists                 every move, mood, item, piece, light, sound and voice
```

**What is where:** `STORY_FILE.md` how a story file works · `stories/` one folder per video · `characters/` · `places/` ·
`my_models/` their 3D models · `my_sounds/` their sounds (same name as a built-in sound replaces it) · `my_faces/` ·
`btm/` the program · `keys.env` private keys, never open it to them or print it · `my_notes.md` what this person likes. Add a line
there when they tell you something that should stay true for the next video.

If you improve the program itself in `btm/`, draw `stories/hello` again afterwards to see that everything still works.
