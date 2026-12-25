---
name: make-a-video
description: Turns an idea or a finished script into a video with Bacon Town Maker, from story file to finished mp4. Use when somebody wants a video, pastes a script, or wants a video changed.
---

# Make a video

No `settings.json` in the main folder? Do the skill `set-me-up` first. Read `STORY_FILE.md` once before you write your first
story file: it has every key, move and shot.

1. **The words.** A script they pasted is used word for word. For an idea, write the script with `write-a-story`, show it, and
   wait for their yes.
2. **Start:** `python bacon.py new <name> --text "..."` makes `stories/<name>/story.json` with one line per sentence.
3. **Direct it.** Split the lines into scenes (new place = new scene) and fill in `cast`, `stand`, `do` and `shots`.
   - The rule happens in the first second. Start in the middle of the action, with `move=crash` or a run, fall or vanish.
   - Show what is said, on the word it is said: `"Mum vanish @gone"`.
   - Two or more people in most scenes, and one of them wants something the other doesn't.
   - A new picture every 1 to 3 seconds: close for feelings, wide for places, low for power, high for loneliness.
   - Need a place that isn't there? Copy the nearest file in `places/` and change it, or use `build-a-town`.
4. **Voice:** `python bacon.py voice <name>`. Add `--seconds 60` to reach a length. Their own voice: they save the recording as
   `stories/<name>/voice.mp3` and it is used by itself (`python setup.py --ears` makes the timing exact).
5. **Check:** `python bacon.py check <name>` until it says everything looks right.
6. **Pictures first.** `python bacon.py pictures <name>` draws one picture of every shot. Look at `stories/<name>/pictures.jpg`
   yourself. Is every face in the picture? Is what the caption says visible? Is anything in the way? Fix it, then draw only the
   changed scenes again with `--scenes 2,3`. Then show the person, and wait for their yes. If they asked for a number of pictures of
   each shot, use `--each 2`.
7. **Make:** `python bacon.py make <name>`. Run it in the background, it takes a while and tells how long. If it is stopped,
   the same command goes on where it was. After small changes only the changed scenes are drawn again. Changes to sound, music or
   captions need no new drawing at all.
8. **Cover:** `python bacon.py cover <name>`.
9. **Done:** give them the full path of `stories/<name>/<name>.mp4`. Say what you looked at, and that you can't hear it, so they
   should listen once before posting.

**Another language:** write `stories/<name>/lines_<language>.json`, a list with one translated line per line, then
`python bacon.py translate <name> <language>` and `make` the new story. Voices: `python bacon.py lists`.

**Music:** the built-in music and effects are made by this program, so nobody can claim them. Their own music goes in
`stories/<name>/music.mp3`. Tell them to use only music they may use.
