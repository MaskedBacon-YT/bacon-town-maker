"""Use your own 3D character. Best: export your Roblox avatar from Roblox Studio (right-click it, Export Selection,
.obj) and run:  python bacon.py person me --model my_models/me.obj
Every separate piece of the file is sorted by where it sits: head, chest, arms, legs. Arms and legs are cut in the
middle, so elbows and knees can bend. A figure made of only one piece moves like a toy: it hops, leans and falls."""
import math

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import Oops
from .build import find_model, haze_on

TALL = 1.78
_done = {}


def load(path):
    before = set(bpy.data.objects)
    low = path.lower()
    if low.endswith(".obj"):
        bpy.ops.wm.obj_import(filepath=path, use_split_groups=True, use_split_objects=True)
    elif low.endswith(".fbx"):
        bpy.ops.import_scene.fbx(filepath=path)
    else:
        bpy.ops.import_scene.gltf(filepath=path)
    bpy.context.view_layer.update()
    new = [o for o in bpy.data.objects if o not in before]
    out = []
    for o in new:
        if o.type == "MESH" and len(o.data.vertices):
            me = o.data.copy()
            me.transform(o.matrix_world)
            for m in me.materials:
                if m:
                    haze_on(m)
            out.append((o.name, me))
    for o in new:
        bpy.data.objects.remove(o)
    return out


def bounds(me):
    xs, ys, zs = zip(*[v.co for v in me.vertices])
    return Vector((min(xs), min(ys), min(zs))), Vector((max(xs), max(ys), max(zs)))


def cut(me, z, keep_top):
    out = me.copy()
    bm = bmesh.new()
    bm.from_mesh(out)
    made = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=(0, 0, z), plane_no=(0, 0, 1),
                           clear_inner=keep_top, clear_outer=not keep_top)
    edges = [e for e in made["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
    if edges:                                                   # close the end, and make it a touch thinner than the other
        bmesh.ops.holes_fill(bm, edges=edges, sides=0)
    if not keep_top and bm.verts:
        n = len(bm.verts)
        mx, my = sum(v.co.x for v in bm.verts) / n, sum(v.co.y for v in bm.verts) / n
        for v in bm.verts:
            v.co.x, v.co.y = mx + (v.co.x - mx) * .985, my + (v.co.y - my) * .985
    bm.to_mesh(out)
    bm.free()
    return out


def split_model(look):
    """[(slot, mesh)] standing on the floor, 1.78 m tall, facing -y."""
    path = find_model(look["model"])
    if not path:
        raise Oops(f'I can\'t find the character file {look["model"]}.')
    key = (path, look.get("model_turn", 0))
    if key in _done and all(n in bpy.data.meshes for _, n in _done[key]):
        return [(s, bpy.data.meshes[n]) for s, n in _done[key]]
    parts = load(path)
    figure = [p for p in parts if not p[0].lower().startswith(("baseplate", "spawnlocation", "terrain", "ground", "floor"))]
    parts = figure or parts                                     # Studio likes to export the floor too
    turn = Matrix.Rotation(math.radians(float(look.get("model_turn", 0))), 4, "Z")
    for _, me in parts:
        me.transform(turn)
    boxes = [bounds(me) for _, me in parts]
    # Hats and hair make the box taller, so measure with the pieces that are not accessories when we can tell.
    body = [b for (n, _), b in zip(parts, boxes) if not n.lower().startswith(("handle", "hat", "hair", "acc"))] or boxes
    lo = Vector([min(b[0][i] for b in body) for i in range(3)])
    hi = Vector([max(b[1][i] for b in body) for i in range(3)])
    k = TALL / (hi.z - lo.z)
    fit = Matrix.Scale(k, 4) @ Matrix.Translation(-Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z)))
    out = []
    for (name, me), _ in zip(parts, boxes):
        me.transform(fit)
        a, b = bounds(me)
        c = (a + b) / 2
        side = "L" if c.x > 0 else "R"
        if len(parts) < 5:
            out.append(("torso", me))
            continue
        if c.z > TALL * .77:
            out.append(("head", me))
        elif abs(c.x) > .36 and c.z > TALL * .34:
            mid = .712 * 2 - .38
            _limb(out, me, a, b, mid, "arm" + side, "fore" + side)
        elif c.z < TALL * .38 and b.z < TALL * .55:
            _limb(out, me, a, b, .356, "leg" + side, "shin" + side)
        else:
            out.append(("torso", me))
    _done[key] = [(s, m.name) for s, m in out]
    return out


def _limb(out, me, a, b, mid, upper, lower):
    if a.z > mid - .05:
        out.append((upper, me))
    elif b.z < mid + .05:
        out.append((lower, me))
    else:                                                       # cut with a small overlap, so no gap shows at the joint
        out.append((upper, cut(me, mid - .05, True)))
        out.append((lower, cut(me, mid + .05, False)))
