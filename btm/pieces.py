"""Scenery and hand items, all built from simple shapes. Everything stands on the floor, centred, front toward -y.

A place lists them as text: "house at=-6,5 turn=20 color=#d9b48a high=5". Any model file in my_models works the same
way: "well at=-3,1 high=2.2" (your own file wins over a built-in piece with the same name).
"""
import math
import random

from . import Oops
from .build import (ball_mesh, box_mesh, empty, find_model, flat_mesh, paint, prism_mesh, round_mesh, stand_model,
                    thing, tiles)

PIECES = {}
WOOD, DARKWOOD, STONE, IRON = "#9a6a42", "#5b3d2a", "#8d8b90", "#2b2c33"
WARM = "#ffb04a"


class Kit:
    """Handy builder bound to one piece."""

    def __init__(self, root, o, rng):
        self.root, self.o, self.rng = root, o, rng

    def mat(self, c, **k):
        return paint(c, **k) if isinstance(c, str) else c

    def box(self, x, y, z, at, color, soft=0.02, tilt=(0, 0, 0), taper=1.0, **k):
        ob = thing("p", box_mesh(x, y, z, soft, taper), self.root, at, mat=self.mat(color, **k))
        ob.rotation_euler = [math.radians(v) for v in tilt]
        return ob

    def rod(self, r0, r1, z, at, color, sides=14, tilt=(0, 0, 0), **k):
        ob = thing("p", round_mesh(r0, r1, z, sides), self.root, at, mat=self.mat(color, **k))
        ob.rotation_euler = [math.radians(v) for v in tilt]
        return ob

    def ball(self, r, at, color, squash=1.0, detail=2, **k):
        ob = thing("p", ball_mesh(r, detail), self.root, at, mat=self.mat(color, **k))
        ob.scale = (1, 1, squash)
        return ob

    def roof(self, x, y, z, at, color, turn=0, **k):
        return thing("p", prism_mesh(x, y, z), self.root, at, turn, self.mat(color, **k))

    def lamp(self, at, power=60, color="#ffb866", size=0.12):
        import bpy
        from .build import rgb
        data = bpy.data.lights.new("lamp", "POINT")
        data.energy, data.color, data.shadow_soft_size = power, rgb(color), size
        ob = bpy.data.objects.new("lamp", data)
        bpy.context.scene.collection.objects.link(ob)
        ob.parent, ob.location = self.root, at
        return ob

    def words(self, text, at, size, color="#f4efe2", turn=0, glow=0.0):
        import bpy
        from . import home
        cu = bpy.data.curves.new("words", "FONT")
        cu.body, cu.size, cu.align_x, cu.align_y = text, size, "CENTER", "CENTER"
        cu.extrude = 0.008
        cu.font = bpy.data.fonts.load(home("assets", "fonts", "LilitaOne-Regular.ttf"), check_existing=True)
        ob = bpy.data.objects.new("words", cu)
        bpy.context.scene.collection.objects.link(ob)
        ob.parent, ob.location = self.root, at
        ob.rotation_euler = (math.pi / 2, 0, math.radians(turn))
        cu.materials.append(paint(color, 0.7, glow=glow))
        return ob


def piece(*names):
    def keep(fn):
        for n in names:
            PIECES[n] = fn
        return fn
    return keep


# ---- buildings -----------------------------------------------------------------------------------------------------
@piece("house")
def house(k, color="#d8c3a0", roof="#3f6f78", wide=4.6, deep=4.2, floors=1, lit=True, trim=DARKWOOD, door="#7a3b2e", **_):
    w, d, n = float(wide), float(deep), int(floors)
    h = 2.7 * n
    k.box(w, d, h, (0, 0, h / 2), color, 0.04, grain=0.12)
    k.box(w + .12, d + .12, 0.4, (0, 0, .2), STONE, 0.04, grain=.2)
    for x in (-1, 1):
        for y in (-1, 1):
            k.box(.2, .2, h, (x * w / 2, y * d / 2, h / 2), trim, .02)
    for f in range(1, n + 1):
        k.box(w + .16, d + .16, .18, (0, 0, 2.7 * f - .05), trim, .02)
    k.roof(w + .9, d + 1.0, 2.0, (0, 0, h), roof, grain=.2)
    k.roof(w + .06, d + .1, 1.86, (0, 0, h), color)
    k.box(w + 1.0, .16, .14, (0, 0, h + 1.99), trim)
    k.box(.6, .6, 1.5, (w * .28, .5, h + 1.5), STONE, .03, grain=.2)
    k.box(1.12, .14, 2.16, (0, -d / 2 - .02, 1.08), trim, .02)
    k.box(.94, .16, 2.0, (0, -d / 2 - .04, 1.0), door, .02)
    k.ball(.05, (.34, -d / 2 - .15, 1.0), "#e0b64a", metal=.6)
    k.box(1.5, .7, .14, (0, -d / 2 - .4, .07), STONE, .03)
    glow = dict(glow=3.2) if lit else {}
    pane = WARM if lit else "#8fc0d8"
    spots = [(x, f) for f in range(n) for x in ((-1, 1) if f == 0 else (-1, 0, 1) if w > 4 else (-1, 1))]
    for x, f in spots:
        cx, cz = x * w * .33, 1.55 + 2.7 * f
        k.box(.98, .12, 1.06, (cx, -d / 2 - .02, cz), trim, .015)
        k.box(.82, .13, .9, (cx, -d / 2 - .03, cz), pane, .01, rough=.3, **glow)
        k.box(.05, .15, .9, (cx, -d / 2 - .035, cz), trim, 0)
        k.box(.82, .15, .05, (cx, -d / 2 - .035, cz), trim, 0)
        k.box(1.0, .26, .16, (cx, -d / 2 - .16, cz - .6), trim, .02)
        for i in range(5):
            k.ball(.085, (cx - .38 + i * .19, -d / 2 - .19, cz - .47), k.rng.choice(["#d84f5f", "#f2c14e", "#7bb661"]), detail=1)
    for s in (-1, 1):
        for y in (-.8, .8):
            k.box(.12, .8, .9, (s * w / 2, y, 1.55), pane, .01, rough=.3, **glow)


@piece("tower")
def tower(k, color="#8f8794", roof="#5a4468", high=11, clock=True, **_):
    h = float(high)
    k.box(3.0, 3.0, h, (0, 0, h / 2), color, .05, taper=.9, grain=.2)
    k.box(3.2, 3.2, .3, (0, 0, h), STONE, .04)
    k.rod(2.3, 0, 3.4, (0, 0, h + 1.8), roof, 4, (0, 0, 45), grain=.2)
    if clock:
        k.rod(.95, .95, .1, (0, -1.42, h - 1.6), "#f3ead2", 28, (90, 0, 0), glow=.8)
        k.box(.09, .06, .62, (0, -1.5, h - 1.35), IRON, 0)
        k.box(.07, .06, .45, (.2, -1.5, h - 1.55), IRON, 0, (0, 70, 0))
    k.box(1.0, .1, 1.9, (0, -1.5, .95), DARKWOOD)


@piece("shop")
def shop(k, name="SHOP", color="#c9785a", awning="#e9e2d2", second="#c94b4b", **_):
    k.box(5, 4, 3.6, (0, 0, 1.8), color, .04, grain=.12)
    k.box(5.2, 4.2, .25, (0, 0, 3.65), DARKWOOD)
    k.box(2.6, .1, 1.5, (-.9, -2.02, 1.45), "#ffd890", 0, rough=.2, glow=1.4)
    k.box(2.8, .08, 1.7, (-.9, -2.0, 1.45), DARKWOOD)
    k.box(1.0, .12, 2.1, (1.6, -2.02, 1.05), DARKWOOD)
    for i in range(8):
        k.box(.62, 1.1, .06, (-2.2 + i * .63, -2.5, 2.55), awning if i % 2 else second, 0, (16, 0, 0))
    k.box(3.6, .12, .62, (0, -2.06, 3.15), DARKWOOD)
    k.words(str(name).replace("_", " "), (0, -2.14, 3.15), .46)


@piece("school")
def school(k, name="SCHOOL", color="#b9654d", **_):
    k.box(18, 6, 6, (0, 0, 3), tiles(color, "#d8c9b4", (.5, .22), True), .03)
    k.box(18.4, 6.4, .4, (0, 0, 6.1), "#e8e0d0")
    k.box(4.6, 7, 7.4, (0, 0, 3.7), "#e3d6be", .04, grain=.08)
    k.roof(5.4, 7.6, 1.6, (0, 0, 7.4), "#4b5a70", 90)
    k.words(str(name).replace("_", " "), (0, -3.56, 5.6), .8, "#3a4a63")
    for x in (-.7, .7):
        k.box(1.3, .1, 2.6, (x, -3.52, 1.3), "#3f6ea8")
        k.box(.9, .12, 1.1, (x, -3.54, 1.75), "#a8d4ea", 0, rough=.2)
    k.box(5, 2.2, .3, (0, -4.4, .15), "#c9c4bb")
    for x in (-7.5, -5.4, -3.3, 3.3, 5.4, 7.5):
        for z in (1.7, 4.4):
            k.box(1.5, .1, 1.7, (x, -3.02, z), "#f1ece0")
            k.box(1.3, .12, 1.5, (x, -3.03, z), "#86bcd8", 0, rough=.15)
            k.box(.07, .14, 1.5, (x, -3.04, z), "#f1ece0", 0)


@piece("building")
def building(k, color="#7d879c", wide=7, deep=6, high=14, lit=True, **_):
    w, d, h = float(wide), float(deep), float(high)
    k.box(w, d, h, (0, 0, h / 2), color, .03, grain=.1)
    k.box(w + .3, d + .3, .4, (0, 0, h), "#555b69")
    for z in range(int(h / 2.6)):
        for i in range(int(w / 1.7)):
            on = lit and k.rng.random() < .55
            k.box(1.0, .08, 1.35, (-w / 2 + 1.1 + i * 1.7, -d / 2 - .02, 1.7 + z * 2.6), "#ffcf7d" if on else "#51637e", 0,
                  rough=.2, glow=1.6 if on else 0)


# ---- nature --------------------------------------------------------------------------------------------------------
@piece("tree")
def tree(k, color="#5d9a4b", high=4.4, **_):
    h = float(high)
    k.rod(.2 * h / 4, .12 * h / 4, h * .5, (0, 0, h * .25), "#6d4a33", 9, grain=.2)
    for i in range(6):
        a = i * 2.4
        r = h * (.15 if i else 0)
        k.ball(h * (.24 if i else .30), (math.cos(a) * r, math.sin(a) * r, h * (.62 + .07 * (i % 3)) if i else h * .74),
               color, .88, 2, grain=.22)


@piece("pine")
def pine(k, color="#2f5d4a", high=6, snow=False, **_):
    h = float(high)
    k.rod(.16, .12, h * .25, (0, 0, h * .12), "#54392a", 8)
    for i in range(4):
        r = h * (.24 - i * .045)
        z = h * (.30 + i * .19)
        k.rod(r, r * .12, h * .30, (0, 0, z), color, 9, (0, 0, i * 20), grain=.25)
        if snow:
            k.rod(r * .62, r * .1, h * .19, (0, 0, z + h * .06), "#eef4fb", 9, (0, 0, i * 20))


@piece("dead_tree")
def dead_tree(k, color="#3d3236", high=5, **_):
    h = float(high)
    k.rod(.24, .1, h * .6, (0, 0, h * .3), color, 7, (0, 4, 0))
    for i in range(8):
        a = i * 137
        z = h * (.35 + .05 * i)
        s = h * (.34 - .02 * i)
        k.rod(.065, .012, s, (math.sin(math.radians(a)) * s * .33, -math.cos(math.radians(a)) * s * .33, z + s * .3), color, 6,
              (44, 0, a))


@piece("bush")
def bush(k, color="#4f8a47", **_):
    for i in range(4):
        k.ball(.42 - .05 * i, ((i - 1.5) * .36, .1 * (i % 2), .28), color, .85, 2, grain=.25)


@piece("flowers")
def flowers(k, **_):
    for i in range(9):
        x, y = k.rng.uniform(-.6, .6), k.rng.uniform(-.4, .4)
        k.rod(.015, .015, .3, (x, y, .15), "#4f8a47", 5)
        k.ball(.075, (x, y, .32), k.rng.choice(["#e4576b", "#f4cb4c", "#fdf6ec", "#9a6cd0"]), .7, 1)


@piece("grass")
def grass(k, color="#6faa4d", **_):
    for i in range(7):
        k.rod(.03, 0, k.rng.uniform(.18, .42), (k.rng.uniform(-.22, .22), k.rng.uniform(-.22, .22), .12), color, 4,
              (k.rng.uniform(-18, 18), k.rng.uniform(-18, 18), 0))


@piece("rock")
def rock(k, color="#83818a", size=1, **_):
    s = float(size)
    ob = k.ball(.5 * s, (0, 0, .2 * s), color, .7, 1, grain=.2)
    ob.rotation_euler = (k.rng.random(), k.rng.random(), k.rng.random() * 6)


@piece("mountain")
def mountain(k, color="#6c7f94", high=22, snow=True, **_):
    h = float(high)
    k.rod(h * .95, h * .04, h, (0, 0, h / 2 - .5), color, 7, (0, 0, k.rng.uniform(0, 90)), grain=.15)
    if snow:
        k.rod(h * .33, h * .03, h * .35, (0, 0, h * .83), "#f0f5fa", 7)


@piece("cloud")
def cloud(k, **_):
    for i in range(5):
        k.ball(1.6 - .2 * abs(i - 2), ((i - 2) * 1.5, 0, .3 * (i % 2)), "#ffffff", .6, 2, glow=.25)


# ---- street --------------------------------------------------------------------------------------------------------
@piece("lantern_post", "lamp_post")
def lantern_post(k, lit=True, color=WARM, power=110, **_):
    k.rod(.17, .12, .3, (0, 0, .15), IRON, 8)
    k.rod(.05, .045, 3.0, (0, 0, 1.6), IRON, 8)
    k.box(.7, .05, .05, (.3, 0, 3.0), IRON, .01)
    k.box(.05, .05, .4, (.2, 0, 2.86), IRON, .01, (0, 45, 0))
    k.rod(.02, .02, .2, (.6, 0, 2.9), IRON, 6)
    k.rod(.19, .06, .13, (.6, 0, 2.78), IRON, 6)
    k.rod(.13, .16, .34, (.6, 0, 2.55), color if lit else "#4a4f5c", 6, rough=.3, glow=9 if lit else 0)
    k.rod(.17, .17, .05, (.6, 0, 2.36), IRON, 6)
    if lit:
        k.lamp((.6, -.25, 2.3), float(power))


@piece("glow")
def glow(k, color="#ffb866", power=90, **_):
    """Only light, no shape. Put it where a model's lamp is: glow at=x,y,z"""
    k.lamp((0, 0, 0), float(power), color)


@piece("wall_lantern")
def wall_lantern(k, lit=True, z=2.0, **_):
    h = float(z)
    k.box(.05, .3, .05, (0, .12, h + .28), IRON, .01)
    k.rod(.13, .04, .1, (0, 0, h + .2), IRON, 6)
    k.rod(.09, .11, .26, (0, 0, h), WARM if lit else "#4a4f5c", 6, glow=9 if lit else 0)
    k.rod(.12, .12, .04, (0, 0, h - .15), IRON, 6)
    if lit:
        k.lamp((0, -.2, h - .05), 35)


@piece("bench")
def bench(k, color=WOOD, **_):
    for i in range(3):
        k.box(1.7, .14, .06, (0, -.17 + i * .17, .44), color)
    for i in range(2):
        k.box(1.7, .05, .14, (0, .27, .62 + i * .2), color)
    for x in (-.7, .7):
        k.box(.08, .5, .42, (x, 0, .21), IRON)
        k.box(.08, .06, .5, (x, .3, .62), IRON)


@piece("fence")
def fence(k, wide=4, color="#e8e2d4", **_):
    w = float(wide)
    n = int(w / .34)
    for i in range(n):
        k.box(.16, .05, .85, (-w / 2 + (i + .5) * w / n, 0, .45), color)
    for z in (.3, .68):
        k.box(w, .05, .09, (0, .04, z), color)


@piece("well")
def well(k, **_):
    k.rod(.95, .9, .8, (0, 0, .4), tiles("#8d8b90", "#55525c", (.4, .22), True), 18)
    k.rod(.72, .72, .02, (0, 0, .81), "#0b1016", 18)
    for x in (-.85, .85):
        k.box(.13, .13, 2.2, (x, 0, 1.1), DARKWOOD)
    k.roof(2.3, 1.7, .7, (0, 0, 2.1), "#7a4a3a", grain=.2)
    k.rod(.07, .07, 1.7, (0, 0, 1.75), WOOD, 8, (0, 90, 0))
    k.rod(.015, .015, .6, (0, 0, 1.45), "#d3bd92", 5)
    k.rod(.13, .17, .26, (0, 0, 1.1), WOOD, 10)


@piece("fountain")
def fountain(k, **_):
    k.rod(2.0, 1.95, .5, (0, 0, .25), "#b7b3b0", 24, grain=.1)
    k.rod(1.75, 1.75, .02, (0, 0, .51), "#4aa3c7", 24, rough=.08)
    k.rod(.25, .18, 1.3, (0, 0, .9), "#b7b3b0", 12)
    k.rod(.35, .85, .22, (0, 0, 1.55), "#b7b3b0", 18)
    k.ball(.32, (0, 0, 1.8), "#a8dff0", 1.3, glow=.4)


@piece("stall")
def stall(k, color="#c8504a", second="#f0e7d4", name="", **_):
    k.box(2.4, .9, .9, (0, 0, .45), WOOD, grain=.2)
    for x in (-1.15, 1.15):
        for y in (-.5, .5):
            k.box(.09, .09, 2.3, (x, y, 1.15), DARKWOOD)
    for i in range(7):
        k.box(.39, 1.7, .05, (-1.17 + i * .39, -.05, 2.35), color if i % 2 == 0 else second, 0, (12, 0, 0))
    for i in range(12):
        k.ball(.1, (-1 + (i % 6) * .4, -.2 + .3 * (i // 6), .98), k.rng.choice(["#d8443c", "#e8a33a", "#7fae45", "#8b4b8f"]), 1, 1)
    if name:
        k.box(1.5, .06, .36, (0, -.98, 2.16), DARKWOOD)
        k.words(str(name).replace("_", " "), (0, -1.03, 2.16), .24)


@piece("sign")
def sign(k, text="TOWN", color=WOOD, high=1.7, **_):
    t = str(text).replace("_", " ")
    w = max(1.2, .2 * len(t) + .4)
    k.box(.12, .12, float(high), (0, .05, float(high) / 2), DARKWOOD)
    k.box(w, .08, .62, (0, 0, float(high)), color, grain=.15)
    k.words(t, (0, -.06, float(high)), .34)


@piece("car")
def car(k, color="#d14b41", **_):
    k.box(4.0, 1.75, .62, (0, 0, .62), color, .14, rough=.3)
    k.box(2.2, 1.55, .6, (.15, 0, 1.18), "#22303f", .16, taper=.82, rough=.15)
    k.box(1.7, 1.35, .08, (.15, 0, 1.5), color, .03, rough=.3)
    for x in (-1.25, 1.25):
        for y in (-.82, .82):
            k.rod(.36, .36, .24, (x, y, .36), "#18181c", 18, (90, 0, 0))
            k.rod(.19, .19, .26, (x, y, .36), "#c9ccd2", 12, (90, 0, 0), metal=.6)
    for y in (-.6, .6):
        k.box(.06, .3, .16, (-2.0, y, .7), "#fff2c4", .02, glow=2)
        k.box(.06, .3, .16, (2.0, y, .7), "#d8322c", .02, glow=1)


@piece("bus")
def bus(k, color="#f2b632", **_):
    k.box(8.4, 2.3, 2.1, (0, 0, 1.55), color, .16, rough=.4)
    for i in range(7):
        k.box(.85, 2.34, .75, (-2.9 + i * 1.05, 0, 1.95), "#26343f", .03, rough=.12)
    k.box(8.45, 2.34, .1, (0, 0, 1.3), "#1f1f24", 0)
    for x in (-2.7, 2.7):
        for y in (-1.05, 1.05):
            k.rod(.46, .46, .28, (x, y, .46), "#18181c", 18, (90, 0, 0))
    k.words("SCHOOL BUS", (0, -1.2, 2.45), .3, "#1f1f24")


@piece("road")
def road(k, wide=40, deep=6, **_):
    w, d = float(wide), float(deep)
    k.box(w, d, .04, (0, 0, .0), "#4a4c55", 0, grain=.12)
    for i in range(int(w / 3)):
        k.box(1.5, .16, .012, (-w / 2 + 1.5 + i * 3, 0, .026), "#e9e4d4", 0)
    for y in (-1, 1):
        k.box(w, .3, .16, (0, y * (d / 2 + .1), .04), "#b7b4ad")


@piece("path")
def path(k, wide=3, deep=30, color="#b9a88c", **_):
    k.box(float(wide), float(deep), .03, (0, 0, .008), tiles(color, "#8a7a64", .8, True), 0)


@piece("hydrant")
def hydrant(k, color="#d3382f", **_):
    k.rod(.17, .15, .6, (0, 0, .3), color, 12)
    k.ball(.16, (0, 0, .62), color)
    k.rod(.07, .07, .5, (0, 0, .42), color, 8, (0, 90, 0))


@piece("bin")
def bin_(k, color="#55606e", **_):
    k.rod(.26, .31, .8, (0, 0, .4), color, 14)
    k.rod(.33, .28, .1, (0, 0, .84), IRON, 14)


@piece("barrel")
def barrel(k, **_):
    k.rod(.34, .34, .9, (0, 0, .45), WOOD, 14, grain=.2)
    for z in (.18, .45, .72):
        k.rod(.36, .36, .07, (0, 0, z), IRON, 14)


@piece("crate")
def crate(k, size=.8, **_):
    s = float(size)
    k.box(s, s, s, (0, 0, s / 2), WOOD, .02, grain=.2)
    for z in (.06, s - .06):
        k.box(s + .05, s + .05, .1, (0, 0, z), DARKWOOD)


@piece("grave")
def grave(k, text="RIP", **_):
    k.box(.8, .2, .8, (0, 0, .4), STONE, .03, grain=.2)
    k.rod(.4, .4, .2, (0, 0, .8), STONE, 20, (90, 0, 0), grain=.2)
    k.words(str(text).replace("_", " "), (0, -.12, .72), .2, "#3a3a42")
    k.box(.9, 1.7, .12, (0, -1.0, .04), "#4d3a2c", .05, grain=.3)


@piece("gate")
def gate(k, wide=4, **_):
    w = float(wide)
    for s in (-1, 1):
        k.box(.6, .6, 3, (s * (w / 2 + .3), 0, 1.5), STONE, .04, grain=.2)
        k.ball(.3, (s * (w / 2 + .3), 0, 3.2), STONE)
    for i in range(int(w / .3)):
        x = -w / 2 + .15 + i * .3
        k.rod(.03, .03, 2.4, (x, 0, 1.25), IRON, 6)
        k.rod(.05, 0, .18, (x, 0, 2.52), IRON, 6)
    for z in (.4, 2.1):
        k.box(w, .06, .08, (0, 0, z), IRON)


@piece("bunting", "flags")
def bunting(k, wide=8, z=4, **_):
    w = float(wide)
    for i in range(int(w / .5)):
        x = -w / 2 + .25 + i * .5
        drop = 4 * .7 * (x / w) ** 2
        ob = k.rod(.2, 0, .34, (x, 0, float(z) - .7 + drop), ["#e2574c", "#f3c64f", "#4f9fc6", "#79b45a"][i % 4], 3, (180, 0, 30))
        ob.scale = (1, .15, 1)
        k.box(.52, .02, .02, (x, 0, float(z) - .53 + drop), "#efe6d2", 0)


@piece("swings")
def swings(k, **_):
    for x in (-1.9, 1.9):
        for s in (-1, 1):
            k.rod(.06, .06, 2.9, (x, s * .55, 1.36), "#d14f45", 8, (s * 22, 0, 0))
    k.rod(.06, .06, 3.9, (0, 0, 2.68), "#d14f45", 8, (0, 90, 0))
    for x in (-.85, .85):
        k.box(.62, .3, .06, (x, 0, .52), "#2f6fb2")
        for s in (-1, 1):
            k.rod(.014, .014, 2.1, (x + s * .28, 0, 1.6), "#a9adb5", 5)


@piece("slide")
def slide(k, color="#f0b429", **_):
    k.box(1.1, 1.1, .1, (0, .9, 1.8), "#3f8ccf")
    for x in (-.5, .5):
        for y in (.4, 1.4):
            k.box(.1, .1, 2.6, (x, y, 1.3), "#d14f45")
    k.box(.85, 2.7, .06, (0, -.75, .95), color, .02, (39, 0, 0))
    for x in (-.45, .45):
        k.box(.07, 2.7, .24, (x, -.75, 1.05), color, .02, (39, 0, 0))
    for i in range(5):
        k.box(.8, .07, .07, (0, 1.5, .3 + i * .33), "#e8e2d4")


@piece("crystal")
def crystal(k, color="#7ad7f0", **_):
    for i in range(5):
        a = i * 72
        k.rod(.16, 0, 1.0 + .25 * (i % 3), (math.cos(a) * .25 * (i > 0), math.sin(a) * .25 * (i > 0), .5), color, 6,
              (0 if i == 0 else 16, 0, a * 57), rough=.1, glow=1.2)


@piece("pillar")
def pillar(k, high=5, color="#cfc6b6", **_):
    h = float(high)
    k.box(1.2, 1.2, .35, (0, 0, .17), color)
    k.rod(.45, .4, h - .7, (0, 0, h / 2), color, 12, grain=.12)
    k.box(1.2, 1.2, .35, (0, 0, h - .17), color)


@piece("torch_stand")
def torch_stand(k, **_):
    k.rod(.05, .07, 1.7, (0, 0, .85), DARKWOOD, 8)
    k.rod(.1, .17, .22, (0, 0, 1.75), IRON, 8)
    k.rod(.13, 0, .42, (0, 0, 2.05), "#ff9a2e", 7, glow=12)
    k.lamp((0, -.1, 2.2), 90, "#ff9a4a")


@piece("stands")
def stands(k, wide=10, color="#a89c8c", **_):
    for i in range(4):
        k.box(float(wide), 1.1, .7 * (i + 1), (0, i * 1.1, .35 * (i + 1)), color, .03, grain=.15)


# ---- indoors -------------------------------------------------------------------------------------------------------
@piece("table")
def table(k, wide=1.8, deep=.95, high=.74, color=WOOD, **_):
    w, d, h = float(wide), float(deep), float(high)
    k.box(w, d, .08, (0, 0, h - .04), color, .03, grain=.15)
    for x in (-1, 1):
        for y in (-1, 1):
            k.box(.09, .09, h - .08, (x * (w / 2 - .1), y * (d / 2 - .1), h / 2 - .04), color)


@piece("round_table")
def round_table(k, color=WOOD, **_):
    k.rod(.75, .75, .07, (0, 0, .72), color, 24, grain=.15)
    k.rod(.08, .08, .7, (0, 0, .35), DARKWOOD, 10)
    k.rod(.4, .3, .06, (0, 0, .03), DARKWOOD, 16)


@piece("chair")
def chair(k, color="#b0764a", **_):
    k.box(.5, .5, .07, (0, 0, .43), color)
    k.box(.5, .07, .55, (0, .23, .75), color)
    for x in (-.2, .2):
        for y in (-.2, .2):
            k.box(.06, .06, .42, (x, y, .21), color)


@piece("desk")
def desk(k, color="#c99a63", **_):
    k.box(1.0, .62, .06, (0, 0, .70), color, .02, grain=.1)
    k.box(.9, .5, .14, (0, .02, .6), "#7d8794")
    for x in (-.44, .44):
        k.box(.05, .5, .68, (x, 0, .34), "#5c6470")


@piece("bed")
def bed(k, color="#4f74b8", **_):
    k.box(1.3, 2.3, .3, (0, 0, .2), WOOD, .03, grain=.15)
    k.box(1.22, 2.2, .24, (0, 0, .42), "#f1ece2", .08)
    k.box(1.28, 1.5, .16, (0, -.38, .5), color, .07)
    k.box(.8, .45, .16, (0, .82, .6), "#ffffff", .07)
    k.box(1.4, .12, 1.15, (0, 1.17, .57), WOOD, .04, grain=.15)


@piece("sofa")
def sofa(k, color="#b8574d", **_):
    k.box(2.2, .85, .42, (0, 0, .24), color, .09)
    k.box(2.2, .28, .85, (0, .38, .5), color, .1)
    for x in (-1.05, 1.05):
        k.box(.26, .9, .62, (x, 0, .33), color, .09)


@piece("wardrobe")
def wardrobe(k, color=DARKWOOD, **_):
    k.box(1.5, .7, 2.2, (0, 0, 1.1), color, .03, grain=.15)
    for x in (-.37, .37):
        k.box(.68, .04, 1.9, (x, -.36, 1.1), WOOD, .02, grain=.15)
        k.ball(.035, (x * .25, -.4, 1.1), "#e0b64a")


@piece("shelf", "bookshelf")
def shelf(k, color=DARKWOOD, **_):
    k.box(1.6, .06, 2.2, (0, .17, 1.1), color)
    for x in (-.8, .8):
        k.box(.07, .4, 2.2, (x, 0, 1.1), color)
    for i in range(5):
        k.box(1.6, .4, .06, (0, 0, .1 + i * .52), color)
        x = -.7
        while i < 4 and x < .66:
            w, h = k.rng.uniform(.05, .1), k.rng.uniform(.28, .4)
            k.box(w, .26, h, (x, -.02, .13 + i * .52 + h / 2),
                  k.rng.choice(["#b5493f", "#3f6fa0", "#dfb24a", "#5a8a55", "#7a5296", "#e6ddc9"]), .008)
            x += w + .012


@piece("lockers")
def lockers(k, count=6, color="#3f7fae", **_):
    n = int(count)
    for i in range(n):
        x = (i - (n - 1) / 2) * .62
        k.box(.6, .5, 2.05, (x, 0, 1.03), color, .015, rough=.4)
        k.box(.52, .03, 1.92, (x, -.25, 1.03), color, .012, rough=.35)
        for j in range(3):
            k.box(.3, .02, .025, (x, -.275, 1.7 + j * .07), "#1d2f40", 0)
        k.box(.05, .05, .14, (x + .19, -.28, 1.05), "#c9ccd2", .01, metal=.7)


@piece("board", "blackboard")
def board(k, text="", wide=3.4, **_):
    w = float(wide)
    k.box(w, .07, 1.35, (0, 0, 1.65), WOOD)
    k.box(w - .16, .09, 1.2, (0, -.005, 1.65), "#24483c", 0, grain=.12)
    k.box(w, .16, .05, (0, -.06, .97), WOOD)
    if text:
        k.words(str(text).replace("_", " "), (0, -.06, 1.68), min(.36, (w - .5) / max(4, len(str(text))) * 1.7), "#eef2ea")


@piece("window")
def window(k, wide=1.5, high=1.4, z=1.65, sky="#a9d8f2", glow=1.5, **_):
    w, h, z = float(wide), float(high), float(z)
    k.box(w + .16, .08, h + .16, (0, 0, z), "#f3ede0")
    k.box(w, .1, h, (0, -.01, z), sky, 0, rough=.2, glow=float(glow))
    k.box(.06, .13, h, (0, -.01, z), "#f3ede0", 0)
    k.box(w, .13, .06, (0, -.01, z), "#f3ede0", 0)
    k.box(w + .3, .2, .06, (0, -.06, z - h / 2 - .1), "#f3ede0")


@piece("door")
def door(k, color="#8a5a3a", open=0, **_):
    k.box(1.2, .14, 2.3, (0, .02, 1.15), "#e9e1d0")
    if float(open):
        k.box(1.0, .16, 2.14, (0, 0, 1.07), "#120e14", 0)
        a = math.radians(float(open))
        k.box(1.0, .07, 2.12, (-.5 + .5 * math.cos(a), -.06 - .5 * math.sin(a), 1.06), color, .02, (0, 0, -float(open)), grain=.12)
    else:
        k.box(1.0, .16, 2.14, (0, 0, 1.07), color, .02, grain=.12)
        k.box(.7, .18, .7, (0, 0, 1.55), color)
        k.ball(.05, (.38, -.12, 1.02), "#e0b64a", metal=.6)


@piece("picture")
def picture_(k, color="#6fa7a0", z=1.7, **_):
    k.box(.9, .06, .7, (0, 0, float(z)), "#d9b45a")
    k.box(.76, .07, .56, (0, -.005, float(z)), color, 0, grain=.35)
    k.ball(.1, (.15, -.03, float(z) + .1), "#f6e6a4", 1, 1)


@piece("rug")
def rug(k, color="#a8443f", second="#e6cf9c", wide=3, deep=2, **_):
    w, d = float(wide), float(deep)
    k.box(w, d, .025, (0, 0, .012), color, .01, rough=1)
    k.box(w - .3, d - .3, .03, (0, 0, .012), second, .01, rough=1)
    k.box(w - .5, d - .5, .034, (0, 0, .012), color, .01, rough=1)


@piece("lamp", "bedside_lamp")
def lamp_(k, lit=True, **_):
    k.box(.45, .45, .5, (0, 0, .25), WOOD, .02)
    k.rod(.09, .06, .22, (0, 0, .61), "#d9b45a", 12)
    k.rod(.2, .13, .25, (0, 0, .84), "#ffe1a4" if lit else "#d8cbb0", 16, glow=3 if lit else 0)
    if lit:
        k.lamp((0, -.1, 1.1), 28)


@piece("ceiling_light")
def ceiling_light(k, z=3.0, power=90, **_):
    k.box(1.5, .3, .07, (0, 0, float(z)), "#fdfcf5", .02, glow=5)
    k.lamp((0, 0, float(z) - .3), float(power), "#fff3dd", .4)


@piece("counter")
def counter(k, wide=4, color="#d8d3c8", **_):
    k.box(float(wide), .8, .95, (0, 0, .475), color, .02)
    k.box(float(wide) + .1, .92, .07, (0, 0, .98), "#5b6470", .02, rough=.3)


@piece("fridge")
def fridge(k, color="#e8ecee", **_):
    k.box(.95, .8, 2.0, (0, 0, 1.0), color, .06, rough=.3)
    k.box(.97, .05, .02, (0, -.4, 1.3), "#8b949c", 0)
    for z in (.95, 1.55):
        k.box(.04, .06, .35, (-.36, -.43, z), "#8b949c")


@piece("tv")
def tv(k, on=True, **_):
    k.box(1.9, .45, .5, (0, 0, .25), DARKWOOD, .02)
    k.box(1.6, .08, .95, (0, 0, 1.03), "#15161b", .02)
    k.box(1.5, .09, .85, (0, -.005, 1.03), "#6fb8e8" if on else "#1d2027", 0, glow=2.2 if on else 0, rough=.2)


@piece("hospital_bed")
def hospital_bed(k, **_):
    k.box(1.0, 2.2, .1, (0, 0, .55), "#b9c4cc")
    k.box(.96, 2.1, .18, (0, 0, .67), "#ffffff", .06)
    k.box(1.0, 1.3, .1, (0, -.38, .75), "#7fc4c9", .04)
    k.box(.6, .4, .14, (0, .8, .82), "#ffffff", .05)
    for y in (-1.1, 1.1):
        k.box(1.0, .05, .7, (0, y, .8), "#b9c4cc", .02)
    for x in (-.42, .42):
        for y in (-.95, .95):
            k.rod(.03, .03, .5, (x, y, .25), "#8b949c", 6)


@piece("plant")
def plant(k, **_):
    k.rod(.16, .22, .36, (0, 0, .18), "#b8613f", 12)
    for i in range(9):
        k.rod(.05, 0, .75, (math.cos(i * .7) * .13, math.sin(i * .7) * .13, .68), "#4f8a47", 5,
              (20 * math.sin(i * .7), 20 * math.cos(i * .7), 0))


@piece("tree_xmas", "holiday_tree")
def tree_xmas(k, **_):
    pine(k, high=4, color="#2d6b48")
    for i in range(22):
        z = 1.0 + 2.6 * i / 22
        r = .92 * (1 - (z - .8) / 3.4)
        k.ball(.07, (math.cos(i * 2.1) * r, math.sin(i * 2.1) * r, z), ["#e2453c", "#f3c64f", "#4f9fc6"][i % 3], 1, 1, glow=2)
    k.ball(.16, (0, 0, 4.0), "#ffd95a", 1, 1, glow=5)


@piece("snowman")
def snowman(k, **_):
    for r, z in ((.55, .45), (.4, 1.2), (.29, 1.75)):
        k.ball(r, (0, 0, z), "#f6fafd")
    k.rod(.05, 0, .3, (0, -.36, 1.75), "#ee8a35", 7, (90, 0, 0))
    for x in (-.1, .1):
        k.ball(.04, (x, -.26, 1.85), "#16161a", 1, 1)


@piece("bird")
def bird(k, color="#8a93a6", **_):
    k.ball(.13, (0, 0, .16), color, .85)
    k.ball(.075, (0, -.12, .29), color)
    k.rod(.025, 0, .08, (0, -.21, .28), "#eda63a", 5, (90, 0, 0))
    k.box(.1, .16, .03, (0, .16, .18), color, .01, (20, 0, 0))


@piece("dog")
def dog(k, color="#b9804c", **_):
    k.box(.26, .55, .26, (0, 0, .38), color, .07)
    k.box(.27, .27, .25, (0, -.36, .58), color, .07)
    k.box(.15, .15, .12, (0, -.52, .53), "#f0dcc0", .04)
    k.ball(.03, (0, -.6, .57), "#16161a", 1, 1)
    for x in (-.11, .11):
        k.box(.07, .09, .17, (x, -.32, .71), DARKWOOD, .02)
        k.ball(.022, (x * .6, -.5, .63), "#16161a", 1, 1)
        for y in (-.19, .19):
            k.box(.09, .1, .28, (x * .8, y, .14), color, .03)
    k.box(.07, .24, .07, (0, .34, .55), color, .02, (45, 0, 0))


# ---- hand items (about right in a 1.7 m person's hand; the hand is at 0,0,0, the item points up) -------------------
ITEMS = {}


def item(*names):
    def keep(fn):
        for n in names:
            ITEMS[n] = fn
        return fn
    return keep


@item("candle")
def i_candle(k):
    k.rod(.12, .12, .025, (0, 0, .03), "#d9a441", 14, metal=.6)
    k.rod(.045, .045, .2, (0, 0, .14), "#f6eeda", 12)
    k.rod(.032, 0, .11, (0, 0, .3), "#ffb03a", 8, glow=14)
    k.lamp((0, -.05, .4), 14, "#ffb866", .04)


def _cake(k, lit):
    k.rod(.24, .24, .02, (0, -.16, 0), "#f3ead6", 24)
    k.rod(.2, .2, .14, (0, -.16, .08), "#f4b6c5", 24)
    k.rod(.205, .2, .04, (0, -.16, .16), "#fffaf0", 24)
    for i in range(8):
        k.ball(.03, (math.cos(i * .785) * .15, -.16 + math.sin(i * .785) * .15, .19), "#d8352f", 1, 1)
    k.rod(.018, .018, .16, (0, -.16, .25), "#6fb8e8", 8)
    if lit:
        k.rod(.026, 0, .1, (0, -.16, .38), "#ffb03a", 8, glow=14)
        k.lamp((0, -.2, .5), 8, "#ffb866", .04)


@item("cake")
def i_cake(k):
    """A birthday cake with one burning candle. `blow` puts it out."""
    _cake(k, True)


@item("cake_out")
def i_cake_out(k):
    _cake(k, False)


@item("match")
def i_match(k):
    k.rod(.01, .01, .2, (0, -.03, .1), WOOD, 5)
    k.rod(.024, 0, .09, (0, -.03, .24), "#ffb03a", 7, glow=14)
    k.lamp((0, -.1, .3), 14, "#ffb866", .04)


@item("lantern")
def i_lantern(k, lit=True):
    k.rod(.11, .11, .03, (0, 0, -.36), IRON, 6)
    k.rod(.085, .1, .2, (0, 0, -.24), WARM if lit else "#4a4f5c", 6, glow=9 if lit else 0)
    k.rod(.13, .03, .09, (0, 0, -.1), IRON, 6)
    k.rod(.012, .012, .12, (0, 0, -.02), IRON, 5)
    if lit:
        k.lamp((0, -.15, -.24), 22, "#ffb866", .05)


@item("dead_lantern")
def i_dead_lantern(k):
    i_lantern(k, False)


@item("phone")
def i_phone(k):
    k.box(.12, .02, .23, (0, -.03, .1), "#1a1b21", .01)
    k.box(.105, .022, .2, (0, -.032, .1), "#8fd0ff", 0, glow=1.5)


@item("camera")
def i_camera(k):
    k.box(.28, .12, .18, (0, -.05, .08), "#2a2b31", .02)
    k.rod(.065, .065, .1, (0, -.14, .08), "#4a4c55", 14, (90, 0, 0))


@item("book")
def i_book(k):
    k.box(.3, .06, .36, (0, -.06, .14), "#9a3b36", .012)
    k.box(.27, .062, .33, (.012, -.058, .14), "#f3ead6", 0)


@item("letter")
def i_letter(k):
    k.box(.3, .012, .2, (0, -.04, .12), "#f7efdc", 0)
    k.rod(.03, .03, .016, (0, -.05, .12), "#b5332e", 10, (90, 0, 0))


@item("paper")
def i_paper(k):
    k.box(.24, .006, .32, (0, -.04, .16), "#fbf8ef", 0)


@item("key")
def i_key(k):
    k.rod(.075, .075, .025, (0, 0, .2), "#e6b944", 14, (90, 0, 0), metal=.7)
    k.box(.03, .025, .24, (0, 0, .05), "#e6b944", 0, metal=.7)
    k.box(.08, .025, .03, (.04, 0, -.05), "#e6b944", 0, metal=.7)


@item("cup", "mug")
def i_cup(k):
    k.rod(.06, .07, .15, (0, -.02, .07), "#e9e2d2", 14)


@item("sandwich")
def i_sandwich(k):
    for z, c in ((0, "#d9a868"), (.035, "#7bb661"), (.055, "#d8544a"), (.09, "#d9a868")):
        k.box(.22, .16, .04, (0, -.05, z), c, .012)


@item("apple")
def i_apple(k):
    k.ball(.08, (0, -.03, .05), "#d8352f")
    k.rod(.008, .008, .06, (0, -.03, .14), DARKWOOD, 5)


@item("pizza")
def i_pizza(k):
    ob = k.rod(.2, .2, .03, (0, -.1, .02), "#e8b04a", 3)
    for x, y in ((0, -.05), (.05, -.15), (-.05, -.14)):
        k.rod(.03, .03, .04, (x, y, .025), "#c43c30", 8)


@item("cookie")
def i_cookie(k):
    k.rod(.1, .1, .03, (0, -.05, .05), "#c98d4b", 14, (90, 0, 0))


@item("sword")
def i_sword(k):
    k.box(.05, .05, .2, (0, 0, 0), DARKWOOD, .01)
    k.box(.26, .06, .05, (0, 0, .11), "#d9a441", .01, metal=.6)
    k.box(.085, .02, .85, (0, 0, .55), "#cfd8e2", .008, metal=.8, rough=.25)


@item("torch")
def i_torch(k):
    k.rod(.025, .035, .5, (0, 0, .1), DARKWOOD, 8)
    k.rod(.07, 0, .24, (0, 0, .45), "#ff9a2e", 7, glow=12)
    k.lamp((0, 0, .55), 40, "#ff9a4a", .06)


@item("flower")
def i_flower(k):
    k.rod(.012, .012, .34, (0, 0, .12), "#4f8a47", 5)
    for i in range(6):
        k.ball(.04, (math.cos(i * 1.05) * .055, 0, .31 + math.sin(i * 1.05) * .055), "#e4576b", 1, 1)
    k.ball(.035, (0, -.02, .31), "#f4cb4c", 1, 1)


@item("gift")
def i_gift(k):
    k.box(.3, .3, .26, (0, -.14, .06), "#c93f45", .01)
    k.box(.06, .31, .27, (0, -.14, .06), "#f3d777", 0)
    k.box(.31, .06, .27, (0, -.14, .06), "#f3d777", 0)


@item("coin")
def i_coin(k):
    k.rod(.08, .08, .02, (0, -.03, .1), "#f0bd3a", 18, (90, 0, 0), metal=.7, glow=.3)


@item("map")
def i_map(k):
    k.box(.5, .01, .36, (0, -.08, .12), "#e6d2a0", 0, grain=.3)


@item("ball")
def i_ball(k):
    k.ball(.13, (0, -.05, .1), "#e2574c")


@item("hammer")
def i_hammer(k):
    k.rod(.025, .025, .45, (0, 0, .12), WOOD, 8)
    k.box(.24, .1, .1, (0, 0, .36), "#6b717c", .015, metal=.6)


@item("bag")
def i_bag(k):
    k.box(.36, .18, .32, (0, 0, -.24), "#8a5a3a", .05)
    k.box(.2, .03, .12, (0, 0, -.04), "#5b3d2a", .01)


@item("umbrella")
def i_umbrella(k):
    k.rod(.014, .014, 1.0, (0, 0, .42), IRON, 6)
    k.rod(.62, .02, .3, (0, 0, .95), "#c93f45", 8)


@item("pencil")
def i_pencil(k):
    k.rod(.015, .015, .22, (0, -.03, .06), "#f0b429", 6)


@item("remote", "controller")
def i_controller(k):
    k.box(.3, .1, .14, (0, -.08, .06), "#2a2b31", .04)
    for x, c in ((-.08, "#e2574c"), (.08, "#4f9fc6")):
        k.ball(.025, (x, -.14, .08), c, 1, 1)


@item("bike")
def i_bike(k):
    for y in (-.55, .5):
        k.rod(.34, .34, .05, (0, y, .34), "#1b1b20", 20, (0, 90, 0))
        k.rod(.27, .27, .06, (0, y, .34), "#c9ccd2", 20, (0, 90, 0))
    k.box(.05, .8, .05, (0, -.05, .62), "#d14b41", .01, (-8, 0, 0))
    k.box(.05, .05, .6, (0, -.48, .62), "#d14b41", .01, (-12, 0, 0))
    k.box(.05, .05, .42, (0, .22, .52), "#d14b41", .01)
    k.box(.5, .05, .05, (0, -.42, .95), "#1b1b20", .015)
    k.box(.18, .3, .07, (0, .22, .76), "#1b1b20", .03)


@item("skateboard")
def i_skateboard(k):
    k.box(.26, .95, .04, (0, 0, .13), "#3f8ccf", .02)
    for y in (-.32, .32):
        k.rod(.05, .05, .3, (0, y, .05), "#f0ece0", 10, (0, 90, 0))


def put(kind, options, seed=0, parent=None):
    """Build one thing of a place. Returns its root object."""
    at = [float(v) for v in str(options.get("at", "0,0")).split(",")]
    at += [0.0] * (3 - len(at))
    turn = float(options.get("turn", 0))
    if find_model(kind):
        return stand_model(kind, at, turn, float(options["high"]) if "high" in options else None, parent)[0]
    if kind not in PIECES:
        import difflib
        near = difflib.get_close_matches(kind, PIECES, 3)
        raise Oops(f'I don\'t have a piece called "{kind}", and there is no such file in my_models.' +
                   (f' Did you mean {" or ".join(near)}?' if near else ""))
    root = empty(kind, parent, at)
    root.rotation_euler = (0, 0, math.radians(turn))
    opts = {a: b for a, b in options.items() if a not in ("at", "turn", "big")}
    PIECES[kind](Kit(root, options, random.Random(seed)), **opts)
    if "big" in options:
        root.scale = (float(options["big"]),) * 3
    return root


def in_hand(kind, parent):
    root = empty("item." + kind, parent)
    if find_model(kind):
        stand_model(kind, (0, 0, -.05), 0, .35, root)
    elif kind in ITEMS:
        ITEMS[kind](Kit(root, {}, random.Random(1)))
    else:
        raise Oops(f'I don\'t have an item called "{kind}". Items: {", ".join(sorted(ITEMS))}. '
                   "Or put a model file with that name in my_models.")
    return root
