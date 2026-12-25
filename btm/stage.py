"""Builds a scene in Blender, finds good camera positions, checks the picture, and draws the frames."""
import math
import os
import random
import time

import bpy
from mathutils import Euler, Vector

from . import Oops, home
from .body import Body
from .build import box_mesh, empty, flat_mesh, paint, reset, round_mesh, thing, tiles, ball_mesh
from .light import set_light
from .motion import forward, heading
from .pieces import in_hand, put
from .story import GAP, split_action

LENS = 38.0                         # up-down view angle in degrees
GROUNDS = {
    "grass": lambda: paint("#6d9c4c", 1, grain=.22), "dirt": lambda: paint("#8a6b4c", 1, grain=.25),
    "sand": lambda: paint("#d9bf8c", 1, grain=.1), "snow": lambda: paint("#e9f0f7", .9, grain=.04),
    "stone": lambda: tiles("#8a8791", "#5d5a66", (.9, .6), True, .8), "concrete": lambda: tiles("#b3b0aa", "#8b8881", 2.2),
    "road": lambda: paint("#565861", .95, grain=.14), "wood": lambda: tiles("#a9764a", "#5b3d2a", (2.4, .24), True, .5),
    "dark_wood": lambda: tiles("#6b4630", "#38241a", (2.4, .24), True, .5),
    "tile": lambda: tiles("#dfdbd0", "#a9a598", .8, rough=.25), "checker": lambda: tiles("#e8e4da", "#5d6b7a", .6, rough=.25),
    "carpet": lambda: paint("#7f8fa8", 1, grain=.08), "blank": lambda: paint("#dfe3ea", .9),
}
# frame height compared with the person, where to look (0 feet .. 1 head top), camera height angle
FRAMING = {"wide": (2.5, .55, 7), "full": (1.45, .52, 4), "medium": (1.08, .74, 3), "close": (.78, .88, 2),
           "face": (.60, .93, 0), "low": (1.25, .60, -13), "high": (1.5, .60, 34), "follow": (1.7, .55, 9),
           "behind": (1.6, .60, 9), "side": (1.3, .55, 3), "top": (3.0, .3, 62), "two": (1.2, .68, 3),
           "group": (1.7, .55, 6), "over": (.95, .80, 5), "item": (.34, .5, 8), "place": (0, 0, 9)}
SIZE = .88 / 1.78                                               # how much of its height a body is wide, see body.py
WALK_ON = ("road", "path", "rug", "bunting", "flags", "ceiling_light", "window", "door", "picture", "cloud", "grass",
           "flowers", "swings", "wall_lantern", "board", "blackboard", "gate", "glow", "bunting")


class Set:
    """One scene, ready to be photographed."""

    def __init__(self, scene, square=False):
        reset()
        self.s = scene
        self.view = bpy.context.scene
        self.problems = []
        self.lamp, self.face_power = set_light(scene.light, bool(scene.place.get("room")))
        self.walls = []
        self._place()
        self.bodies = {}
        for name, p in scene.people.items():
            looks = []
            for _, look in p.outfits:
                if look["id"] not in [k for k, _ in looks]:
                    looks.append((look["id"], Body(look, f"{name}~{look['id']}")))
            self.bodies[name] = dict(looks)
        self.items = {}
        self._effects()
        cam = bpy.data.cameras.new("camera")
        cam.sensor_fit = "VERTICAL"
        cam.clip_end = 600
        self.cam = bpy.data.objects.new("camera", cam)
        self.view.collection.objects.link(self.cam)
        self.view.camera = self.cam
        self.shape = 9 / 16
        self.solve()

    # ---- the place -----------------------------------------------------------------------------------------------
    def _place(self):
        p = self.s.place
        room = p.get("room")
        self.room = room
        kind = GROUNDS.get((room or p).get("floor", "wood") if room else p.get("ground", "grass"))
        if not kind:
            raise Oops(f'Unknown ground in "{self.s.place_name}". Use one of: {", ".join(GROUNDS)}.')
        if room:
            w, d, h = room["wide"], room["deep"], room.get("high", 3.2)
            thing("floor", box_mesh(w + 12, d + 12, .2, 0), at=(0, 0, -.1), mat=kind())     # goes on under the camera
            wall = paint(room.get("wall", "#e6d9c2"), .95, grain=.05)
            low = paint(room.get("trim", "#8a6a4c"), .7)
            for side, (x, y, sx, sy) in {"back": (0, d / 2 + .1, w + .4, .2), "front": (0, -d / 2 - .1, w + .4, .2),
                                         "left": (-w / 2 - .1, 0, .2, d), "right": (w / 2 + .1, 0, .2, d)}.items():
                obs = [thing("wall", box_mesh(sx, sy, h, 0), at=(x, y, h / 2), mat=wall),
                       thing("wall", box_mesh(sx + (.04 if sy > sx else 0), sy + (.04 if sx > sy else 0), .16, 0),
                             at=(x, y, .08), mat=low)]
                self.walls.append((side, obs))
            top = thing("wall", box_mesh(w, d, .15, 0), at=(0, 0, h + .08), mat=paint(room.get("ceiling", "#efe8da"), .95))
            more = thing("wall", box_mesh(w + 12, d + 12, .15, 0), at=(0, 0, h + .082), mat=paint(room.get("ceiling", "#efe8da"), .95, glow=.12))
            more.visible_shadow = more.visible_diffuse = more.visible_glossy = False      # only fills the picture, never takes light
            self.walls.append(("top", [top, more]))
        else:
            thing("floor", flat_mesh(500, 500, False), mat=kind())
            fl = bpy.data.objects["floor"]
            uv = fl.data = fl.data.copy()
            for lp in uv.uv_layers[0].data:
                lp.uv = (lp.uv[0] * 500, lp.uv[1] * 500)
        self.things = []
        for i, text in enumerate(p.get("things", []) + self.s.raw.get("things", [])):
            words, options, _ = split_action(text)
            ob = put(words[0], options, seed=i + 11)
            ob["kind"] = words[0]
            self.things.append(ob)
            if room:                                           # things on a wall disappear with it
                x, y = ob.location.x, ob.location.y
                w, d = room["wide"], room["deep"]
                near = {"back": d / 2 - y, "front": d / 2 + y, "left": w / 2 + x, "right": w / 2 - x}
                side = min(near, key=near.get)
                if near[side] < .62:
                    next(o for s, o in self.walls if s == side).append(ob)
        rng = random.Random(5)
        for j, text in enumerate(p.get("scatter", [])):         # "pine count=30 from=16 to=40"
            words, o, _ = split_action(text)
            a0, a1 = float(o.pop("from", 14)), float(o.pop("to", 40))
            front = float(o.pop("front", 1))                    # 0 = keep the side behind the camera free
            for i in range(int(o.pop("count", 10))):
                a = rng.random() * math.tau
                r = math.sqrt(rng.uniform(a0 * a0, a1 * a1))
                x, y = r * math.cos(a), r * math.sin(a)
                if y < 0 and rng.random() > front:
                    y = -y
                opts = dict(o, at=f"{x:.2f},{y:.2f}", turn=rng.randrange(360))
                if "high" in o:
                    opts["high"] = float(o["high"]) * rng.uniform(.75, 1.25)
                ob = put(words[0], opts, seed=100 + j * 97 + i)
                ob["kind"] = words[0]
                self.things.append(ob)
        self.movers = []
        for text in self.s.raw.get("passing", []):              # "bus from=-20,7 to=20,7 seconds=3 @bus"
            words, o, when = split_action(text)
            line = next((ln for ln in self.s.lines if when and _says(ln, when)), self.s.lines[0])
            a, b = ([float(v) for v in o[k].split(",")] for k in ("from", "to"))
            ob = put(words[0], {k: v for k, v in o.items() if k not in ("from", "to", "seconds")})
            t = line.when(when)
            self.movers.append((ob, t, float(o.get("seconds", 3)), a, b, heading(b[0] - a[0], b[1] - a[1]) +
                                (90 if words[0] in ("car", "bus") else 0)))

    def _effects(self):
        rng = random.Random(3)
        self.bits = []
        colors = {"dust": "#d8cbb5", "smoke": "#e9e6ef", "star": "#ffe27a", "spark": "#ffd75e", "smoke_small": "#e9e6ef"}
        for t, kind, x, y, z in self.s.puffs:
            for i in range(9):
                a = rng.random() * math.tau
                ob = thing("bit", ball_mesh(.12, 1), mat=paint(colors[kind], 1, glow=3 if kind in ("star", "spark") else .15))
                up = {"dust": .25, "smoke": .8, "smoke_small": .7, "star": rng.uniform(-1, 1), "spark": rng.uniform(-.8, 1.2)}[kind]
                speed = {"dust": 1.0, "smoke": .7, "smoke_small": .18, "star": 1.4, "spark": 1.5}[kind] * rng.uniform(.6, 1.2)
                size = {"dust": 1.0, "smoke": 2.4, "smoke_small": .55, "star": .42, "spark": .4}[kind] * rng.uniform(.7, 1.2)
                self.bits.append((ob, t, (x, y, z), (math.cos(a) * speed, math.sin(a) * speed, up), size,
                                  .8 if kind.startswith("smoke") else .5))
        self.flying = []
        for t, item, a, b, seconds, arc in self.s.tosses:
            self.flying.append((in_hand(item, empty("toss")).parent, t, a, b, seconds, arc))
        self.pits = []
        for t, name in self.s.holes:
            ob = thing("pit", round_mesh(.55, .55, .02, 20), mat=paint("#0a070c", 1))
            self.pits.append((ob, t, name))

    # ---- moving everything to time t -----------------------------------------------------------------------------
    def go(self, t):
        holding = []
        for name, p in self.s.people.items():
            look = p.outfit_at(t)["id"]
            pose = p.pose(t)
            seen = p.visible(t)
            for key, body in self.bodies[name].items():
                on = seen and key == look
                if getattr(body, "on", None) != on:
                    body.on = on
                    body.show(on)
                    for it in list(body.held.values()):
                        self._show(it[1], on)
                if on:
                    body.pose(pose, p.face_at(t))
                    holding.append((body, p.items_at(t)))
        self.view.view_layers[0].update()
        for body, held in holding:
            self._hands(body, held)
        for ob, t0, at, v, size, life in self.bits:
            u = (t - t0) / life
            on = 0 <= u < 1
            ob.hide_render = ob.hide_viewport = not on
            if on:
                k = 1 - (1 - u) ** 2
                ob.location = [at[i] + v[i] * k * .55 for i in range(3)]
                ob.location.z = max(.03, ob.location.z)
                ob.scale = [size * math.sin(math.pi * min(1, u * .9 + .1))] * 3
        for ob, t0, a, b, seconds, arc in self.flying:
            u = (t - t0) / seconds
            self._show(ob, u >= 0)
            u = min(1, max(0, u))
            ob.location = [a[i] + (b[i] - a[i]) * u for i in range(3)]
            ob.location.z += arc * 4 * u * (1 - u)
            ob.rotation_euler = (u * 7, u * 3, 0) if u < 1 else (1.5, 0, .6)
        for ob, t0, name in self.pits:
            ob.hide_render = t < t0
            ob.location = (*self.s.people[name].where(t), .005)
        for ob, t0, seconds, a, b, turn in self.movers:
            u = min(1.4, max(-.4, (t - t0) / seconds))
            ob.location = (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u, 0)
            ob.rotation_euler.z = math.radians(turn)
        self.view.view_layers[0].update()

    @staticmethod
    def _show(ob, on):
        if ob.get("on") != on:
            ob["on"] = on
            for o in [ob, *ob.children_recursive]:
                o.hide_render = o.hide_viewport = not on

    def _hands(self, body, held):
        for hand in ("L", "R", "ride"):
            want, have = held.get(hand), body.held.get(hand)
            if have and have[0] != want:
                self._show(have[1], False)
                body.held[hand] = have = None
            if want and not have:
                key = (body.tag, hand, want)
                if key not in self.items:
                    self.items[key] = in_hand(want, body.ride if hand == "ride" else body.hand[hand])
                self._show(self.items[key], True)
                body.held[hand] = (want, self.items[key])
            if want and hand != "ride":                        # keep things upright, like a real hand would
                ob = self.items[(body.tag, hand, want)]
                par = ob.parent.matrix_world.to_3x3().normalized()
                facing = Euler((0, 0, body.root.rotation_euler.z)).to_matrix()
                ob.rotation_euler = (par.inverted() @ facing).to_euler()
                hand_at = facing.inverted() @ (ob.parent.matrix_world.translation - body.root.matrix_world.translation)
                back = .17 if hand_at.y > .1 and hand_at.z > .5 * body.k else 0      # behind the back, not inside it
                if want.startswith("cake"):
                    back *= 2.2
                ob.location = par.inverted() @ facing @ Vector((0, back, 0))

    def body_of(self, name, t):
        return self.bodies[name][self.s.people[name].outfit_at(t)["id"]]

    # ---- cameras -------------------------------------------------------------------------------------------------
    def _points(self, names, t):
        """Head centre and hip height of each person right now."""
        out = []
        for n in names:
            b = self.body_of(n, t)
            m = b.neck.matrix_world
            out.append((m @ Vector((0, 0, .18)), b.hips.matrix_world.translation.copy(), b.k * 1.78, m.to_3x3() @ Vector((0, -1, 0))))
        return out

    def _beyond(self, side, at):
        r = self.room
        w, d, h = r["wide"] / 2, r["deep"] / 2, r.get("high", 3.2)
        return {"back": at.y > d, "front": at.y < -d, "left": at.x < -w, "right": at.x > w, "top": at.z > h}[side]

    def _hidden_walls(self, at):
        return {o for side, obs in self.walls if self._beyond(side, at) for o in obs} if self.room else set()

    def _blocked(self, a, b, names):
        """What stands between the camera and a point? None = clear."""
        gone = self._hidden_walls(a)
        names = [n + "~" for n in names]
        deps = bpy.context.evaluated_depsgraph_get()
        way = b - a
        far = way.length - .3
        way.normalize()
        start = a.copy()
        for _ in range(12):
            left = far - (start - a).length
            if left <= 0:
                return None
            hit, where, _, _, ob, _ = self.view.ray_cast(deps, start, way, distance=left)
            if not hit:
                return None
            top = ob
            while top.parent:
                top = top.parent
            skip = ob in gone or top in gone or any(top.name.startswith(n) for n in names) or ob.name.startswith(("bit", "pit"))
            if not skip:
                return top.name
            start = where + way * .02
        return None

    def solve(self):
        """Pick a camera place for every shot: in front of the face, nothing in the way, not the same angle twice."""
        last = None
        for n, shot in enumerate(self.s.shots):
            t0, t1, kind, on = shot["t"], shot["end"], shot["kind"], [k for k in shot["on"] if k in self.s.people]
            thing_name = next((k for k in shot["on"] if k not in self.s.people), None)
            times = [t0 + (t1 - t0) * k for k in (.06, .35, .65, .94)]
            tall, look_at, up = FRAMING[kind]
            lens = float(shot.get("lens", LENS))
            tan = math.tan(math.radians(lens / 2))
            samples = []
            for t in times:
                self.go(t)
                samples.append(self._points(on, t) if on else [])
            spot = None
            if thing_name:
                spot = next((o for o in self.things if o.get("kind") == thing_name), None)
                if spot is None and kind != "item":
                    raise Oops(f'Shot "{kind} {thing_name}": there is nobody and nothing called that in scene {self.s.number + 1}.')
            if kind == "place" or not (on or spot):
                self._place_shot(shot)
                last = None
                continue
            if spot is not None:
                pts = [spot.matrix_world @ Vector(c) for o in [spot, *spot.children_recursive] if o.type == "MESH"
                       for c in [Vector(v) @ Vector((0, 0, 0)) if False else o.location for v in [(0, 0, 0)]]]
                height = max([1.0] + [p.z for p in pts]) * 1.15
                aim = [Vector((spot.location.x, spot.location.y, height * .5))] * len(times)
                frame, face = height * 1.35, math.degrees(spot.rotation_euler.z)
                points = [[(aim[0], aim[0], height, None)]] * len(times)
            else:
                points = samples
                aim = []
                for row in samples:
                    c = Vector((0, 0, 0))
                    for head, hips, size, _ in row:
                        base = min(hips.z, head.z) - .5 * size if head.z - hips.z > .35 * size else 0
                        body = head.z - max(base, -9)
                        up_look = head.z - (1 - look_at) * size if head.z - hips.z > .35 * size else (head.z + hips.z) / 2 + .1
                        c += Vector(((head.x if kind in ("close", "face", "medium", "over") else (head.x + hips.x) / 2),
                                     (head.y if kind in ("close", "face", "medium", "over") else (head.y + hips.y) / 2), up_look))
                    aim.append(c / len(row))
                size = max(r[2] for r in samples[0])
                frame = tall * size
                mid = samples[1]
                faces = [r[3] for r in mid if r[3].xy.length > .3]
                f = sum(faces, Vector((0, 0, 0))) if faces else Vector((0, -1, 0))
                face = heading(f.x, f.y) if f.xy.length > .25 else 0.0
                if len(on) > 1 and kind in ("two", "group", "wide", "full", "medium", "high", "low"):
                    a, b = mid[0][0], mid[-1][0]
                    across = heading(b.x - a.x, b.y - a.y)
                    face = min((across + 90, across - 90), key=lambda v: math.cos(math.radians(v - face)) * -1)
                    if abs(f.xy.length) < .4:
                        face = min((across + 90, across - 90), key=lambda v: abs((v + 180) % 360 - 180))
                    spread = max((p[0] - q[0]).xy.length for p in mid for q in mid)
                    frame = max(frame, (spread + 1.25) / self.shape * 1.04)
            if kind == "item" and on:
                aim = []
                for t in times:
                    self.go(t)
                    b = self.body_of(on[0], t)
                    held = self.s.people[on[0]].items_at(t)
                    aim.append(b.hand["L" if "L" in held else "R"].matrix_world.translation.copy() + Vector((0, 0, .16)))
                frame = 1.0
                back = points[1][0][3]
                hips = points[1][0][1]
                d = aim[1] - hips
                face = heading(d.x, d.y) if d.xy.length > .1 else heading(back.x, back.y)
            if kind == "over" and len(on) > 1:                  # over the first one's shoulder, at the second one
                a, b = samples[1][0][0], samples[1][1][0]
                aim = [row[1][0] for row in samples]
                face = heading(a.x - b.x, a.y - b.y)
                frame = max(frame, 2 * tan * ((a - b).xy.length + 1.0) * .55)
            if kind == "behind":
                face += 180
            if kind == "side":
                face += 80
            dist = frame / (2 * tan)
            if kind == "over" and len(on) > 1:
                dist = (samples[1][0][0] - samples[1][1][0]).xy.length + 1.15
            tries = [24, -24, 38, -38, 10, -10, 55, -55, 72, -72] if kind not in ("over", "behind", "side", "item") else \
                [24, -24, 32, -32, 16, -16, 42, -42, 52, -52] if kind == "over" else [0, 14, -14, 30, -30, 50, -50, 75, -75]
            if "from" in shot:
                tries = [float(shot["from"])]
            ups = [up, up + 9, up + 20] if kind != "low" else [up, up + 8, up + 16]
            best, why = None, None
            others = [q for q in self.s.people if q not in on]
            for zoom in (1.0, .8, .62):
                for e in ups:
                    for i, off in enumerate(tries):
                        az = face + off
                        fx, fy = forward(az)
                        ce = math.cos(math.radians(e))
                        go = Vector((fx * ce, fy * ce, math.sin(math.radians(e)))) * dist * zoom
                        bad = i * .25 + (1 - zoom) * 9 + abs(e - up) * .06
                        blocker = None
                        for k in (0, 1, 3):
                            at = aim[k] + go
                            at.z = max(.22, at.z)
                            self.go(times[k])
                            marks = [r[0] for r in points[k]] if kind != "item" else [aim[k]]
                            for m in marks:
                                what = self._blocked(at, m, on[1:] if kind == "over" else on)
                                if what:
                                    bad += 14
                                    blocker = what
                            side = go.cross(Vector((0, 0, 1))).normalized() * frame * .2
                            for m in (side, -side, Vector((0, 0, -frame * .22))):
                                what = self._blocked(at, aim[k] + m, on)
                                if what:
                                    bad += 6 if "~" in what else 1.6
                            for q in others:
                                if self.s.people[q].visible(times[k]) and \
                                        (Vector((*self.s.people[q].where(times[k]), at.z)) - at).length < .8:
                                    bad += 9
                        if last is not None and abs((az - last + 180) % 360 - 180) < 14 and not shot.get("from"):
                            bad += 1.2
                        if best is None or bad < best[0]:
                            best, why = (bad, go, az, zoom), blocker
                    if best[0] < 4:
                        break
                if best[0] < 9:
                    break
            _, go, az, zoom = best
            lens = math.degrees(2 * math.atan(tan / zoom))        # closer camera, wider view: the same picture
            last = az
            if why:
                self.problems.append(("BLOCKED", n, f'{" and ".join(shot["on"])} is behind "{why.split("~")[0]}"'))
            shot.update(track=list(zip(times, aim)), offset=go, view=lens, moving=max((a - aim[0]).length for a in aim) > .5)
            if on and kind not in ("behind", "item", "over", "follow", "top", "side"):
                f = samples[1][0][3]
                turn = math.degrees(f.xy.angle(go.xy, 0)) if f.xy.length > .3 and go.xy.length > .01 else 0
                if turn > 100:
                    self.problems.append(("BACK", n, f"we see the back of {on[0]}'s head"))

    def _place_shot(self, shot, lens=None):
        r = self.room
        lens = float(shot.get("lens", 58))
        wide = float(shot.get("wide", (r["wide"] * .42 if r else self.s.place.get("view", 11))))
        dist = wide / self.shape / (2 * math.tan(math.radians(lens / 2)))
        fx, fy = forward(float(shot.get("from", 14)))
        e = math.radians(float(shot.get("up", 13 if r else 11)))
        aim = Vector((0, .5 if not r else 0, 1.5 if r else wide * .24))
        go = Vector((fx * math.cos(e), fy * math.cos(e), math.sin(e))) * dist
        shot.update(track=[(shot["t"], aim)], offset=go, view=lens, moving=False)
        shot["hide"] = []
        if not r:                                               # houses between the camera and the place step aside
            for o in self.things:
                way = o.location.xy - aim.xy
                if way.length > .45 * go.xy.length and way.angle(go.xy, 9) < math.radians(38) and way.length < go.xy.length * 1.6:
                    shot["hide"].append(o)

    def shot_at(self, t):
        now = self.s.shots[0]
        for s in self.s.shots:
            if s["t"] <= t + 1e-6:
                now = s
        return now

    def shoot(self, t):
        """Put the camera where it belongs at time t."""
        s = self.shot_at(t)
        track = s["track"]
        aim = track[0][1]
        if s["moving"]:
            for (a, p), (b, q) in zip(track, track[1:]):
                if t >= a:
                    u = min(1, (t - a) / max(1e-6, b - a))
                    aim = p + (q - p) * u
        else:
            aim = sum((p for _, p in track), Vector((0, 0, 0))) / len(track)
        age, span = t - s["t"], max(.1, s["end"] - s["t"])
        move = s.get("move", "push")
        k = {"push": 1.03 - .05 * age / max(1.2, span), "pull": .94 + .10 * age / span, "still": 1.0, "orbit": 1.0,
             "crash": 1.5 - .5 * (1 - (1 - min(1, age / .35)) ** 3)}.get(move, 1.0)
        go = s["offset"].copy() * k
        if move == "orbit":
            go.rotate(Euler((0, 0, math.radians(-14 + 28 * age / span))))
        at = aim + go
        at.z = max(.18, at.z)
        shake = sum(v * math.exp(-7 * (t - t0)) for t0, v in self.s.jolts if t >= t0)
        at.x += .012 * math.sin(t * 1.3) + shake * .07 * math.sin(t * 71)
        at.z += .010 * math.sin(t * 1.7) + shake * .07 * math.sin(t * 83 + 1)
        way = aim - at
        self.cam.location = at
        self.cam.rotation_euler = way.to_track_quat("-Z", "Y").to_euler()
        self.cam.rotation_euler.rotate_axis("Z", math.radians(float(s.get("tilt", 0))))
        self.cam.data.angle = math.radians(s["view"])
        if s["kind"] in ("close", "face", "item", "over", "medium"):
            self.cam.data.dof.use_dof = True
            self.cam.data.dof.focus_distance = way.length
            self.cam.data.dof.aperture_fstop = 1.1 if way.length > 1.5 else 2.2
        else:
            self.cam.data.dof.use_dof = False
        side = way.cross(Vector((0, 0, 1))).normalized()
        self.lamp.location = at + Vector((0, 0, .7)) - side * .9
        self.lamp.rotation_euler = (aim - self.lamp.location).to_track_quat("-Z", "Y").to_euler()
        self.lamp.data.energy = self.face_power * 7.5 * way.length ** 2
        for o in self.things:
            off = o in s.get("hide", ())
            if bool(o.get("off")) != off:
                o["off"] = off
                for c in [o, *o.children_recursive]:
                    c.hide_render = off
        for side_name, obs in self.walls:
            off = self._beyond(side_name, at)
            for o in obs:
                if o.get("off") != off:
                    o["off"] = off
                    for c in [o, *o.children_recursive]:
                        c.hide_render = off

    # ---- does it look right? -------------------------------------------------------------------------------------
    def inspect(self):
        """Bodies inside bodies, people inside furniture, long boring shots."""
        s, found = self.s, list(self.problems)
        seen = set()
        t = 0.05
        solids = [o for o in self.things if o.get("kind") not in WALK_ON]
        while t < s.length:
            self.go(t)
            folk = [(n, p, p.where(t)) for n, p in s.people.items() if p.visible(t)]
            for i, (a, p, pa) in enumerate(folk):
                for b, q, pb in folk[i + 1:]:
                    if p.extra and q.extra:
                        continue
                    gap = math.hypot(pa[0] - pb[0], pa[1] - pb[1])
                    ok = any({a, b} == {x, y} and t0 <= t <= t1 for x, y, t0, t1 in s.contacts)
                    way = heading(pb[0] - pa[0], pb[1] - pa[1])
                    need = max(.4, sum((abs(math.sin(math.radians(way - q_.aimed("facing", t)))) * .66 + .16) * SIZE * q_.look_height()
                                       for q_ in (p, q)) - .04)
                    if gap < need and not ok and (a, b) not in seen and abs(p.pose(t)["lift"] - q.pose(t)["lift"]) < 1:
                        seen.add((a, b))
                        found.append(("OVERLAP", t, f"{a} and {b} are inside each other ({gap:.1f} m apart, needs {need:.1f})"))
                if not p.extra and p.pose(t)["lift"] < .5:
                    deps = bpy.context.evaluated_depsgraph_get()
                    start = Vector((pa[0], pa[1], 2.4))
                    for _ in range(14):
                        hit, where, _, _, ob, _ = self.view.ray_cast(deps, start, Vector((0, 0, -1)), distance=start.z - .25)
                        if not hit:
                            break
                        top = ob
                        while top.parent:
                            top = top.parent
                        if top in solids and where.z > .3 and not p.resting(t) and (a, top.name) not in seen:
                            seen.add((a, top.name))
                            found.append(("INSIDE", t, f'{a} is standing inside "{top.get("kind")}"'))
                            break
                        start.z = where.z - .02
            t += .15
        for n, shot in enumerate(s.shots):
            if shot["end"] - shot["t"] > 3.4:
                found.append(("LONG", n, f'one picture stays for {shot["end"] - shot["t"]:.1f} seconds'))
        return found


def _says(line, mark):
    try:
        line.when(mark)
        return True
    except Oops:
        return False


# ---- drawing -------------------------------------------------------------------------------------------------------
QUALITY = {"draft": (270, 480, 6), "good": (540, 960, 14), "best": (1080, 1920, 20)}


def ready_engine(quality, engine, size=None):
    r = bpy.context.scene.render
    w, h, samples = QUALITY[quality]
    if size:
        w, h = size
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    r.image_settings.file_format = "PNG"
    r.image_settings.color_mode = "RGB"
    r.image_settings.compression = 15
    v = bpy.context.scene.view_settings
    for look in ("Khronos PBR Neutral", "Standard"):
        try:
            v.view_transform = look
            break
        except TypeError:
            continue
    if engine == "eevee":
        for name in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
            try:
                r.engine = name
                break
            except TypeError:
                continue
        ee = bpy.context.scene.eevee
        ee.taa_render_samples = samples * 2
        for key, value in (("use_shadows", True), ("use_raytracing", False)):
            if hasattr(ee, key):
                setattr(ee, key, value)
        return
    r.engine = "CYCLES"
    c = bpy.context.scene.cycles
    if engine == "cycles":                                      # no graphics card: fewer samples, the cleaner does the rest
        samples = {"draft": 4, "good": 4}.get(quality, 10)
    c.samples, c.use_adaptive_sampling, c.adaptive_threshold = samples, True, .06
    c.use_denoising, c.denoiser = True, "OPENIMAGEDENOISE"
    if hasattr(c, "denoising_quality"):
        c.denoising_quality = "FAST" if quality != "best" else "HIGH"
    c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transparent_max_bounces = 2, 1, 1, 8
    c.use_light_tree = False                                    # half the time, same picture
    c.caustics_reflective = c.caustics_refractive = False
    c.sample_clamp_indirect = 3
    r.use_persistent_data = True
    if engine == "cycles-gpu":
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
            try:
                prefs.compute_device_type = kind
                prefs.get_devices()
                if any(d.type == kind for d in prefs.devices):
                    for d in prefs.devices:
                        d.use = d.type == kind
                    c.device = "GPU"
                    break
            except TypeError:
                continue


def draw(scene, times, folder, quality="good", engine="cycles", size=None, say=print, stage=None):
    """Draw one scene at the given {number: seconds} as PNG files. Finished pictures are never drawn twice."""
    os.makedirs(folder, exist_ok=True)
    todo = {n: t for n, t in times.items() if not os.path.exists(os.path.join(folder, f"{n:05d}.png"))}
    if not todo:
        return None
    stage = stage or Set(scene)
    ready_engine(quality, engine, size)
    began = time.time()
    for n, t in todo.items():
        t = min(t, scene.length + GAP)
        stage.go(t)
        stage.shoot(t)
        part = os.path.join(folder, f"part_{n:05d}.png")
        bpy.context.scene.render.filepath = part
        bpy.ops.render.render(write_still=True)
        os.replace(part, os.path.join(folder, f"{n:05d}.png"))
        say(f"FRAME {n} {time.time() - began:.1f}", flush=True)
    return stage
