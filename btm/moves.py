"""The verbs a story can use. Each one is a function: verb(stage, who, t, **options) -> time when it is finished.

`stage` is the Scene being directed (see director.py): stage.who(name), stage.sound(t, name, loudness),
stage.puff(t, kind, x, y, z), stage.jolt(t, strength).
Write a story action as text:   "Bacon run to=2,0 @door"
"""
import math

from . import Oops
from .motion import GAITS, forward, heading

VERBS = {}
POSES = {
    "ease": {},
    "hips": dict(arms=10, outs=48, elbows=95, turns=-55),
    "crossed": dict(arms=48, outs=-8, elbows=105, turns=60, lean=-4),
    "think": dict(armR=62, outR=-6, elbowR=125, turnR=25, armL=38, elbowL=85, turnL=55, nod=8, tilt=9),
    "shrug": dict(arms=28, outs=34, elbows=78, turns=-45, tilt=14),
    "scared": dict(arms=58, outs=6, elbows=108, turns=18, crouch=0.28, lean=12, nod=-6),
    "shock": dict(arms=138, outs=30, elbows=112, turns=10, lean=-9, nod=-10),
    "guard": dict(arms=62, outs=8, elbows=112, turns=14, crouch=0.2, legL=14, legR=-16, lean=8),
    "cheer": dict(arms=168, outs=22, elbows=14, lean=-6, nod=-12),
    "sad": dict(arms=6, elbows=6, lean=12, nod=30),
    "hidden": dict(armR=-58, outR=4, elbowR=84, turnR=80),
    "beg": dict(arms=74, outs=-10, elbows=72, turns=20, lean=14, crouch=0.35),
    "power": dict(arms=-18, outs=52, elbows=38, lean=-8, nod=-8, splits=14),
    "offer": dict(armR=78, elbowR=14, lean=6),
    "stop": dict(armR=88, elbowR=4, lean=-4),
    "facepalm": dict(armR=108, outR=-14, elbowR=128, turnR=24, nod=22),
    "salute": dict(armR=104, outR=42, elbowR=128, turnR=30),
    "flex": dict(arms=12, outs=86, elbows=112, turns=-88),
    "pray": dict(arms=62, outs=-12, elbows=92, turns=34, nod=22),
    "cower": dict(arms=128, outs=2, elbows=128, crouch=0.75, lean=34, nod=30),
}


def verb(*names):
    def keep(fn):
        for n in names:
            VERBS[n] = fn
        return fn
    return keep


def _spot(stage, p, t, to, near=0.0):
    """`to` is "x,y" or somebody's name (then stop `near` metres before them)."""
    if isinstance(to, str) and stage.has(to):
        other = stage.who(to)
        ox, oy = other.where(t)
        x, y = p.where(t)
        gap = math.hypot(ox - x, oy - y) or 1.0
        keep = near or 1.15
        k = max(0.0, (gap - keep) / gap)
        return x + (ox - x) * k, y + (oy - y) * k
    try:
        x, y = (float(v) for v in (to.split(",") if isinstance(to, str) else to))
    except (ValueError, AttributeError):
        raise Oops(f'I don\'t know where "{to}" is. Use a name from the scene or two numbers like to=2,0.')
    return x, y


def _face_other(stage, p, t, name):
    ox, oy = stage.who(name).where(t)
    x, y = p.where(t)
    if math.hypot(ox - x, oy - y) > 0.05:
        p.turn_to(t, heading(ox - x, oy - y))


# ---- getting around ------------------------------------------------------------------------------------------------
def _travel(gait):
    def go(stage, p, t, to=None, by=None, face=None, near=0.0, seconds=None, speed=None, **_):
        if to is None:
            x, y = p.where(t)
            fx, fy = forward(p.aimed("facing", t))
            to = (x + fx * float(by or 3), y + fy * float(by or 3))
        x, y = _spot(stage, p, t, to, float(near))
        if speed:
            x0, y0 = p.where(t)
            seconds = math.hypot(x - x0, y - y0) / float(speed)
        end = p.go(t, x, y, gait, float(seconds) if seconds else None)
        if isinstance(to, str) and stage.has(to):
            _face_other(stage, p, end, to)
        elif face:
            stage.turn(p, end, face)
        _, step, *_rest = GAITS[gait]
        x0, y0 = p.where(t)
        count = int(math.hypot(x - x0, y - y0) / step)
        for i in range(1, count + 1):
            stage.sound(t + (end - t) * i / (count + 0.5), "step", 0.5 if gait in ("run", "stomp") else 0.28, p)
        return end
    return go


for _g in GAITS:
    VERBS[_g] = _travel(_g)


@verb("dash")
def dash(stage, p, t, to=None, by=5, **_):
    stage.sound(t, "whoosh", 0.7, p)
    return VERBS["run"](stage, p, t, to=to, by=by, speed=9)


@verb("turn")
def turn(stage, p, t, to="camera", **_):
    stage.turn(p, t, to)
    return t + 0.3


@verb("look")
def look(stage, p, t, to=None, side=None, up=0, most=75, **_):
    """Head only. to=Name, or side=left / right, up=20."""
    angle = {"left": 55, "right": -55, None: 0}.get(side, 0)
    if to and stage.has(to):
        ox, oy = stage.who(to).where(t)
        x, y = p.where(t)
        angle = (heading(ox - x, oy - y) - p.aimed("facing", t) + 180) % 360 - 180
        angle = max(-most, min(most, angle))
    p.set(t, 0.08, look=angle, nod=-float(up))
    return t + 0.25


@verb("jump")
def jump(stage, p, t, to=None, high=0.7, **_):
    air = 0.32 + 0.3 * math.sqrt(float(high))
    p.set(t, 0.06, crouch=0.55, arms=-40, lean=20)
    up = t + 0.16
    p.set(up, 0.05, crouch=0, arms=155, lean=-6, legL=26, legR=-18, knees=34)
    for i in range(9):                                         # a real arc
        u = i / 8
        p.set(up + air * u, air / 8, lift=float(high) * 4 * u * (1 - u))
    land = up + air
    if to is not None:
        x, y = _spot(stage, p, t, to)
        p.go(up, x, y, "slide", air)
    stage.sound(up, "whoosh", 0.35, p)
    stage.sound(land, "thud", 0.45, p)
    stage.puff(land, "dust", *p.where(land + 0.01), 0)
    p.set(land, 0.05, lift=0, crouch=0.5, arms=30, legs=0, knees=0, lean=14)
    p.relax(land + 0.16, "arms", "legs", "body")
    return land + 0.35


@verb("hop")
def hop(stage, p, t, times=1, **_):
    for i in range(int(times)):
        a = t + i * 0.3
        p.set(a, 0.08, lift=0.22, arms=40, outs=35)
        p.set(a + 0.13, 0.08, lift=0, arms=0, outs=8)
        stage.sound(a + 0.2, "step", 0.3, p)
    p.relax(t + int(times) * 0.3, "arms")
    return t + int(times) * 0.3


# ---- hits and falls ------------------------------------------------------------------------------------------------
@verb("fall")
def fall(stage, p, t, way="back", dead=False, loud=0.8, **_):
    """way=back or front. dead=yes: never moves again."""
    sign = -1 if way == "back" else 1
    p.set(t, 0.05, arms=95 if sign > 0 else 60, outs=50, lean=8 * sign, knees=18)
    p.set(t + 0.08, 0.3, tip=88 * sign, hip=0.20)
    hit = t + 0.38
    p.set(hit, 0.05, arms=20 if sign < 0 else 150, outs=62, lean=0, knees=6, legL=8, legR=-4, splits=10, nod=-8 * sign)
    stage.sound(hit, "bodyfall", float(loud), p)
    stage.puff(hit, "dust", *p.where(hit), 0)
    stage.jolt(hit, 0.5)
    if dead:
        p.still.append((hit + 0.3, 1e9))
        p.face(hit, "asleep")
    return hit + 0.3


@verb("faint")
def faint(stage, p, t, **_):
    p.face(t, "dizzy")
    p.set(t, 0.2, side=12, nod=-12)
    p.set(t + 0.25, 0.2, side=-14)
    end = fall(stage, p, t + 0.5, loud=0.6)
    p.face(t + 0.8, "asleep")
    return end


@verb("trip")
def trip(stage, p, t, **_):
    x, y = p.where(t)
    fx, fy = forward(p.aimed("facing", t))
    p.go(t, x + fx * 1.1, y + fy * 1.1, "slide", 0.45, turn=False)
    return fall(stage, p, t, way="front")


@verb("thrown", "knockback")
def thrown(stage, p, t, by=2.5, high=0.6, away=None, **_):
    """Fly backwards and land on the back. away=Name flies away from that person."""
    x, y = p.where(t)
    if away:
        _face_other(stage, p, t, away)
    fx, fy = forward(p.aimed("facing", t))
    p.go(t, x - fx * float(by), y - fy * float(by), "slide", 0.62, turn=False)
    p.set(t, 0.04, arms=88, outs=30, legs=58, lean=30, nod=30)
    for i in range(7):
        u = i / 6
        p.set(t + 0.5 * u, 0.08, lift=float(high) * 4 * u * (1 - u))
    p.set(t + 0.1, 0.35, tip=-88, hip=0.20)
    hit = t + 0.52
    p.set(hit, 0.05, lift=0, arms=24, outs=66, legs=4, lean=0, nod=8, splits=12)
    stage.sound(t, "whoosh", 0.6, p)
    stage.sound(hit, "bodyfall", 1.0, p)
    stage.puff(hit, "dust", *p.where(hit), 0)
    stage.jolt(hit, 0.9)
    return hit + 0.3


@verb("getup", "get_up")
def getup(stage, p, t, **_):
    p.set(t, 0.18, crouch=0.8, lean=34, arms=36, elbows=14, legs=0, splits=0, nod=0)
    p.set(t + 0.05, 0.3, tip=0, hip=1.0)
    p.relax(t + 0.42)
    stage.sound(t + 0.1, "cloth", 0.4, p)
    return t + 0.75


@verb("punch")
def punch(stage, p, t, to=None, hard=False, **_):
    """The hit lands exactly at the chosen word."""
    a = t - 0.2
    if to:
        _face_other(stage, p, a - 0.1, to)
    p.set(a, 0.05, twist=-34, armR=-30, outR=22, elbowR=112, armL=52, elbowL=92, crouch=0.22, lean=6)
    p.set(t - 0.06, 0.035, twist=34, armR=94, outR=0, elbowR=2, lean=20, armL=6, elbowL=70)
    stage.sound(t - 0.07, "whoosh", 0.5, p)
    if to:
        stage.sound(t, "punch", 1.0 if hard else 0.8, p)
        stage.jolt(t, 0.8 if hard else 0.5)
        (thrown if hard else hurt)(stage, stage.who(to), t, away=p.name)
        x, y = stage.who(to).where(t)
        stage.puff(t, "star", x, y, 1.15)
    p.set(t + 0.22, 0.12, twist=0, lean=0, crouch=0)
    p.relax(t + 0.3, "arms", "legs")
    return t + 0.5


@verb("uppercut")
def uppercut(stage, p, t, to=None, **_):
    if to:
        _face_other(stage, p, t - 0.35, to)
    p.set(t - 0.26, 0.08, crouch=0.7, twist=-30, armR=-20, elbowR=95, lean=18)
    p.set(t - 0.05, 0.05, crouch=0, twist=26, armR=165, elbowR=26, lean=-10, lift=0.22)
    p.set(t + 0.25, 0.1, lift=0)
    if to:
        stage.sound(t, "punch", 1.0, p)
        stage.jolt(t, 1.0)
        thrown(stage, stage.who(to), t, by=1.6, high=1.3, away=p.name)
        stage.puff(t, "star", *stage.who(to).where(t), 1.3)
    p.relax(t + 0.42)
    return t + 0.6


@verb("kick")
def kick(stage, p, t, to=None, hard=True, **_):
    if to:
        _face_other(stage, p, t - 0.3, to)
    p.set(t - 0.2, 0.07, legR=-32, kneeR=70, lean=8, arms=30, outs=38, elbows=60)
    p.set(t - 0.05, 0.04, legR=98, kneeR=0, lean=-24, twist=16)
    stage.sound(t - 0.06, "whoosh", 0.6, p)
    if to:
        stage.sound(t, "punch", 0.9, p)
        stage.jolt(t, 0.8)
        (thrown if hard else hurt)(stage, stage.who(to), t, away=p.name)
        stage.puff(t, "star", *stage.who(to).where(t), 1.0)
    p.relax(t + 0.24)
    return t + 0.5


@verb("slap")
def slap(stage, p, t, to=None, **_):
    if to:
        _face_other(stage, p, t - 0.3, to)
    p.set(t - 0.2, 0.06, twist=-30, armR=80, outR=62, elbowR=20)
    p.set(t - 0.05, 0.04, twist=32, armR=88, outR=-28, elbowR=6)
    if to:
        q = stage.who(to)
        stage.sound(t, "slap", 0.9, p)
        stage.jolt(t, 0.4)
        q.set(t, 0.04, look=62, tilt=-14, twist=20)
        q.face(t, "hurt")
        q.relax(t + 0.7, "head", "body")
    p.relax(t + 0.3)
    return t + 0.5


@verb("push")
def push(stage, p, t, to=None, hard=True, **_):
    if to:
        _face_other(stage, p, t - 0.3, to)
    p.set(t - 0.2, 0.06, arms=50, elbows=112, lean=-8)
    p.set(t - 0.05, 0.05, arms=90, elbows=4, lean=26)
    if to:
        stage.sound(t, "thud", 0.6, p)
        (thrown if hard else hurt)(stage, stage.who(to), t, away=p.name)
    p.relax(t + 0.35)
    return t + 0.5


@verb("hurt")
def hurt(stage, p, t, **_):
    p.face(t, "hurt")
    p.set(t, 0.04, lean=-28, nod=-34, arms=40, outs=34, crouch=0.2)
    p.set(t + 0.18, 0.08, lean=20, nod=14, arms=48, elbows=100, outs=2)
    p.relax(t + 0.75)
    return t + 0.9


@verb("block")
def block(stage, p, t, hold=0.6, **_):
    p.set(t - 0.08, 0.05, arms=84, outs=-6, elbows=116, turns=20, crouch=0.3, lean=10, nod=14)
    stage.sound(t, "thud", 0.5, p)
    p.relax(t + float(hold))
    return t + float(hold) + 0.2


@verb("dodge")
def dodge(stage, p, t, side="left", **_):
    k = 1 if side == "left" else -1
    x, y = p.where(t)
    a = math.radians(p.aimed("facing", t))
    p.go(t - 0.1, x + math.cos(a) * 0.8 * k, y + math.sin(a) * 0.8 * k, "slide", 0.25, turn=False)
    p.set(t - 0.1, 0.05, side=-28 * k, crouch=0.4, arms=40, elbows=95)
    stage.sound(t - 0.08, "whoosh", 0.4, p)
    p.relax(t + 0.3)
    return t + 0.5


# ---- sitting and resting -------------------------------------------------------------------------------------------
@verb("sit")
def sit(stage, p, t, on=None, high=None, **_):
    """on=chair uses the nearest seat with that name in the place. Without it, sits on the floor."""
    seat = stage.seat(on, p, t) if on else None
    if seat:
        x, y, z, facing = seat
        p.go(t, x, y, "slide", 0.22, turn=False)
        p.turn_to(t, facing)
        high = z if high is None else float(high)
    high = float(high or 0.0)
    leg = 0.352 * p.look_height()
    if high > 0.2:
        p.set(t, 0.14, hip=(high + 0.13) / leg, legs=88, knees=86, lean=2)
    else:
        p.set(t, 0.14, hip=0.17 / leg, legs=90, knees=0, splits=9, lean=2)
    p.set(t, 0.14, arms=28, elbows=26)
    stage.sound(t + 0.16, "cloth", 0.4, p)
    return t + 0.4


@verb("stand")
def stand(stage, p, t, **_):
    p.set(t, 0.12, lean=26, crouch=0.2)
    p.relax(t + 0.12)
    stage.sound(t + 0.1, "cloth", 0.3, p)
    return t + 0.45


@verb("lie")
def lie(stage, p, t, on=None, **_):
    spot = stage.seat(on, p, t) if on else None
    high = 0.0
    if spot:
        x, y, high, facing = spot
        p.go(t, x, y, "slide", 0.25, turn=False)
        p.turn_to(t, facing)
    leg = 0.352 * p.look_height()
    p.set(t, 0.2, tip=-90, hip=(high + 0.17) / leg, arms=4, outs=10, legs=0, knees=0, crouch=0)
    return t + 0.4


@verb("sleep")
def sleep(stage, p, t, on=None, **_):
    end = lie(stage, p, t, on=on)
    p.face(t + 0.1, "asleep")
    p.still.append((end, 1e9))
    p.loop(end, end + 600, "lean", 1.6, 0.28)
    return end


@verb("kneel")
def kneel(stage, p, t, **_):
    p.set(t, 0.14, hip=0.62, legL=72, kneeL=98, legR=-22, kneeR=72, lean=10)
    return t + 0.35


# ---- things in hands -----------------------------------------------------------------------------------------------
def _close(p, t, hand):
    p.items = [(a, min(b, t) if h == hand and b > t else b, i, h) for a, b, i, h in p.items if a < t or h != hand]


@verb("hold")
def hold(stage, p, t, item="candle", hand="right", up=True, until=None, **_):
    h = "L" if hand == "left" else "R"
    end = stage.when(until) if until else 1e9
    _close(p, t, h)
    p.items.append((t, end, item, h))
    p.set(t, 0.08, **{"arm" + h: 58 if up else 8, "elbow" + h: 46 if up else 10})
    if end < 1e8:
        p.relax(end, "arms")
    return t + 0.2


@verb("hide_item")
def hide_item(stage, p, t, item="candle", **_):
    """Hold something behind the back. `reveal` brings it to the front."""
    _close(p, t, "R")
    p.items.append((t, 1e9, item, "R"))
    p.set(t, 0.05, **POSES["hidden"])
    return t + 0.2


@verb("reveal")
def reveal(stage, p, t, **_):
    p.set(t, 0.1, armR=84, outR=2, elbowR=18, turnR=0)
    p.relax(t, "body")
    p.set(t, 0.1, armL=0, outL=4, turnL=0, elbowL=8)
    stage.sound(t, "rise", 0.5, p)
    return t + 0.3


@verb("drop")
def drop(stage, p, t, hand="right", **_):
    h = "L" if hand == "left" else "R"
    held = p.items_at(t).get(h)
    _close(p, t, h)
    if held:
        x, y = p.where(t)
        fx, fy = forward(p.aimed("facing", t))
        stage.toss(t, held, (x + fx * 0.45, y + fy * 0.45, 1.0), (x + fx * 0.7, y + fy * 0.7, 0.05), 0.35, 0.0)
        stage.sound(t + 0.35, "clink", 0.7, p)
    p.relax(t + 0.1, "arms")
    return t + 0.4


@verb("give")
def give(stage, p, t, to=None, item=None, **_):
    if not to:
        raise Oops('"give" needs somebody: for example "Bacon give to=Remy item=letter".')
    q = stage.who(to)
    item = item or p.items_at(t).get("R") or "letter"
    _face_other(stage, p, t - 0.3, to)
    _face_other(stage, q, t - 0.3, p.name)
    _close(p, t - 0.3, "R")
    p.items.append((t - 0.3, t + 0.12, item, "R"))
    p.set(t - 0.25, 0.1, armR=80, elbowR=10, lean=8)
    q.set(t - 0.1, 0.1, armR=78, elbowR=14, lean=6)
    _close(q, t + 0.12, "R")
    q.items.append((t + 0.12, 1e9, item, "R"))
    q.set(t + 0.4, 0.12, armR=52, elbowR=52, lean=0)
    p.relax(t + 0.3)
    stage.sound(t + 0.12, "pop", 0.4, q)
    return t + 0.6


@verb("throw")
def throw(stage, p, t, item=None, to=None, **_):
    item = item or p.items_at(t).get("R") or "ball"
    if to:
        _face_other(stage, p, t - 0.4, to)
    _close(p, t - 0.35, "R")
    p.items.append((t - 0.35, t, item, "R"))
    p.set(t - 0.32, 0.1, armR=190, elbowR=80, twist=-26, lean=-14)
    p.set(t - 0.06, 0.05, armR=70, elbowR=4, twist=26, lean=20)
    x, y = p.where(t)
    fx, fy = forward(p.aimed("facing", t))
    end = stage.who(to).where(t) if to and stage.has(to) else (x + fx * 5, y + fy * 5)
    stage.toss(t, item, (x + fx * 0.6, y + fy * 0.6, 1.5), (*end, 1.0 if to else 0.1), 0.45, 0.6)
    stage.sound(t, "whoosh", 0.6, p)
    p.relax(t + 0.3)
    return t + 0.5


@verb("eat", "drink")
def eat(stage, p, t, item="sandwich", hold=1.6, **_):
    p.items.append((t, t + float(hold), item, "R"))
    p.set(t, 0.1, armR=78, outR=-8, elbowR=112, turnR=16)
    p.loop(t + 0.15, t + float(hold), "nod", 7, 3.0)
    for i in range(int(float(hold) * 2)):
        stage.sound(t + 0.2 + i * 0.5, "munch", 0.4, p)
    p.relax(t + float(hold), "arms", "head")
    return t + float(hold)


@verb("blow")
def blow(stage, p, t, **_):
    """Blow out what you hold (cake, candle, lantern), or what somebody holds in front of you (to=Name)."""
    who = stage.who(_["to"]) if _.get("to") else p
    if who is not p:
        _face_other(stage, p, t - 0.4, who.name)
    p.set(t - 0.3, 0.12, lean=-12, nod=-8)
    p.set(t - 0.05, 0.07, lean=16, nod=12)
    p.face(t - 0.05, "talk")
    p.face(t + 0.35, "calm")
    held = who.items_at(t)
    for h, thing in held.items():
        out = {"cake": "cake_out", "lantern": "dead_lantern"}.get(thing)
        _close(who, t, h)
        if out:
            who.items.append((t, 1e9, out, h))
    x, y = who.where(t)
    fx, fy = forward(who.aimed("facing", t))
    stage.puff(t + 0.03, "smoke_small", x + fx * .5, y + fy * .5, 1.25)
    stage.sound(t - 0.05, "blow_out", 0.8, p)
    p.relax(t + 0.4, "body", "head")
    return t + 0.6


@verb("read")
def read(stage, p, t, item="book", hold=2.0, **_):
    p.items.append((t, t + float(hold), item, "R"))
    p.set(t, 0.1, arms=52, outs=-4, elbows=74, turns=14, nod=26)
    p.relax(t + float(hold), "arms", "head")
    return t + float(hold)


@verb("selfie", "photo")
def photo(stage, p, t, item=None, **_):
    p.items.append((t - 0.4, t + 0.5, item or "phone", "R"))
    p.set(t - 0.35, 0.1, armR=112, outR=16, elbowR=16, tilt=12, lean=-6)
    stage.sound(t, "shutter", 0.8, p)
    stage.flash(t)
    p.relax(t + 0.5)
    return t + 0.6


@verb("ride")
def ride(stage, p, t, to=None, on="bike", by=8, speed=4, **_):
    x, y = p.where(t)
    if to is None:
        fx, fy = forward(p.aimed("facing", t))
        to = (x + fx * float(by), y + fy * float(by))
    x1, y1 = _spot(stage, p, t, to)
    seconds = math.hypot(x1 - x, y1 - y) / float(speed)
    p.turn_to(max(0, t - 0.2), heading(x1 - x, y1 - y), 0.02)
    p.go(t, x1, y1, "slide_even", seconds, turn=False)
    p.items.append((t - 0.2, t + seconds + 0.6, on, "ride"))
    p.set(max(0, t - 0.2), 0.05, arms=62, elbows=16, lean=16, **({"hip": 1.12} if on == "bike" else {"lift": 0.16}))
    if on == "bike":
        for s, ph in (("L", 0.0), ("R", 0.5)):
            p.set(max(0, t - 0.2), 0.05, **{"leg" + s: 52, "knee" + s: 62})
            p.loop(t, t + seconds, "leg" + s, 24, 1.6, ph)
            p.loop(t, t + seconds, "knee" + s, 24, 1.6, ph + 0.25)
    p.relax(t + seconds + 0.6)
    return t + seconds


# ---- feelings and talking ------------------------------------------------------------------------------------------
@verb("pose")
def pose(stage, p, t, like="hips", hold=None, **_):
    if like not in POSES:
        raise Oops(f'There is no pose "{like}". Try one of: {", ".join(POSES)}.')
    p.relax(t, "arms", "head", "body")
    p.set(t, 0.07, **POSES[like])
    if hold:
        p.relax(t + float(hold))
    return t + 0.3


def _feeling(name, mood, noise=None):
    def act(stage, p, t, hold=None, **_):
        p.face(max(0, t - 0.04), mood)
        pose(stage, p, t, like=name, hold=hold)
        if noise:
            stage.sound(t, noise, 0.5, p)
        return t + 0.35
    return act


for _name, _mood, _noise in (("shock", "shocked", "sting"), ("scared", "scared", None), ("cheer", "joy", None),
                             ("think", "unsure", None), ("shrug", "unsure", None), ("beg", "pleading", None),
                             ("cower", "scared", None), ("facepalm", "annoyed", "slap"), ("guard", "angry", None),
                             ("power", "evil", "rise")):
    VERBS[_name] = _feeling(_name, _mood, _noise)


@verb("face")
def face(stage, p, t, mood="happy", **_):
    p.face(t, mood)
    return t


@verb("talk", "say")
def talk(stage, p, t, hold=1.2, **_):
    calm = p.face_at(t)
    n = max(1, int(float(hold) / 0.14))
    for i in range(n):
        p.face(t + i * 0.14, "talk" if i % 2 == 0 else calm)
    p.face(t + n * 0.14, calm)
    p.set(t, 0.09, armR=48, outR=14, elbowR=62, nod=-5)
    p.loop(t, t + float(hold), "armR", 9, 2.2)
    p.loop(t, t + float(hold), "nod", 4, 2.6)
    p.relax(t + float(hold), "arms", "head")
    return t + float(hold)


@verb("scream", "shout")
def scream(stage, p, t, hold=0.8, **_):
    p.face(t, "scream")
    p.set(t, 0.05, arms=-22, outs=38, elbows=20, lean=18, nod=-18, crouch=0.12)
    p.loop(t, t + float(hold), "look", 3, 14)
    stage.jolt(t, 0.6)
    p.relax(t + float(hold))
    return t + float(hold)


@verb("laugh")
def laugh(stage, p, t, hold=1.2, evil=False, **_):
    p.face(t, "evil" if evil else "laugh")
    p.set(t, 0.08, lean=-12, nod=-16, arms=34, elbows=92, outs=2, turns=36)
    p.loop(t, t + float(hold), "lean", 5, 5.5)
    p.relax(t + float(hold))
    return t + float(hold)


@verb("cry")
def cry(stage, p, t, hold=1.6, **_):
    p.face(t, "crying")
    p.set(t, 0.1, arms=92, outs=-12, elbows=124, turns=24, lean=18, nod=26)
    p.loop(t, t + float(hold), "lean", 3, 4.2)
    p.relax(t + float(hold), "arms")
    return t + float(hold)


@verb("wave")
def wave(stage, p, t, hold=1.0, **_):
    p.set(t, 0.07, armR=12, outR=148, elbowR=28)
    p.loop(t + 0.1, t + float(hold), "outR", 18, 3.0)
    p.relax(t + float(hold), "arms")
    return t + float(hold)


@verb("point")
def point(stage, p, t, to=None, hold=1.0, **_):
    if to and stage.has(to):
        _face_other(stage, p, t - 0.1, to)
    p.set(t, 0.05, armR=92, outR=0, elbowR=0, lean=8)
    p.relax(t + float(hold), "arms", "body")
    return t + 0.3


@verb("nod")
def nod(stage, p, t, times=2, **_):
    p.loop(t, t + int(times) * 0.32, "nod", 14, 3.1)
    return t + int(times) * 0.32


@verb("shake_head")
def shake_head(stage, p, t, times=2, **_):
    p.loop(t, t + int(times) * 0.36, "look", 26, 2.8)
    return t + int(times) * 0.36


@verb("tremble")
def tremble(stage, p, t, hold=1.5, **_):
    for d, k, s in (("side", 1.6, 13), ("look", 2.5, 11), ("armL", 4, 12), ("armR", 4, 13)):
        p.loop(t, t + float(hold), d, k, s)
    return t + float(hold)


@verb("clap")
def clap(stage, p, t, hold=1.2, **_):
    p.set(t, 0.08, arms=62, outs=8, elbows=58, turns=10)
    n = int(float(hold) / 0.25)
    p.loop(t, t + float(hold), "outL", 14, 4)
    p.loop(t, t + float(hold), "outR", 14, 4)
    for i in range(n):
        stage.sound(t + 0.19 + i * 0.25, "slap", 0.35, p)
    p.relax(t + float(hold), "arms")
    return t + float(hold)


@verb("dance")
def dance(stage, p, t, hold=2.0, **_):
    p.face(t, "joy")
    p.set(t, 0.1, arms=70, elbows=82, outs=30)
    for d, k, s, ph in (("side", 12, 2, 0), ("twist", 22, 2, .25), ("armL", 38, 2, 0), ("armR", 38, 2, .5),
                        ("crouch", 0.16, 4, 0), ("legL", 14, 2, 0), ("legR", 14, 2, .5)):
        p.loop(t, t + float(hold), d, k, s, ph)
    p.relax(t + float(hold))
    return t + float(hold)


# ---- two people ----------------------------------------------------------------------------------------------------
@verb("hug")
def hug(stage, p, t, to=None, hold=1.4, **_):
    if not to:
        raise Oops('"hug" needs somebody: for example "Bacon hug to=Remy".')
    q = stage.who(to)
    _face_other(stage, p, t - 0.3, to)
    _face_other(stage, q, t - 0.3, p.name)
    x, y = _spot(stage, p, t, to, 0.52)
    p.go(t - 0.25, x, y, "slide", 0.25, turn=False)
    for a, tw in ((p, 8), (q, -8)):
        a.set(t - 0.05, 0.08, arms=76, outs=16, elbows=52, turns=34, lean=6, side=tw, nod=12)
        a.relax(t + float(hold))
    stage.sound(t, "cloth", 0.5, p)
    stage.touching(p.name, to, t - 0.4, t + float(hold) + 1.0)
    return t + float(hold)


@verb("highfive")
def highfive(stage, p, t, to=None, **_):
    q = stage.who(to)
    _face_other(stage, p, t - 0.4, to)
    _face_other(stage, q, t - 0.4, p.name)
    x, y = _spot(stage, p, t, to, 0.95)
    p.go(t - 0.3, x, y, "slide", 0.25, turn=False)
    p.set(t - 0.08, 0.06, armR=122, elbowR=12)
    q.set(t - 0.08, 0.06, armL=122, elbowL=12)
    stage.sound(t, "slap", 0.9, p)
    stage.puff(t, "star", (x + q.where(t)[0]) / 2, (y + q.where(t)[1]) / 2, 1.6)
    p.relax(t + 0.3)
    q.relax(t + 0.3)
    return t + 0.5


@verb("grab")
def grab(stage, p, t, to=None, hold=1.0, **_):
    q = stage.who(to)
    _face_other(stage, p, t - 0.2, to)
    x, y = _spot(stage, p, t, to, 0.8)
    p.go(t - 0.2, x, y, "slide", 0.18, turn=False)
    p.set(t, 0.05, arms=84, elbows=24, lean=12)
    q.set(t, 0.05, lean=-10, outs=34, arms=20)
    q.face(t, "scared")
    stage.sound(t, "cloth", 0.7, p)
    stage.touching(p.name, to, t - 0.3, t + float(hold) + 1.0)
    p.relax(t + float(hold))
    q.relax(t + float(hold))
    return t + float(hold)


@verb("follow")
def follow(stage, p, t, to=None, behind=1.4, until=None, **_):
    """Keep walking after somebody, with a small delay."""
    q = stage.who(to)
    end = stage.when(until) if until else stage.length
    a = t
    while a < end - 0.1:
        x, y = q.where(a)
        fx, fy = forward(q.aimed("facing", a))
        p.go(a, x - fx * float(behind), y - fy * float(behind), "walk", 0.5)
        a += 0.5
    return end


# ---- magic ---------------------------------------------------------------------------------------------------------
@verb("vanish")
def vanish(stage, p, t, **_):
    p.shown.append((t, False))
    stage.puff(t, "smoke", *p.where(t), 0.8)
    stage.sound(t, "poof", 0.8, p)
    return t


@verb("appear")
def appear(stage, p, t, quiet=False, **_):
    p.shown.append((-8.0, False))
    p.shown.append((t, True))
    p.shown.sort(key=lambda k: k[0])
    if not quiet:
        p.set(t - 0.05, 0.01, size=0.4)
        p.set(t + 0.02, 0.05, size=1.0)
        stage.puff(t, "smoke", *p.where(t), 0.8)
        stage.sound(t, "poof", 0.7, p)
    return t + 0.3


@verb("become")
def become(stage, p, t, look=None, **_):
    """Change into another character: "Bacon become look=ghost"."""
    p.outfits.append((t, stage.cast_look(look)))
    p.set(t, 0.03, size=1.18)
    p.set(t + 0.08, 0.05, size=1.0)
    stage.puff(t, "spark", *p.where(t), 1.0)
    stage.sound(t, "sparkle", 0.7, p)
    return t + 0.3


@verb("grow")
def grow(stage, p, t, to=1.6, **_):
    p.set(t, 0.25, size=float(to))
    stage.sound(t, "rise", 0.7, p)
    return t + 0.5


@verb("shrink")
def shrink(stage, p, t, to=0.45, **_):
    p.set(t, 0.25, size=float(to))
    stage.sound(t, "slide_down", 0.7, p)
    return t + 0.5


@verb("inflate")
def inflate(stage, p, t, to=1.7, **_):
    p.set(t, 0.25, fat=float(to))
    stage.sound(t, "boing", 0.7, p)
    return t + 0.5


@verb("sink")
def sink(stage, p, t, to=1.0, seconds=1.0, **_):
    p.set(t, float(seconds), lift=-float(to))
    p.set(t, 0.2, arms=120, outs=40)
    stage.sound(t, "slide_down", 0.6, p)
    stage.hole(t, p)
    return t + float(seconds)


@verb("float", "fly")
def float_up(stage, p, t, high=1.2, to=None, seconds=1.0, **_):
    p.set(t, float(seconds), lift=float(high))
    p.set(t, 0.2, outs=42, legL=8, legR=-10, knees=18)
    p.loop(t + float(seconds), t + 60, "lift", 0.07, 0.5)
    if to:
        x, y = _spot(stage, p, t, to)
        p.go(t, x, y, "slide_even", float(seconds))
        p.set(t, 0.2, lean=26)
    stage.sound(t, "rise", 0.5, p)
    return t + float(seconds)


@verb("land")
def land(stage, p, t, **_):
    p.loops = [(a, min(b, t) if d == "lift" else b, d, k, s, ph) for a, b, d, k, s, ph in p.loops]
    p.set(t, 0.15, lift=0, crouch=0.4)
    stage.sound(t + 0.12, "thud", 0.5, p)
    p.relax(t + 0.3)
    return t + 0.5


@verb("knock")
def knock(stage, p, t, times=3, **_):
    p.set(t - 0.12, 0.06, armR=98, elbowR=52)
    for i in range(int(times)):
        stage.sound(t + i * 0.18, "knock", 0.8, p)
    p.loop(t, t + int(times) * 0.18, "elbowR", 22, 5.5)
    p.relax(t + int(times) * 0.18 + 0.1, "arms")
    return t + int(times) * 0.18


@verb("repeat")
def repeat(stage, p, t, dial="armR", size=25, speed=2.5, hold=1.5, **_):
    """Any repeated motion: stirring, hammering, scrubbing."""
    p.set(t, 0.08, armR=62, elbowR=48)
    p.loop(t, t + float(hold), dial, float(size), float(speed))
    p.relax(t + float(hold), "arms")
    return t + float(hold)


@verb("freeze")
def freeze(stage, p, t, hold=2.0, **_):
    p.still.append((t, t + float(hold)))
    return t + float(hold)


@verb("relax")
def relax(stage, p, t, **_):
    p.relax(t)
    p.face(t, "calm")
    return t + 0.2
