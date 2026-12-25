"""All commands of `python bacon.py ...`"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time

from . import HOME, Oops, VERSION, home
from .story import GAP, Story, load_json, look_of

FPS = 24


def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)


def rel(path):
    return os.path.relpath(path, HOME)


def engine_for(name):
    if name != "auto":
        return name
    if sys.platform in ("win32", "darwin"):
        return "eevee"
    return "eevee" if shutil.which("nvidia-smi") and os.environ.get("DISPLAY") else "cycles"


def quiet_run(module, job, watch=None):
    """Run a helper in its own process, so a Blender crash never takes everything down."""
    env = dict(os.environ, PYTHONPATH=HOME, PYTHONUNBUFFERED="1")
    p = subprocess.Popen([sys.executable, "-m", module], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", env=env, cwd=HOME)
    p.stdin.write(json.dumps(job))
    p.stdin.close()
    return p


def follow(procs, total=0):
    """Show progress of helpers. Raises when one fails."""
    import threading
    done, tail, began = [0], [], time.time()
    shown = [0.0]
    answers = []

    def read(p):
        for row in p.stdout:
            row = row.rstrip()
            if row.startswith("FRAME"):
                done[0] += 1
                if total and time.time() - shown[0] > 15:
                    shown[0] = time.time()
                    left = (time.time() - began) / done[0] * (total - done[0])
                    print(f"  {done[0]} of {total} pictures, about {max(1, round(left / 60))} min left", flush=True)
            elif row.startswith("ANSWER "):
                answers.append(json.loads(row[7:]))
            elif row.startswith("OOPS "):
                tail.append(row)
            elif row and not re.match(r"^\d\d:\d\d", row):
                tail.append(row)
                del tail[:-25]
    threads = [threading.Thread(target=read, args=(p,)) for p in procs]
    [t.start() for t in threads]
    codes = [p.wait() for p in procs]
    [t.join() for t in threads]
    oops = [r[5:] for r in tail if r.startswith("OOPS ")]
    if oops:
        raise Oops(oops[0])
    if any(codes):
        raise Oops("The drawing program stopped. Last words:\n" + "\n".join(tail[-8:]))
    return answers


# ---- drawing the scenes that changed -------------------------------------------------------------------------------
def _stamp(story, sc, quality, engine):
    """Changes whenever something that is visible in this scene changes."""
    looks = {}
    for p in sc.people.values():
        for _, look in p.outfits:
            looks[look["id"]] = look
    code = "".join(open(home("btm", f), encoding="utf-8").read() for f in
                   ("stage.py", "body.py", "pieces.py", "moves.py", "motion.py", "light.py", "build.py", "story.py", "faces.py", "cloth.py", "roblox.py"))
    files = [(p, os.path.getmtime(os.path.join(HOME, "my_models", p))) for p in sorted(os.listdir(home("my_models")))]
    data = [sc.raw, sc.place, looks, [ln.words for ln in sc.lines], sc.length, sc.number, quality, engine, files]
    return hashlib.sha1((json.dumps(data, sort_keys=True, default=str) + code).encode()).hexdigest()[:12]


def draw_story(story, quality, engine, workers):
    """Draw every frame that is missing. Returns the list of picture files in order."""
    jobs, frames = [], []
    for sc in story.scenes:
        a = round(sc.start * FPS)
        b = round((sc.start + sc.length + GAP) * FPS) if sc is not story.scenes[-1] else round((story.length + .35) * FPS)
        folder = home("stories", story.name, "work", "draw", f"{sc.number + 1:02d}_{quality}_{_stamp(story, sc, quality, engine)}")
        for old in os.listdir(os.path.dirname(folder)) if os.path.isdir(os.path.dirname(folder)) else []:
            if old.startswith(f"{sc.number + 1:02d}_{quality}_") and old != os.path.basename(folder):
                shutil.rmtree(os.path.join(os.path.dirname(folder), old), ignore_errors=True)
        need = []
        for i in range(b - a):
            path = os.path.join(folder, f"{i:05d}.png")
            frames.append(path)
            if not os.path.exists(path):
                need.append(i)
        for k in range(0, len(need), 60):
            jobs.append((sc.number, folder, need[k:k + 60]))
    total = sum(len(j[2]) for j in jobs)
    if total:
        print(f"Drawing {total} pictures ({quality}, {engine})...", flush=True)
        n = min(len(jobs), workers or 2)
        piles = [[] for _ in range(n)]
        for i, j in enumerate(jobs):                            # neighbours stay together: less rebuilding
            piles[i * n // len(jobs)].append(j)
        follow([quiet_run("btm.worker", dict(do="draw", story=story.name, jobs=p, quality=quality, engine=engine, fps=FPS))
                for p in piles], total)
    return frames


def need_voice(story_name):
    raw = load_json(home("stories", story_name, "story.json"), f'the story "{story_name}"')
    texts = [ln.get("say", "") for sc in raw["scenes"] for ln in sc["lines"]]
    path = home("stories", story_name, "work", "timing.json")
    if not os.path.exists(path) or load_json(path, "timing").get("texts") != texts:
        from . import voice
        voice.make(story_name, raw, texts)
    return Story(story_name)


# ---- commands ------------------------------------------------------------------------------------------------------
def c_new(a):
    folder = home("stories", a.story)
    if os.path.exists(os.path.join(folder, "story.json")):
        raise Oops(f'There is already a story called "{a.story}".')
    text = a.text or (open(a.file, encoding="utf-8").read() if a.file else "In this town, nobody looks back.")
    lines = [s.strip() for s in re.split(r"(?<=[.!?…])[\"”]?\s+", text.strip()) if s.strip()]
    save_json(os.path.join(folder, "story.json"), {
        "title": a.story.replace("_", " ").title(), "voice": "guy", "music": "tense",
        "cast": {"Bacon": "bacon", "Remy": "remy"},
        "scenes": [{"place": "lantern_square", "stand": {"Bacon": [0, 0, "camera"], "Remy": [1.6, .4, "Bacon"]}, "people": 4,
                    "lines": [{"say": s, "do": [], "shots": []} for s in lines]}]})
    print(f"Made stories/{a.story}/story.json with {len(lines)} lines. Next: split it into scenes and add do and shots.")


def c_voice(a):
    from . import voice
    path = home("stories", a.story, "work", "timing.json")
    if os.path.exists(path):
        os.remove(path)
    st = need_voice(a.story)
    if a.seconds:                                               # talk faster or slower to reach the length you want
        words = sum(ln.t1 - ln.t0 for sc in st.scenes for ln in sc.lines)
        want = words + a.seconds - st.length
        now = 1 + float(st.raw.get("speed", voice.settings()["speed"])) / 100
        speed = round(max(-25, min(60, (now * words / max(1, want) - 1) * 100)))
        file = home("stories", a.story, "story.json")
        raw = load_json(file, "the story")
        raw["speed"] = speed
        save_json(file, raw)
        os.remove(path)
        st = need_voice(a.story)
        if abs(st.length - a.seconds) > a.seconds * .12:
            print(f"NOTE: {a.seconds:.0f} seconds would sound strange. Make the script {'shorter' if st.length > a.seconds else 'longer'}.")
    from . import sound
    out = home("stories", a.story, "work", "listen.wav")
    sound.mix(st, out)
    print(f"{st.length:.1f} seconds. Listen: {rel(out)}")


def c_check(a):
    from .check import quick, report
    st = need_voice(a.story)
    print(f"{st.length:.1f} seconds, {len(st.scenes)} scenes, {sum(len(s.shots) for s in st.scenes)} shots")
    found = quick(st) + [tuple(x) for x in follow([quiet_run("btm.worker", dict(do="check", story=a.story))])[0]]
    report(found)
    return found


def c_pictures(a):
    """A few pictures of every scene, to look at before the slow part."""
    from PIL import Image
    from .finish import polish, sheet
    st = need_voice(a.story)
    folder = home("stories", a.story, "work", "pictures")
    shutil.rmtree(folder, ignore_errors=True)
    jobs, marks = [], []
    pick = [int(x) for x in a.scenes.split(",")] if a.scenes else None
    for sc in st.scenes:
        if pick and sc.number + 1 not in pick:
            continue
        times = sorted({round(s["t"] + (s["end"] - s["t"]) * k, 3) for s in sc.shots for k in ((.5,) if a.each < 2 else (.25, .8))})
        d = os.path.join(folder, str(sc.number + 1))
        jobs.append((sc.number, d, times))
        marks += [(sc, t, os.path.join(d, f"{i:05d}.png")) for i, t in enumerate(times)]
    print(f"Drawing {len(marks)} test pictures...", flush=True)
    piles = [jobs[i::2] for i in range(2) if jobs[i::2]]
    follow([quiet_run("btm.worker", dict(do="stills", story=a.story, jobs=p, quality="draft", engine=engine_for(a.engine)))
            for p in piles], len(marks))
    caps = st.captions()
    rows = [(polish(Image.open(p).convert("RGB"), st, sc.start + t, (405, 720), caps), f"scene {sc.number + 1}, {sc.start + t:.1f}s")
            for sc, t, p in marks]
    out = home("stories", a.story, "pictures.jpg")
    sheet(rows, out)
    print(f"Look: {rel(out)}")


def c_make(a):
    """The whole video."""
    from . import sound
    from .check import quick
    from .finish import make_video
    st = need_voice(a.story)
    found = quick(st)
    if found:
        print(f"({len(found)} small warnings: python bacon.py check {a.story})")
    began = time.time()
    frames = draw_story(st, a.quality, engine_for(a.engine), a.workers)
    print("Making the sound...", flush=True)
    wav = home("stories", a.story, "work", "sound.wav")
    sound.mix(st, wav)
    print("Adding colours and captions...", flush=True)
    out = home("stories", a.story, f"{a.story}_{a.quality}.mp4" if a.quality == "draft" else f"{a.story}.mp4")
    make_video(st, frames, FPS, wav, out, (540, 960) if a.quality == "draft" else (1080, 1920))
    print(f"DONE in {(time.time() - began) / 60:.1f} min: {rel(out)} ({len(frames) / FPS:.1f} seconds)")


def c_cover(a):
    from PIL import Image
    from .finish import cover
    st = need_voice(a.story)
    c = dict(st.raw.get("cover", {}))
    scene = int(a.scene or c.get("scene", 1)) - 1
    sc = st.scenes[scene]
    t = float(a.at) if a.at else (sc.lines[0].when(c["at"].lstrip("@")) if c.get("at") else sc.shots[0]["t"] + .6)
    folder = home("stories", a.story, "work", "cover")
    shutil.rmtree(folder, ignore_errors=True)
    follow([quiet_run("btm.worker", dict(do="stills", story=a.story, jobs=[(scene, folder, [t])], quality="best",
                                         engine=engine_for(a.engine)))])
    out = home("stories", a.story, "cover.png")
    cover(Image.open(os.path.join(folder, "00000.png")), a.text or c.get("text") or st.raw.get("title", ""), out)
    print(f"Look: {rel(out)}")


def c_place(a):
    """Pictures of a place, or build a new place from the models in a folder."""
    if a.models:
        follow([quiet_run("btm.worker", dict(do="town", name=a.place, models=a.models, houses=a.houses, light=a.light or "purple"))])
        print(f"Made places/{a.place}.json")
    load_json(home("places", a.place + ".json"), f'the place "{a.place}"')
    out = home("places", "pictures", a.place + ".jpg")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    follow([quiet_run("btm.worker", dict(do="place", place=a.place, light=a.light, out=out, engine=engine_for(a.engine)))])
    print(f"Look: {rel(out)}")


def c_people(a):
    out = home("characters", "people.jpg")
    names = a.names or [f[:-5] for f in sorted(os.listdir(home("characters"))) if f.endswith(".json")]
    for n in names:
        print(f"{n:12} {look_of(n).get('about', '')}")
    if a.picture or a.names:
        follow([quiet_run("btm.worker", dict(do="people", names=names, out=out, engine=engine_for(a.engine)))])
        print(f"Look: {rel(out)}")


SKINS = {"light": "#f6d6bd", "fair": "#f2c7a0", "tan": "#cf9468", "brown": "#9a6240", "dark": "#6b4230", "yellow": "#f5cd30",
         "green": "#7fb35a", "blue": "#6fa3d8", "grey": "#a9a9b3"}


def c_person(a):
    path = home("characters", a.name + ".json")
    if os.path.exists(path) and not a.like:
        a.like = a.name
    d = {k: v for k, v in look_of(a.like or "ivo").items() if k != "id"}
    d.pop("crowd", None)
    d["about"] = a.about or d.get("about", "")
    if a.skin:
        d["skin"] = SKINS.get(a.skin, a.skin)
    for part, keys in (("top_from", ["top", "shirt_picture"]), ("bottom_from", ["bottom", "shoes", "pants_picture"]),
                       ("hair_from", ["hair", "extras"])):
        if getattr(a, part):
            other = look_of(getattr(a, part))
            for k in keys:
                d.pop(k, None)
                if k in other:
                    d[k] = other[k]
    if a.hair:
        style, _, color = a.hair.partition(":")
        d["hair"] = {"style": style, "color": color or d.get("hair", {}).get("color", "#4a2f22")}
    if a.top:
        kind, *c = a.top.split(":")
        d["top"] = dict(d.get("top", {}), kind=kind, **dict(zip(("color", "second"), c)))
    if a.bottom:
        kind, *c = a.bottom.split(":")
        d["bottom"] = dict(d.get("bottom", {}), kind=kind, **dict(zip(("color",), c)))
    if a.extras is not None:
        d["extras"] = [e for e in a.extras.split(",") if e]
    if a.height:
        d["height"] = a.height
    for flag, k in (("shirt", "shirt_picture"), ("pants", "pants_picture"), ("logo", "print_picture"), ("face", "face_picture")):
        src = getattr(a, flag)
        if src:
            if not os.path.isfile(src):
                raise Oops(f"I can't find the picture {src}.")
            to = f"assets/mine/{a.name}_{flag}.png"
            os.makedirs(home("assets", "mine"), exist_ok=True)
            from PIL import Image
            Image.open(src).convert("RGBA").save(home(to))
            d[k] = to
    if a.model:
        d = {"about": a.about or "own 3D character", "height": a.height or 1.65, "model": a.model, "model_turn": a.turn or 0,
             "crowd": False}
    save_json(path, d)
    print(f"Saved characters/{a.name}.json")
    c_people(argparse.Namespace(names=[a.name], picture=True, engine=a.engine))


def c_item(a):
    from . import roblox
    path = home("characters", a.name + ".json")
    d = look_of(a.name)
    d.pop("id")
    ids = list(a.ids)
    if a.copy_user:
        found, skin = roblox.worn_by(a.copy_user)
        ids += found
        if skin:
            d["skin"] = skin
        d["extras"], d["hair"] = [], {"style": "bald", "color": "#000000"}
    if not ids:
        raise Oops("Which item? Give its ID, the number in its web address.")
    for i in ids:
        try:
            kind, name, change = roblox.add(i)
        except Oops as e:                                       # one bad item doesn't spoil the rest
            if len(ids) == 1:
                raise
            print(f"Skipped {i}: {e}")
            continue
        if "extra" in change:
            d["extras"] = [e for e in d.get("extras", []) if not (isinstance(e, dict) and e.get("roblox") == change["extra"]["roblox"])]
            if kind == "hair":                                  # one head, one hairdo
                d["extras"] = [e for e in d["extras"] if not (isinstance(e, dict) and e.get("kind") == "hair")]
            d["extras"].append(dict(change["extra"], kind=kind))
            if kind == "hair":
                d["hair"] = {"style": "bald", "color": "#000000"}
        else:
            d.update(change)
        print(f'{a.name} now wears "{name}" ({kind})')
    save_json(path, d)
    c_people(argparse.Namespace(names=[a.name], picture=True, engine=a.engine))


def c_dress(a):
    from .roblox import dress_everybody
    dress_everybody()


def c_translate(a):
    """New language: stories/<name>/lines_<language>.json is a list with one translated line per line."""
    raw = load_json(home("stories", a.story, "story.json"), "the story")
    new = load_json(home("stories", a.story, f"lines_{a.language}.json"), "the translated lines")
    old = Story(a.story)
    rows = [ln for sc in old.scenes for ln in sc.lines]
    if len(new) != len(rows):
        raise Oops(f"The story has {len(rows)} lines but the translation has {len(new)}.")
    n = 0
    for sc in raw["scenes"]:
        for ln in sc["lines"]:
            row = rows[n]

            def swap(m, row=row):
                t = row.when(m.group(1))
                return f"@{100 * (t - row.t0) / max(.1, row.t1 - row.t0):.0f}%"
            for k in ("do", "shots", "sounds"):
                if k in ln:
                    ln[k] = [re.sub(r"@(\S+)", swap, s) for s in ln[k]]
            ln["say"] = new[n]
            n += 1
    raw["voice"] = a.voice or a.language
    name = f"{a.story}_{a.language}"
    save_json(home("stories", name, "story.json"), raw)
    for f in os.listdir(home("stories", a.story)):
        if f.startswith("music."):
            shutil.copy(home("stories", a.story, f), home("stories", name, f))
    print(f"Made stories/{name}. Next: python bacon.py check {name}")


def c_lists(a):
    from .finish import GRADES
    from .light import LIGHTS
    from .moves import POSES, VERBS
    from .pieces import ITEMS, PIECES
    from .faces import MOODS
    from .sound import EFFECTS, MOODS as TUNES
    from .stage import GROUNDS
    from .story import SHOTS
    from .voice import VOICES
    for title, names in (("Moves", VERBS), ("Poses (pose like=...)", POSES), ("Moods", MOODS), ("Shots", SHOTS), ("Hand items", ITEMS),
                         ("Scenery", PIECES), ("Grounds", GROUNDS), ("Light", LIGHTS), ("Colours", GRADES), ("Music", TUNES),
                         ("Sounds", EFFECTS), ("Voices", VOICES),
                         ("Places", [f[:-5] for f in sorted(os.listdir(home("places"))) if f.endswith(".json")]),
                         ("Characters", [f[:-5] for f in sorted(os.listdir(home("characters"))) if f.endswith(".json")])):
        print(f"\n{title}: {', '.join(names)}")


def main():
    from .voice import settings
    s = settings()
    p = argparse.ArgumentParser(prog="bacon.py", description=f"Bacon Town Maker {VERSION}")
    sub = p.add_subparsers(dest="cmd", required=True)

    def cmd(name, fn, text, *args):
        q = sub.add_parser(name, help=text)
        q.set_defaults(fn=fn)
        q.add_argument("--engine", default=s["engine"], choices=["auto", "eevee", "cycles", "cycles-gpu"])
        for flags, kw in args:
            q.add_argument(*flags, **kw)
        return q
    story = (("story",), {})
    cmd("new", c_new, "start a story from a script", story, (("--text",), {}), (("--file",), {}))
    cmd("voice", c_voice, "make the narrator's voice", story, (("--seconds",), dict(type=float)))
    cmd("check", c_check, "look for mistakes", story)
    cmd("pictures", c_pictures, "test pictures of every shot", story, (("--scenes",), {}), (("--each",), dict(type=int, default=1)))
    cmd("make", c_make, "make the video", story, (("--quality",), dict(default=s["quality"], choices=["draft", "good", "best"])),
        (("--workers",), dict(type=int, default=s["workers"])))
    cmd("cover", c_cover, "the picture people see before they click", story, (("--text",), {}), (("--scene",), {}), (("--at",), {}))
    cmd("place", c_place, "see a place, or build one from your models", (("place",), {}), (("--models",), {}),
        (("--houses",), dict(type=int, default=6)), (("--light",), {}))
    cmd("people", c_people, "see the characters", (("names",), dict(nargs="*")), (("--picture",), dict(action="store_true")))
    cmd("person", c_person, "make or change a character", (("name",), {}), *[((f"--{x}",), {}) for x in
        ("like", "about", "skin", "hair", "top", "bottom", "extras", "top-from", "bottom-from", "hair-from", "shirt", "pants",
         "logo", "face", "model")], (("--turn",), dict(type=float)), (("--height",), dict(type=float)))
    cmd("item", c_item, "put Roblox items on a character by ID", (("name",), {}), (("ids",), dict(nargs="*")),
        (("--copy-user",), {}))
    cmd("dress", c_dress, "fetch the Roblox hair and clothes of the built-in characters")
    cmd("translate", c_translate, "the same video in another language", story, (("language",), {}), (("--voice",), {}))
    cmd("lists", c_lists, "every move, mood, item, place...")
    sub.add_parser("moves").set_defaults(fn=c_lists)
    a = p.parse_args()
    try:
        a.fn(a)
    except Oops as e:
        print(f"\nOops: {e}")
        sys.exit(1)
