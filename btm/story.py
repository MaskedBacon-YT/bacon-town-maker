"""Reading a story file and putting it on the clock.

A story is stories/<name>/story.json. Actions and shots are short text lines, so they are easy to read and change:

    {"title": "Never Look Back", "voice": "guy",
     "cast": {"Bacon": "bacon", "Remy": "remy"},
     "scenes": [{
        "place": "lantern_square", "light": "dusk",
        "stand": {"Bacon": [0, 0, "camera"], "Remy": [1.6, 0.4, "Bacon"]},
        "people": 4,
        "lines": [{
            "say": "In this town, every door has a lantern.",
            "do":    ["Bacon look side=left @door", "Remy shock @lantern"],
            "shots": ["wide", "close Bacon @door"]}]}]}

When does it happen?  "@door" = when the narrator says "door". "@door+0.3" a bit later. "@door#2" the second "door".
"@0.5" = half a second into the line. "@end" = end of the line. Nothing = the start of the line.
"""
import json
import math
import os
import random
import re
import shlex

from . import Oops, home
from .motion import GAITS, Puppet, heading
from .moves import VERBS

GAP = 0.10           # silence between two lines
SHOTS = ("wide", "full", "medium", "close", "face", "low", "high", "over", "two", "group", "follow", "behind", "item",
         "place", "top", "side")

ALREADY = ("sit", "lie", "sleep", "kneel", "hold", "hide_item", "pose")
GET_UP = {*GAITS, "dash", "jump", "hop", "fall", "faint", "trip", "thrown", "knockback", "kick", "stand", "getup", "get_up",
          "dance", "fly", "float", "sink", "follow", "sit", "lie", "sleep", "kneel", "hug"}
# where people sit on each piece of furniture: sideways, back, height
SEATS = {"chair": [(0, -.02, .46)], "bench": [(-.45, -.03, .47), (.45, -.03, .47)],
         "sofa": [(-.55, -.1, .45), (.55, -.1, .45), (0, -.1, .45)], "swings": [(-.85, 0, .55), (.85, 0, .55)],
         "bed": [(0, 0, .58)], "hospital_bed": [(0, 0, .8)]}


def load_json(path, what):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        raise Oops(f"I can't find {what}: {os.path.relpath(path, home())}")
    except json.JSONDecodeError as e:
        raise Oops(f"{what} has a typing mistake on line {e.lineno}: {e.msg}. ({os.path.relpath(path, home())})")


def plain(word):
    return re.sub(r"[^\w]", "", word.lower().replace("'s", "").replace("’s", ""))


def words_of(text):
    return [w for w in re.split(r"\s+|(?<=\w)[—–-]{1,2}(?=\w)", text.strip()) if w and re.search(r"\w", w)]


def look_of(name):
    path = home("characters", name + ".json")
    if not os.path.exists(path):
        near = ", ".join(sorted(f[:-5] for f in os.listdir(home("characters")) if f.endswith(".json"))[:40])
        raise Oops(f'There is no character called "{name}". You have: {near}.')
    look = load_json(path, f'the character "{name}"')
    look["id"] = name
    real = look.pop("roblox", None)                             # what to wear when the Roblox items are on this computer
    if real:
        have = lambda i, f="picture.png": os.path.exists(home("assets", "roblox", str(i), f))
        for part, key in (("shirt", "shirt_picture"), ("pants", "pants_picture"), ("face", "face_picture"), ("logo", "print_picture")):
            if part in real and key not in look and have(real[part]):
                look[key] = f"assets/roblox/{real[part]}/picture.png"
        if "hair" in real and have(real["hair"], "shape.json"):
            look["hair"] = {"style": "bald"}
            look["extras"] = [*look.get("extras", []), {"roblox": real["hair"], "kind": "hair", "color": real.get("hair_color")}]
            look["extras"] = [e for e in look["extras"] if not (isinstance(e, str) and e.split(":")[0] in real.get("without", []))]
        for new, old in real.get("wear", {}).items():           # {"607702162": "cap"}: this item instead of our own cap
            if have(new, "shape.json"):
                look["extras"] = [e for e in look.get("extras", []) if not (isinstance(e, str) and e.split(":")[0] == old)] + \
                    [{"roblox": int(new), "kind": "item"}]
    return look


def split_action(text):
    """'Bacon run to=2,0 @door' -> ('Bacon', 'run', {'to': '2,0'}, 'door')"""
    when, words, options = None, [], {}
    for part in shlex.split(text):
        if part.startswith("@"):
            when = part[1:]
        elif "=" in part:
            k, v = part.split("=", 1)
            options[k] = {"yes": True, "no": False, "true": True, "false": False}.get(v.lower(), v)
        else:
            words.append(part)
    return words, options, when


class Line:
    def __init__(self, raw, t0, spoken, length):
        self.raw, self.t0, self.t1 = raw, t0, t0 + length
        self.text = raw.get("say", "")
        self.words = [(w, t0 + a, t0 + b) for w, a, b in spoken]

    def when(self, mark):
        """Turn "@door+0.3" into seconds from the start of the scene."""
        if mark in (None, "", "start"):
            return self.t0
        m = re.match(r"^(.*?)([+-]\d*\.?\d+)?$", mark)
        base, shift = m.group(1), float(m.group(2) or 0)
        if base in ("", "start"):
            return self.t0 + shift
        if base == "end":
            return self.t1 + shift
        if base.endswith("%"):                                  # part of the line, used by translations
            return self.t0 + (self.t1 - self.t0) * float(base[:-1]) / 100 + shift
        if re.fullmatch(r"\d*\.?\d+", base):
            return self.t0 + float(base) + shift
        base, _, nth = base.partition("#")
        hits = [a for w, a, b in self.words if plain(w) == plain(base)]
        if not hits:
            hits = [a for w, a, b in self.words if plain(w).startswith(plain(base))]
        if not hits:
            raise Oops(f'"@{mark}": the narrator never says "{base}" in this line: "{self.text}"')
        return hits[min(len(hits), int(nth or 1)) - 1] + shift


class Scene:
    """One place, some people, and everything they do there."""

    def __init__(self, story, number, raw, lines, start):
        self.story, self.number, self.raw, self.lines, self.start = story, number, raw, lines, start
        self.length = lines[-1].t1
        self._sitting = {}
        self.place_name = raw["place"]
        self.place = load_json(home("places", self.place_name + ".json"), f'the place "{self.place_name}"')
        self.light = raw.get("light") or self.place.get("light", "day")
        self.people, self.sounds, self.puffs, self.jolts = {}, [], [], []
        self.flashes, self.tosses, self.holes, self.contacts, self.shots, self.notes = [], [], [], [], [], []
        self._line = lines[0]
        self._cast()
        self._extras()
        for line in lines:
            self._line = line
            for text in line.raw.get("do", []):
                self._act(text, line)
            for text in line.raw.get("sounds", []):
                words, options, when = split_action(text)
                self.sound(line.when(when), words[0], float(options.get("loud", 0.7)))
        self._follow_talkers()
        self._plan_shots()
        for p in self.people.values():
            p.bake(self.length)

    # ---- what verbs may ask for ----------------------------------------------------------------------------------
    def has(self, name):
        return isinstance(name, str) and any(k.lower() == name.lower() for k in self.people)

    def who(self, name):
        for k, p in self.people.items():
            if name and k.lower() == str(name).lower():
                return p
        raise Oops(f'"{name}" is not in scene {self.number + 1}. Add them to "stand" first. '
                   f'There: {", ".join(k for k, p in self.people.items() if not p.extra)}.')

    def when(self, mark):
        return self._line.when(mark.lstrip("@"))

    def cast_look(self, name):
        return look_of(name)

    def sound(self, t, name, loud=0.7, who=None):
        if who is not None and who.extra:
            loud *= 0.25
        self.sounds.append((max(0.0, t), name, loud))

    def puff(self, t, kind, x, y, z=0.0):
        self.puffs.append((t, kind, x, y, z))

    def jolt(self, t, strength):
        self.jolts.append((t, strength))

    def flash(self, t):
        self.flashes.append(t)

    def toss(self, t, item, a, b, seconds, arc):
        self.tosses.append((t, item, a, b, seconds, arc))

    def hole(self, t, p):
        self.holes.append((t, p.name))

    def touching(self, a, b, t0, t1):
        self.contacts.append((a, b, t0, t1))

    def turn(self, p, t, to):
        fixed = {"camera": 0.0, "right": 90.0, "left": -90.0, "away": 180.0}
        if to in fixed:
            p.turn_to(t, fixed[to])
        elif self.has(to):
            ox, oy = self.who(to).where(t)
            x, y = p.where(t)
            p.turn_to(t, heading(ox - x, oy - y))
        else:
            try:
                p.turn_to(t, float(to))
            except ValueError:
                raise Oops(f'I can\'t turn toward "{to}". Use a name, camera, left, right, away or a number.')

    def seat(self, name, p, t):
        """The nearest seat in this place: [name, x, y, height, facing]."""
        x, y = p.where(t)
        everything = self.seats()
        seats = [s for s in everything if s[0].startswith(str(name))]
        if not seats:
            have = sorted({s[0] for s in everything}) or ["none, only the floor"]
            raise Oops(f'"{self.place_name}" has no seat called "{name}". It has: {", ".join(have)}.')
        taken = [spot for who, spot in self._sitting.items() if who != p.name]
        free = [s for s in seats if s[1:3] not in taken] or seats
        s = min(free, key=lambda s: (s[1] - x) ** 2 + (s[2] - y) ** 2)
        self._sitting[p.name] = s[1:3]
        return s[1:]

    def seats(self):
        """Every spot you can sit or lie on, worked out from the furniture: (name, x, y, height, facing)."""
        out = []
        for text in [*self.place.get("things", []), *self.raw.get("things", [])]:
            words, options, _ = split_action(text)
            for sx, sy, high in SEATS.get(words[0], ()):
                at = [float(v) for v in str(options.get("at", "0,0")).split(",")]
                turn, size = float(options.get("turn", 0)), float(options.get("size", 1))
                a = math.radians(turn)
                out.append((words[0], round(at[0] + (sx * math.cos(a) - sy * math.sin(a)) * size, 3),
                            round(at[1] + (sx * math.sin(a) + sy * math.cos(a)) * size, 3), high * size, turn))
        return out

    # ---- building ------------------------------------------------------------------------------------------------
    def _cast(self):
        cast = self.story.raw.get("cast", {})
        later = []
        for name, spot in self.raw.get("stand", {}).items():
            if name not in cast:
                raise Oops(f'"{name}" stands in scene {self.number + 1} but is not in the "cast" list at the top.')
            x, y = float(spot[0]), float(spot[1])
            to = spot[2] if len(spot) > 2 else "camera"
            self.people[name] = Puppet(name, look_of(cast[name]), x, y, 0.0)
            later.append((name, to))
        for name, to in later:
            p = self.people[name]
            self.turn(p, -9.0, to)
            p.targets["facing"] = [(-9.0, p.targets["facing"][-1][1], 0.0)]
        for name, mood in self.raw.get("faces", {}).items():
            self.who(name).face(-8, mood)

    def _extras(self):
        """Background townspeople: some walk past, some stand and chat."""
        count = int(self.raw.get("people", 0))
        if not count:
            return
        rng = random.Random(self.number * 7 + count)
        used = set(self.story.raw["cast"].values())
        pool = [f[:-5] for f in sorted(os.listdir(home("characters"))) if f.endswith(".json")]
        pool = [n for n in pool if n not in used and look_of(n).get("crowd", True)]
        rng.shuffle(pool)
        lanes = self.place.get("lanes", [])
        spots = [s for s in self.place.get("chat_spots", [])    # not on top of the actors
                 if all(math.hypot(p.start[0] - s[0], p.start[1] - s[1]) > 1.2 for p in self.people.values())]
        rng.shuffle(spots)
        for i in range(count):
            look = look_of(pool[i % len(pool)]) if pool else look_of(next(iter(used)))
            name = f"extra{i + 1}"
            if spots and (i % 2 or not lanes):
                x, y, facing = spots.pop()
                p = Puppet(name, look, x, y, facing, extra=True)
                if self.place.get("lift_chat"):                 # people sitting high up on the stands
                    p.targets["lift"] = [(-9.0, float(self.place.get("chat_height", 1.4)), 0.0)]
                p.loop(0.3 + rng.random(), self.length + 1, "armR", 14, 0.7 + rng.random() * 0.5)
                p.set(-1, 0.1, armR=30, elbowR=60)
            elif lanes:
                (x0, y0), (x1, y1) = rng.sample(rng.choice(lanes), 2) if rng.random() < 0.5 else rng.choice(lanes)
                k = rng.random() * 0.6
                y0 += rng.uniform(-0.3, 0.3)
                p = Puppet(name, look, x0 + (x1 - x0) * k, y0 + (y1 - y0) * k, 0, extra=True)
                p.go(0.0, x1, y1, "walk")
                p.targets["facing"] = [(-9.0, heading(x1 - x0, y1 - y0), 0.0)]
            else:
                break
            self.people[name] = p
        crowd = self.raw.get("crowd")                          # {"behind": "Bacon", "count": 20, "do": "run"}
        if crowd:
            lead = self.who(crowd["behind"])
            for i in range(int(crowd.get("count", 12))):
                row, col = divmod(i, int(crowd.get("across", 4)))
                x = lead.start[0] + (col - (int(crowd.get("across", 4)) - 1) / 2) * 0.95 + rng.uniform(-.1, .1)
                y = lead.start[1] + (row + 1) * 1.15 + rng.uniform(-.1, .1)
                p = Puppet(f"crowd{i + 1}", look_of(pool[i % len(pool)]), x, y, lead.targets["facing"][0][1], True)
                self.people[p.name] = p

    def _act(self, text, line):
        words, options, when = split_action(text)
        if len(words) < 2:
            raise Oops(f'I can\'t read the action "{text}". Write it like "Bacon run to=2,0 @door".')
        name, what = words[0], words[1]
        if what not in VERBS:
            import difflib
            near = difflib.get_close_matches(what, VERBS, 3)
            raise Oops(f'Nobody knows how to "{what}".' + (f' Did you mean {" or ".join(near)}?' if near else "") +
                       " All moves: python bacon.py moves")
        if len(words) > 2:
            options.setdefault("item" if what in ("hold", "eat", "drink", "read", "hide_item", "throw") else
                               "like" if what == "pose" else "mood" if what == "face" else
                               "look" if what == "become" else "to", words[2])
        t = line.when(when)
        mood = options.pop("mood", None) if what != "face" else None
        group = {"everyone": lambda p: not p.extra, "crowd": lambda p: p.extra, "all": lambda p: True}
        folk = [p for p in self.people.values() if group[name](p)] if name in group else [self.who(name)]
        for i, p in enumerate(folk):
            at = t + (0.05 * (i % 5) if len(folk) > 1 else 0)
            if when is None and at < .06 and what in ALREADY:   # a scene opens with it done, not with somebody sitting down
                at = -1.0
            if options.get("to") in ("home", "start"):
                options["to"] = f"{p.start[0]},{p.start[1]}"
            if what in GET_UP and p.resting(at):                # nobody runs away while still sitting
                p.seated.append((at, False))
                if what != "stand":
                    p.relax(at)
            end = VERBS[what](self, p, at, **options)
            if what in ("sit", "lie", "sleep", "kneel"):
                p.seated.append((at + 0.01, True))
            p.busy.append((at - 0.3, max(end, at + 0.2), what))
            if mood:
                p.face(max(0.0, at - 0.04), mood)

    def _follow_talkers(self):
        """Nobody stands like a statue: idle people glance at whoever is doing something."""
        cast = [p for p in self.people.values() if not p.extra]
        for line in self.lines:
            for p in cast:
                if any(a < line.t1 and b > line.t0 for a, b, _ in p.busy) or p.still:
                    continue
                active = [q for q in cast if q is not p and any(line.t0 <= a < line.t1 for a, _, _ in q.busy)]
                if active:
                    VERBS["look"](self, p, line.t0 + 0.25, to=active[0].name, most=40)      # the camera still sees the face

    # ---- cameras -------------------------------------------------------------------------------------------------
    def _plan_shots(self):
        cast = [p.name for p in self.people.values() if not p.extra]
        rng = random.Random(self.number + 3)
        planned = []
        for line in self.lines:
            self._line = line
            written = line.raw.get("shots", [])
            for i, text in enumerate(written):
                words, options, when = split_action(text)
                kind = words[0]
                if kind not in SHOTS:
                    raise Oops(f'"{kind}" is not a kind of shot. Use one of: {", ".join(SHOTS)}.')
                on = [self.who(w).name if self.has(w) else w for w in words[1:]]
                t = line.t0 if when is None and i == 0 else line.when(when) if when else \
                    line.t0 + (line.t1 - line.t0) * i / len(written)
                planned.append(dict(t=max(0.0, t), kind=kind, on=on, by_hand=True, **options))
            if not written:                                     # nobody chose: cut on what happens
                acts = sorted({(max(line.t0, a + 0.3), p.name) for p in self.people.values() if not p.extra
                               for a, _, _ in p.busy if line.t0 <= a + 0.3 < line.t1})
                first = acts[0][1] if acts else (cast[line.t0 > 0 and rng.randrange(len(cast))] if cast else None)
                kind = "wide" if line is self.lines[0] and self.number else rng.choice(["medium", "low", "full"])
                planned.append(dict(t=line.t0, kind=kind, on=[first] if first else []))
                for t, name in acts[1:]:
                    if t - planned[-1]["t"] > 0.9 and name != (planned[-1]["on"] or [None])[0]:
                        planned.append(dict(t=t - 0.12, kind=rng.choice(["medium", "close"]), on=[name]))
        planned.sort(key=lambda s: s["t"])
        planned[0]["t"] = 0.0
        shots = []
        for i, s in enumerate(planned):                         # never stay on one picture for long
            end = planned[i + 1]["t"] if i + 1 < len(planned) else self.length + GAP
            shots.append(s)
            stay = float(s.get("stay", 2.6))
            pieces = max(1, round((end - s["t"]) / (stay * 0.75))) if end - s["t"] > stay else 1
            for k in range(1, pieces):
                kind = {"wide": "medium", "full": "close", "medium": "close", "low": "close", "close": "full",
                        "two": "close"}.get(shots[-1]["kind"], "medium")
                on = s["on"][:1] if k % 2 else s["on"]
                shots.append(dict(t=s["t"] + (end - s["t"]) * k / pieces, kind=kind, on=on))
        for i, s in enumerate(shots):
            s["end"] = shots[i + 1]["t"] if i + 1 < len(shots) else self.length + GAP
            if not s["on"] and s["kind"] not in ("place", "top"):
                s["on"] = cast[:3] if s["kind"] in ("wide", "group") else cast[:1]
        self.shots = [s for s in shots if s["end"] - s["t"] > 0.04]


class Story:
    def __init__(self, name, spoken=None):
        self.name = name
        self.folder = home("stories", name)
        self.raw = load_json(os.path.join(self.folder, "story.json"), f'the story "{name}"')
        for key in ("cast", "scenes"):
            if not self.raw.get(key):
                raise Oops(f'The story "{name}" needs a "{key}" part.')
        self.texts = [ln.get("say", "") for sc in self.raw["scenes"] for ln in sc["lines"]]
        self.spoken = spoken or self._timing_file() or [guess_timing(t) for t in self.texts]
        if len(self.spoken) != len(self.texts):
            raise Oops('The script changed after the voice was made. Run: python bacon.py voice ' + name)
        self.scenes, clock, n = [], 0.0, 0
        for i, raw in enumerate(self.raw["scenes"]):
            lines, t = [], 0.0
            for ln in raw["lines"]:
                sp = self.spoken[n]
                n += 1
                length = sp["length"] + float(ln.get("wait", 0))
                lines.append(Line(ln, t, sp["words"], length))
                t += length + GAP
            self.scenes.append(Scene(self, i, raw, lines, clock))
            clock += t
        self.length = clock

    def _timing_file(self):
        path = os.path.join(self.folder, "work", "timing.json")
        if not os.path.exists(path):
            return None
        data = load_json(path, "the voice timing")
        return data["lines"] if data.get("texts") == self.texts else None

    def captions(self):
        """Every spoken word with its time in the whole video, grouped into short phrases."""
        out = []
        for sc in self.scenes:
            for ln in sc.lines:
                row = []
                for w, a, b in ln.words:
                    row.append((w, sc.start + a, sc.start + b))
                    if len(row) == 3 or re.search(r"[.!?,;:]", w) or sum(len(r[0]) for r in row) > 13:
                        out.append(row)
                        row = []
                if row:
                    out.append(row)
        return out


def guess_timing(text):
    """Before the voice exists: a fair guess of how long every word takes."""
    t, words = 0.0, []
    for w in words_of(text):
        length = 0.11 + 0.052 * len(re.sub(r"\W", "", w))
        words.append([w, round(t, 3), round(t + length, 3)])
        t += length + (0.22 if re.search(r"[.!?,;:]$", w) else 0.02)
    return {"words": words, "length": round(max(t, 0.6), 3)}
