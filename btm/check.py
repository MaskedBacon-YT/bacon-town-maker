"""Looks for problems before the slow drawing starts."""
import re

from .pieces import ITEMS, PIECES
from .story import plain, split_action

FIX = {"OVERLAP": "move them further apart, or turn them", "INSIDE": 'change their numbers in "stand" or to=',
       "BLOCKED": "move the camera (from=60) or the thing", "BACK": "turn them, or add from= to the shot",
       "LONG": "add another shot in that line", "HOOK": "let the rule happen in the first second: run, fall, vanish...",
       "SAID": "show it: hold it, add it to things, or change the words", "ALONE": "bring in a second person or people",
       "SLOW": "cut words"}
SAME = {"cake": ["cake", "cake_out"], "candle": ["candle", "cake", "cake_out"], "chair": ["chair", "sofa"], "door": ["house", "door"], "bed": ["bed", "hospital_bed"], "light": [], "table": ["table", "round_table"], "window": ["window", "house"],
        "tree": ["tree", "pine", "dead_tree"], "school": ["school", "lockers", "board", "desk"], "map": ["map"], "path": ["path", "road"],
        "lantern": ["lantern", "lantern_post", "wall_lantern", "dead_lantern"], "picture": ["picture"], "book": ["book", "shelf"],
        "shop": ["shop", "stall"], "road": ["road"], "house": ["house"], "phone": ["phone"], "lamp": ["lamp", "lamp_post"]}


def words_shown(story):
    """Things the narrator names that nobody can see."""
    out = []
    for sc in story.scenes:
        there = {split_action(t)[0][0] for t in sc.place.get("things", []) + sc.place.get("scatter", []) + sc.raw.get("things", []) +
                 sc.raw.get("passing", [])}
        for name in list(there):                                # own models: my_town/old_house_a.glb is a house
            if name.lower().endswith((".glb", ".gltf", ".fbx", ".obj")):
                there |= set(re.split(r"[\W_\d]+", name.lower().rsplit("/", 1)[-1]))
        for p in sc.people.values():
            there |= {i for _, _, i, _ in p.items}
        there |= {i for _, i, *_ in sc.tosses}
        for ln in sc.lines:
            ok = [plain(w) for w in ln.raw.get("not_shown", [])]
            for w, _, _ in ln.words:
                w = plain(w)
                one = w[:-1] if w.endswith("s") else w
                known = SAME.get(one) or ([one] if one in ITEMS or one in PIECES else None)
                if known and w not in ok and one not in ok and not there & set(known) and sc.place_name != one:
                    out.append(("SAID", sc.number, f'"{ln.text[:46]}" names "{w}", but there is no {one} in the picture'))
    return out


def quick(story):
    """Checks that need no Blender."""
    out = words_shown(story)
    first = story.scenes[0]
    early = [w for p in first.people.values() if not p.extra for a, _, w in p.busy if a + .3 < 1.0 and w not in
             ("look", "face", "hold", "turn", "nod")]
    crash = any(s.get("move") == "crash" and s["t"] < .3 for s in first.shots)
    if not early and not crash:
        out.append(("HOOK", 0, "nothing big happens in the first second"))
    lines = [(sc, ln) for sc in story.scenes for ln in sc.lines]
    alone = sum(len([p for p in sc.people.values()]) < 2 for sc, _ in lines)
    if alone > len(lines) * .5:
        out.append(("ALONE", 0, f"{alone} of {len(lines)} lines show only one person"))
    for sc, ln in lines:
        if len(ln.words) > 26:
            out.append(("SLOW", sc.number, f'"{ln.text[:46]}..." is very long for one line'))
    return out


def report(found, say=print):
    if not found:
        say("Everything looks right.")
        return
    for tag, where, text in found:
        say(f"[{tag}] {text}\n        fix: {FIX.get(tag, '')}")
    say(f"{len(found)} thing(s) to look at.")
