"""The people: classic blocky bodies with square limbs, elbows and knees, clothes painted on like Roblox clothing, and hair
from Roblox (when it was downloaded) or built from shapes."""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import home
from .cloth import area, dressed
from .build import (ball_mesh, box_mesh, drape, empty, flat_mesh, paint, rgb, ring_mesh, round_mesh, stand_model, sticker, thing)
from .faces import picture

# Sizes in metres for a 1.7 m person
UNIT = 0.356                                                     # one Roblox stud
LEG = TORSO = 2 * UNIT
ARM_X, LEG_X = 1.5 * UNIT, 0.5 * UNIT
SKULL = 1.2 * UNIT                                               # the head is a round block, as wide as it is high
HEAD = (0.56, 0.50, 0.48)                                        # our own hats and hair are drawn for this size, then fitted
SCALE = 0.88


def head_mesh(size):
    """The classic round block."""
    if size not in _heads or _heads[size] not in bpy.data.meshes:
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=40, radius1=size / 2, radius2=size / 2, depth=size)
        rim = [e for e in bm.edges if abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-6]
        bmesh.ops.bevel(bm, geom=rim, offset=size * .17, segments=6, profile=.5, affect="EDGES")
        me = bpy.data.meshes.new("head")
        bm.to_mesh(me)
        bm.free()
        for p in me.polygons:
            p.use_smooth = True
        me.materials.append(None)
        _heads[size] = me.name
    return bpy.data.meshes[_heads[size]]


_heads = {}


def wrap(ob, part, z0=0.0, z1=1.0):
    """Lay the clothing-picture coordinates over a box. z0..z1 = which slice of the limb this box is."""
    me = ob.data = ob.data.copy()
    layer = me.uv_layers.new(name="cloth")
    xs, ys, zs = zip(*[v.co for v in me.vertices])
    lo, hi = (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))
    for poly in me.polygons:
        nx, ny, nz = poly.normal
        # The body looks toward -y; its own left hand is at +x.
        side = ("front" if ny < 0 else "back") if abs(ny) >= max(abs(nx), abs(nz)) else \
            ("left" if nx > 0 else "right") if abs(nx) >= abs(nz) else ("up" if nz > 0 else "down")
        inner = 0 if side == "down" and z0 > .1 else 1 if side == "up" and z1 < .9 else None      # cut ends: knees and elbows
        if inner is not None:
            side, z = "front", inner
        r = area(part, side)
        for li in poly.loop_indices:
            c = me.vertices[me.loops[li].vertex_index].co
            u, v, w = [(c[i] - lo[i]) / max(1e-6, hi[i] - lo[i]) for i in range(3)]
            w = w if inner is None else z
            a = {"front": u, "back": 1 - u, "left": v, "right": 1 - v, "up": u, "down": u}[side]
            b = z0 + (z1 - z0) * w if side not in ("up", "down") else (v if side == "up" else 1 - v)
            layer.data[li].uv = ((r[0] + 1 + a * (r[2] - 2)) / 585, 1 - (r[1] + 1 + (1 - b) * (r[3] - 2)) / 559)


def hinge(ob, part, at):
    """The round piece inside an elbow or knee gets the colours of the clothing at that height."""
    me = ob.data = ob.data.copy()
    layer = me.uv_layers.new(name="cloth")
    r = area(part, "front")
    for loop in me.loops:
        a = .5 - me.vertices[loop.vertex_index].co.z / UNIT * .96
        layer.data[loop.index].uv = ((r[0] + 1 + a * (r[2] - 2)) / 585, 1 - (r[1] + 1 + (1 - at) * (r[3] - 2)) / 559)


class Body:
    """Blender objects for one look. `pose` moves them."""

    def __init__(self, look, tag):
        self.look, self.tag = look, tag
        self.k = look.get("height", 1.6) / 1.78 * SCALE
        self.leg, self.tall, self.arm_x, self.leg_x = LEG, TORSO, ARM_X, LEG_X
        self.root = empty(tag)
        self.hips = empty(tag + ".hips", self.root)
        self.chest = empty(tag + ".chest", self.hips)
        self.neck = empty(tag + ".neck", self.chest, (0, 0, self.tall))
        self.crown = empty(tag + ".crown", self.neck, (0, 0, -.036))    # holds our own hats and hair
        self.crown.scale = [SKULL * 1.03 / v for v in HEAD]
        self.vest = empty(tag + ".vest", self.chest)             # the same for things worn on the chest
        self.vest.scale = (TORSO / .60, UNIT / .33, TORSO / .62)
        self.joints, self.hand, self.held = {}, {}, {}
        self.parts = [self.root]
        if look.get("model"):
            self._from_model()
        else:
            self._from_look()
        self.face_ob = getattr(self, "face_ob", None)
        self.mood = None
        for s in "LR":
            self.hand[s] = empty(f"{tag}.hand{s}", self.joints["fore" + s], (0, -0.02, -0.30))
        self.ride = empty(tag + ".ride", self.root)

    # ---- limbs shared by both kinds of body
    def _joints(self):
        for s, x in (("L", 1), ("R", -1)):
            a = self.joints["arm" + s] = empty(f"{self.tag}.arm{s}", self.chest, (self.arm_x * x, 0, self.tall - 0.10))
            self.joints["fore" + s] = empty(f"{self.tag}.fore{s}", a, (0, 0, -0.28))
            g = self.joints["leg" + s] = empty(f"{self.tag}.leg{s}", self.hips, (self.leg_x * x, 0, 0))
            self.joints["shin" + s] = empty(f"{self.tag}.shin{s}", g, (0, 0, -self.leg / 2))

    def _from_look(self):
        L = self.look
        self._joints()
        J, T, soft = self.joints, self.tag, .014
        skin = paint(L.get("skin", "#e9b48c"), 0.6)
        top, legs = (sticker(p, L.get("skin", "#e9b48c"), uv="cloth") for p in dressed(L))
        self.torso = torso = thing(T + ".torso", box_mesh(TORSO, UNIT, TORSO, soft), self.chest, (0, 0, TORSO / 2), mat=top)
        wrap(torso, "chest")
        for s in "LR":
            for name, joint, high, z, a, b, mat in (("up", "arm", .394, -.097, .447, 1, top), ("lo", "fore", .346, -.159, 0, .486, top),
                                                    ("th", "leg", .370, -.185, .480, 1, legs), ("sh", "shin", .370, -.171, 0, .520, legs)):
                wide = UNIT - (.004 if name in ("lo", "sh") else 0)
                ob = thing(f"{T}.{name}{s}", box_mesh(wide, wide, high, soft), J[joint + s], (0, 0, z), mat=mat)
                wrap(ob, s, a, b)
            for name, joint, at, mat in (("elbow", "fore", .467, top), ("knee", "shin", .5, legs)):      # closes the gap when it bends
                ob = thing(f"{T}.{name}{s}", round_mesh(UNIT / 2 - .003, UNIT / 2 - .003, UNIT - .008, 40), J[joint + s], mat=mat)
                ob.rotation_euler.y = math.pi / 2
                hinge(ob, s, at)
        if L.get("print_picture"):                             # a logo or T-shirt picture on the chest
            ob = thing(T + ".logo", drape(torso.data, TORSO * .98, TORSO * .98, (0, 0)), self.chest, (0, -0.002, TORSO / 2),
                       mat=sticker(home(L["print_picture"])))
            ob.visible_shadow = False
        self._head(skin)
        self._extras()

    def _head(self, skin):
        mesh = head_mesh(SKULL)
        at = (0, 0, UNIT / 2)
        self.head = thing(self.tag + ".head", mesh, self.neck, at, mat=skin)
        self.face_ob = thing(self.tag + ".face", drape(mesh, SKULL * .96, SKULL * .96, (0, 0)), self.neck, at,
                             mat=sticker(picture(self.look, "calm")))
        self.face_ob.visible_shadow = False
        hair = self.look.get("hair") or {}
        if hair.get("style", "short") != "bald":
            self._hair(hair.get("style", "short"), hair.get("color", "#4a2f22"))

    def _under_hat(self):
        for e in self.look.get("extras", []):
            if isinstance(e, dict):
                if e.get("kind") == "hat":
                    return "bare"
            elif e.split(":")[0] in ("cap", "beanie", "tophat", "chefhat", "crown"):
                return True
        return False

    def _hair(self, style, color):
        x, y, z = HEAD
        m = paint(color, 0.55)
        top = z + 0.01
        if self._under_hat():                                  # only what shows below a hat
            style = "under" if self._under_hat() == "bare" else {"strips": "fringe", "spiky": "short", "curly": "fringe", "mohawk": "fringe", "bun": "bob"}.get(style, style)
        N = self.crown

        def b(sx, sy, sz, px, py, pz, soft=0.05, turn=(0, 0, 0), mat=m):
            ob = thing(self.tag + ".hair", box_mesh(sx, sy, sz, soft * .45), N, (px, py, pz), mat=mat)
            ob.rotation_euler = [math.radians(v) for v in turn]
            return ob

        def cap(down=0.30, puff=0.05):
            b(x + puff, y + puff - .02, 0.17, 0, 0.015, top - 0.03, 0.075)
            b(x + puff, 0.16, down + .1, 0, y / 2 - 0.05, top - down / 2 - .02, 0.06)
            for s in (-1, 1):
                b(0.09, y * 0.62, down, s * (x / 2 - .005), 0.09, top - down / 2 - .01, 0.04)

        if style == "strips":                                  # wavy strips lying over the head
            cap(0.22, 0.02)
            shade = paint("#" + "".join(f"{min(255, int(int(color.lstrip('#')[i:i+2], 16) * 1.35)):02x}" for i in (0, 2, 4)), 0.5)
            for i in range(5):
                px = (i - 2) * 0.118
                b(0.105, y + 0.12, 0.10, px, -0.01, top + 0.055 - 0.014 * (i - 2) ** 2, 0.045, (0, 0, (i - 2) * 3),
                  m if i % 2 == 0 else shade)
                b(0.10, 0.09, 0.15 + 0.05 * ((i * 2) % 3), px, -y / 2 - 0.025, top - 0.045, 0.04, (-10, (i - 2) * 5, 0),
                  m if i % 2 == 0 else shade)
        elif style == "under":
            cap(0.24, 0.0)
        elif style == "fringe":
            cap(0.24, 0.0)
            for i in range(5):
                b(0.115, 0.08, 0.14 + 0.04 * ((i * 2) % 3), (i - 2) * 0.112, -y / 2 - .01, top - 0.09, 0.04, (0, (i - 2) * 4, 0))
        elif style == "short":
            cap(0.2)
            for i in range(4):
                b(0.17, 0.12, 0.13, (i - 1.5) * 0.14, -y / 2 + .01, top - 0.02, 0.05, (-14, 0, 12 - 8 * i))
        elif style == "spiky":
            cap(0.18, 0.03)
            for i in range(11):
                a = i * 2.4
                r = 0.06 + 0.018 * i
                ob = thing(self.tag + ".hair", round_mesh(0.085, 0.0, 0.26, 7), N,
                           (math.cos(a) * r, math.sin(a) * r * .8, top + 0.09), mat=m)
                ob.rotation_euler = (-math.sin(a) * r * 2.6 - .25, math.cos(a) * r * 2.6, 0)
        elif style in ("bob", "long", "ponytail", "pigtails", "bun"):
            cap({"bob": 0.42, "long": 0.46}.get(style, 0.24))
            b(x * 0.72, 0.10, 0.15, -0.07, -y / 2 - .005, top - 0.05, 0.045, (-6, 9, 0))
            b(x * 0.4, 0.10, 0.12, 0.17, -y / 2 - .002, top - 0.045, 0.045, (-6, -16, 0))
            if style == "long":
                b(x + .02, 0.15, 0.62, 0, y / 2 + .02, top - 0.44, 0.06)
            if style == "ponytail":
                b(0.17, 0.17, 0.48, 0, y / 2 + 0.13, top - 0.28, 0.07, (14, 0, 0))
            if style == "pigtails":
                for s in (-1, 1):
                    b(0.15, 0.15, 0.40, s * (x / 2 + .1), 0.06, top - 0.32, 0.065, (0, -s * 14, 0))
            if style == "bun":
                thing(self.tag + ".hair", ball_mesh(0.15), N, (0, 0.08, top + 0.14), mat=m)
        elif style == "curly":
            cap(0.18, 0.02)
            for i in range(26):
                a, r = i * 2.4, 0.055 * math.sqrt(i)
                px, py = math.cos(a) * r * 1.1, math.sin(a) * r
                thing(self.tag + ".hair", ball_mesh(0.10), N, (px, py + .02, top + .055 - r * r * .8), mat=m)
            for i in range(7):
                thing(self.tag + ".hair", ball_mesh(0.095), N, ((i - 3) * .1, y / 2, top - .18 - .05 * (i % 2)), mat=m)
        elif style == "mohawk":
            for i in range(6):
                b(0.11, 0.13, 0.30 - .02 * abs(i - 2), 0, -0.2 + i * 0.09, top + 0.08 - .012 * i * i * .5, 0.04, (-20 + i * 10, 0, 0))

    def _extras(self):
        x, y, z = HEAD
        N, C, top = self.crown, self.vest, z + 0.01
        for e in self.look.get("extras", []):
            if isinstance(e, dict) and "roblox" in e:
                from .roblox import wear
                wear(self, e["roblox"], e.get("color"))
                continue
            kind, color = (e.split(":") + ["#22222a"])[:2] if isinstance(e, str) else (e["kind"], e.get("color", "#22222a"))
            m = paint(color, 0.6)

            def b(sx, sy, sz, px, py, pz, soft=0.03, parent=N, mat=m, tilt=0):
                ob = thing(self.tag + "." + kind, box_mesh(sx, sy, sz, soft), parent, (px, py, pz), mat=mat)
                ob.rotation_euler.x = math.radians(tilt)
                return ob

            def r(r0, r1, h, px, py, pz, parent=N, mat=m, sides=20):
                return thing(self.tag + "." + kind, round_mesh(r0, r1, h, sides), parent, (px, py, pz), mat=mat)
            if kind == "mask":
                b(x + .025, y + .03, 0.19, 0, 0, 0.115, 0.075)
            elif kind == "glasses":
                for s in (-1, 1):
                    ob = thing(self.tag + ".glasses", ring_mesh(0.104, 0.016), N, (s * 0.125, -y / 2 - .03, 0.265), mat=m)
                    ob.rotation_euler.x = math.pi / 2
                b(0.06, 0.02, 0.02, 0, -y / 2 - .03, 0.285, 0.005)
            elif kind == "headset":
                b(x + .16, 0.08, 0.07, 0, 0, top + .10, 0.03)
                for s in (-1, 1):
                    b(0.06, 0.08, 0.36, s * (x / 2 + .06), 0, top - .05, 0.025)
                    b(0.11, 0.21, 0.23, s * (x / 2 + .085), 0, 0.23, 0.045)
            elif kind == "cap":
                b(x + .11, y + .10, 0.25, 0, 0, top + .02, 0.11)
                b(x * .9, 0.30, 0.045, 0, -y / 2 - .15, top - .06, 0.02)
            elif kind == "beanie":
                b(x + .06, y + .06, 0.27, 0, 0, top + .02, 0.12)
                b(x + .08, y + .08, 0.10, 0, 0, top - .09, 0.04)
            elif kind == "tophat":
                r(0.37, 0.37, 0.035, 0, 0, top + .03)
                r(0.24, 0.26, 0.36, 0, 0, top + .22)
                r(0.255, 0.255, 0.07, 0, 0, top + .09, mat=paint("#b3343c", .7))
            elif kind == "crown":
                gold = paint("#f0bd3a", 0.3, metal=0.7)
                r(0.27, 0.29, 0.12, 0, 0, top + .04, mat=gold)
                for i in range(7):
                    a = i * math.tau / 7
                    r(0.06, 0.0, 0.14, math.cos(a) * .25, math.sin(a) * .25, top + .16, mat=gold, sides=6)
            elif kind == "chefhat":
                w = paint("#f7f5f0", .9)
                r(0.24, 0.26, 0.20, 0, 0, top + .08, mat=w)
                b(0.62, 0.58, 0.24, 0, 0, top + .27, 0.11, mat=w)
            elif kind == "hood":
                b(x + .10, y + .02, 0.20, 0, .06, top - .01, 0.09)
                b(x + .10, 0.16, z + .05, 0, y / 2 - .01, z / 2 + .02, 0.07)
                for s in (-1, 1):
                    b(0.08, y * .86, z, s * (x / 2 + .012), 0.03, z / 2 + .02, 0.035)
            elif kind == "scarf":
                b(0.52, 0.44, 0.13, 0, 0, -.005, 0.06)
                b(0.13, 0.05, 0.34, 0.13, -.215, -.19, 0.02)
            elif kind == "backpack":
                b(0.46, 0.22, 0.46, 0, .27, .33, 0.07, C)
                b(0.30, 0.08, 0.20, 0, .40, .24, 0.04, C)
                for s in (-1, 1):
                    b(0.07, 0.03, 0.44, s * .19, -.172, .38, 0.012, C)
            elif kind == "beard":
                b(x * .82, .10, .17, 0, -y / 2 + .01, .06, .045)
                b(x * .5, .06, .05, 0, -y / 2 - .035, .165, .02)
            elif kind == "bow":
                for s in (-1, 1):
                    b(.15, .07, .13, s * .09, -.02, top + .1, .03).rotation_euler.y = s * .4
                b(.06, .08, .07, 0, -.02, top + .1, .025)
            elif kind == "horns":
                for s in (-1, 1):
                    r(0.07, 0.0, 0.26, s * .2, -.04, top + .1).rotation_euler.y = s * .35
            elif kind == "cape":
                b(.74, .05, .98, 0, .23, .10, .02, C, tilt=8)
            elif kind == "ears":
                for s in (-1, 1):
                    r(0.10, 0.0, 0.20, s * .18, 0, top + .08, sides=4)
            elif kind == "medal":
                b(.10, .02, .22, 0, -.178, .46, .004, C, paint("#c33b43", .7))
                r(.08, .08, .03, 0, -.19, .32, C, paint("#f0bd3a", .3, metal=.7)).rotation_euler.x = math.pi / 2
            elif kind.endswith((".glb", ".obj")):              # own hat or a fetched Roblox item
                opt = e if isinstance(e, dict) else {}
                where = {"head": self.neck, "chest": self.chest}[opt.get("on", "head")]
                ob, _ = stand_model(kind, opt.get("at", (0, 0, top - .05)), opt.get("turn", 0), opt.get("high"), where)
                if opt.get("keep_size"):
                    ob.scale = (opt["keep_size"],) * 3

    # ---- somebody's own 3D character (one file with separate parts)
    def _from_model(self):
        from .avatar import split_model
        self._joints()
        self.torso = self.head = None
        base = {"head": (self.neck, (0, 0, self.leg + self.tall)), "torso": (self.chest, (0, 0, self.leg))}
        for s, x in (("L", 1), ("R", -1)):
            base["arm" + s] = (self.joints["arm" + s], (self.arm_x * x, 0, self.leg + self.tall - .10))
            base["fore" + s] = (self.joints["fore" + s], (self.arm_x * x, 0, self.leg + self.tall - .38))
            base["leg" + s] = (self.joints["leg" + s], (self.leg_x * x, 0, self.leg))
            base["shin" + s] = (self.joints["shin" + s], (self.leg_x * x, 0, self.leg / 2))
        for slot, mesh in split_model(self.look):
            parent, at = base[slot]
            ob = thing(f"{self.tag}.{slot}", mesh, parent, [-v for v in at])
            if slot == "torso":
                self.torso = None
        if self.look.get("face_box"):                          # draw our moods in front of the model's own head
            x, z, w, y = self.look["face_box"]
            self.face_ob = thing(self.tag + ".face", flat_mesh(w, w), self.neck, (x, y, z), mat=sticker(picture(self.look, "calm")))
        self._extras()

    # ---- moving --------------------------------------------------------------------------------------------------
    def show(self, on):
        for ob in [self.root, *self.root.children_recursive]:
            ob.hide_render = ob.hide_viewport = not on

    def pose(self, p, mood):
        D = math.radians
        size = self.k * max(0.05, p["size"])
        self.root.scale = (size,) * 3
        self.root.location = (p["x"], p["y"], p["lift"] + p["bob"] * self.k)
        self.root.rotation_euler = (0, 0, D(p["facing"]))
        self.hips.location = (0, 0, self.leg * max(0.0, p["hip"] - p["drop"]))
        self.hips.rotation_euler = (D(p["tip"]), D(p["roll"]), 0)
        self.chest.rotation_euler = (D(p["lean"]), D(p["side"]), D(p["twist"]))
        self.neck.rotation_euler = (D(p["nod"] - p["lean"] * 0.35), D(p["tilt"]), D(p["look"]))
        for s, x in (("L", 1), ("R", -1)):
            swing = Matrix.Rotation(D(-p["arm" + s]), 4, "X") @ Matrix.Rotation(D(-p["out" + s]) * x, 4, "Y") @ \
                Matrix.Rotation(D(-p["turn" + s]) * x, 4, "Z")
            j = self.joints["arm" + s]
            j.rotation_euler = swing.to_euler()
            self.joints["fore" + s].rotation_euler = (D(-max(0, p["elbow" + s])), 0, 0)
            self.joints["leg" + s].rotation_euler = (D(-p["leg" + s]), D(-p["split" + s]) * x, 0)
            self.joints["shin" + s].rotation_euler = (D(max(0, p["knee" + s])), 0, 0)
        if self.torso:
            self.torso.scale = (p["fat"], p["fat"], 1)
        if mood != self.mood and self.face_ob:
            self.mood = mood
            self.face_ob.material_slots[0].material.node_tree.nodes["picture"].image = \
                bpy.data.images.load(picture(self.look, mood), check_existing=True)
