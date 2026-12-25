"""Small helpers for making things in Blender: colours, boxes, picture stickers, loading model files."""
import math
import os

import bpy
import bmesh
from mathutils import Matrix, Vector

from . import Oops, home

_mats, _meshes, _models = {}, {}, {}
FOG = {"color": (0.6, 0.7, 0.8, 1), "near": 30.0, "far": 120.0, "most": 0.85}


def reset():
    _mats.clear(), _meshes.clear(), _models.clear()
    bpy.ops.wm.read_factory_settings(use_empty=True)


def rgb(c):
    """'#rrggbb' to the linear numbers Blender wants."""
    if not isinstance(c, str):
        return tuple(c)[:3]
    c = c.lstrip("#")
    out = []
    for i in (0, 2, 4):
        v = int(c[i:i + 2], 16) / 255
        out.append(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4)
    return tuple(out)


def _finish(mat, shader):
    """Every material ends in the same distance haze, so far things melt into the sky."""
    n, link = mat.node_tree.nodes, mat.node_tree.links
    out = n.new("ShaderNodeOutputMaterial")
    if FOG["most"] <= 0:
        link.new(shader, out.inputs[0])
        return mat
    cam = n.new("ShaderNodeCameraData")
    ramp = n.new("ShaderNodeMapRange")
    ramp.inputs["From Min"].default_value, ramp.inputs["From Max"].default_value = FOG["near"], FOG["far"]
    ramp.inputs["To Max"].default_value = FOG["most"]
    haze = n.new("ShaderNodeEmission")
    haze.inputs[0].default_value = FOG["color"]
    mix = n.new("ShaderNodeMixShader")
    link.new(cam.outputs["View Distance"], ramp.inputs["Value"])
    link.new(ramp.outputs[0], mix.inputs[0])
    link.new(shader, mix.inputs[1])
    link.new(haze.outputs[0], mix.inputs[2])
    link.new(mix.outputs[0], out.inputs[0])
    return mat


def paint(color, rough=0.75, glow=0.0, metal=0.0, grain=0.0, see=1.0):
    key = (color, rough, glow, metal, grain, see)
    if key in _mats:
        return _mats[key]
    mat = bpy.data.materials.new(str(color))
    if hasattr(mat, "use_nodes") and not mat.node_tree:
        mat.use_nodes = True
    n, link = mat.node_tree.nodes, mat.node_tree.links
    n.clear()
    b = n.new("ShaderNodeBsdfPrincipled")
    c = (*rgb(color), 1)
    b.inputs["Base Color"].default_value = c
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Alpha"].default_value = see
    if glow:
        b.inputs["Emission Color"].default_value = c
        b.inputs["Emission Strength"].default_value = glow
    if grain:                                                  # soft patches, so big areas are not flat plastic
        geo = n.new("ShaderNodeNewGeometry")
        noise = n.new("ShaderNodeTexNoise")
        noise.inputs["Scale"].default_value = 1.6
        noise.inputs["Detail"].default_value = 6
        ramp = n.new("ShaderNodeMapRange")
        ramp.inputs["From Min"].default_value, ramp.inputs["From Max"].default_value = 0.3, 0.7
        ramp.inputs["To Min"].default_value, ramp.inputs["To Max"].default_value = 1 - grain, 1 + grain
        mul = n.new("ShaderNodeVectorMath")
        mul.operation = "MULTIPLY"
        mul.inputs[0].default_value = c[:3]
        link.new(geo.outputs["Position"], noise.inputs["Vector"])
        link.new(noise.outputs[0], ramp.inputs["Value"])
        link.new(ramp.outputs[0], mul.inputs[1])
        link.new(mul.outputs[0], b.inputs["Base Color"])
    _mats[key] = _finish(mat, b.outputs[0])
    return mat


def tiles(color, line, size=1.0, brick=False, rough=0.6):
    """Stone slabs, floor tiles, planks (size=(length, width)) or bricks, laid flat or on walls."""
    key = ("tiles", color, line, size, brick)
    if key in _mats:
        return _mats[key]
    mat = bpy.data.materials.new("tiles")
    if not mat.node_tree:
        mat.use_nodes = True
    n, link = mat.node_tree.nodes, mat.node_tree.links
    n.clear()
    w, h = size if isinstance(size, (tuple, list)) else (size, size)
    uv = n.new("ShaderNodeUVMap")
    t = n.new("ShaderNodeTexBrick")
    t.offset = 0.5 if brick else 0.0
    a = rgb(color)
    t.inputs["Color1"].default_value = (*[v * 0.88 for v in a], 1)
    t.inputs["Color2"].default_value = (*[min(1, v * 1.12) for v in a], 1)
    t.inputs["Mortar"].default_value = (*rgb(line), 1)
    t.inputs["Scale"].default_value = 1.0
    t.inputs["Mortar Size"].default_value = 0.022 * min(w, h)
    t.inputs["Brick Width"].default_value, t.inputs["Row Height"].default_value = w, h
    b = n.new("ShaderNodeBsdfPrincipled")
    b.inputs["Roughness"].default_value = rough
    link.new(uv.outputs[0], t.inputs["Vector"])
    link.new(t.outputs["Color"], b.inputs["Base Color"])
    _mats[key] = _finish(mat, b.outputs[0])
    return mat


def image(path):
    return bpy.data.images.load(path, check_existing=True)


def sticker(path, under=None, glow=0.0, uv="UVMap"):
    """A picture with see-through parts. `under` = the colour below it (None = truly see-through)."""
    mat = bpy.data.materials.new("sticker")
    if not mat.node_tree:
        mat.use_nodes = True
    n, link = mat.node_tree.nodes, mat.node_tree.links
    n.clear()
    tex = n.new("ShaderNodeTexImage")
    tex.name = "picture"
    tex.image = image(path)
    tex.extension = "CLIP" if under is None else "EXTEND"
    m = n.new("ShaderNodeUVMap")
    m.uv_map = uv
    link.new(m.outputs[0], tex.inputs[0])
    b = n.new("ShaderNodeBsdfPrincipled")
    b.inputs["Roughness"].default_value = 0.75
    if glow:
        link.new(tex.outputs[0], b.inputs["Emission Color"])
        b.inputs["Emission Strength"].default_value = glow
    if under is None:
        link.new(tex.outputs[0], b.inputs["Base Color"])
        link.new(tex.outputs[1], b.inputs["Alpha"])
    else:
        mix = n.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.inputs[6].default_value = (*rgb(under), 1)
        link.new(tex.outputs[1], mix.inputs[0])
        link.new(tex.outputs[0], mix.inputs[7])
        link.new(mix.outputs[2], b.inputs["Base Color"])
    return _finish(mat, b.outputs[0])


# ---- shapes --------------------------------------------------------------------------------------------------------
def thing(name, mesh, parent=None, at=(0, 0, 0), turn=0.0, mat=None):
    ob = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = at
    ob.rotation_euler = (0, 0, math.radians(turn))
    if parent:
        ob.parent = parent
    if mat:
        if ob.data.materials:
            ob.material_slots[0].link = "OBJECT"
            ob.material_slots[0].material = mat
        else:
            ob.data.materials.append(mat)
    return ob


def empty(name, parent=None, at=(0, 0, 0)):
    return thing(name, None, parent, at)


def _uv_box(bm):
    """1 UV unit = 1 metre, by whichever way each side looks."""
    layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        k = max(range(3), key=lambda i: abs(f.normal[i]))
        for lp in f.loops:
            c = lp.vert.co
            lp[layer].uv = (c.y, c.z) if k == 0 else (c.x, c.z) if k == 1 else (c.x, c.y)


def box_mesh(x, y, z, soft=0.02, taper=1.0):
    key = ("box", round(x, 4), round(y, 4), round(z, 4), soft, taper)
    if key not in _meshes:
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        for v in bm.verts:
            k = taper if v.co.z > 0 else 1.0
            v.co = Vector((v.co.x * x * k, v.co.y * y * k, v.co.z * z))
        if soft:
            bmesh.ops.bevel(bm, geom=bm.edges[:], offset=min(soft, min(x, y, z) * 0.49),
                            segments=4 if soft > 0.05 else 2, profile=0.5, affect="EDGES")
        bm.normal_update()
        _uv_box(bm)
        me = bpy.data.meshes.new("box")
        bm.to_mesh(me)
        bm.free()
        if soft:
            for p in me.polygons:                               # crisp boxes keep flat sides
                p.use_smooth = soft > .02 or max(abs(v) for v in p.normal) < .999
        me.materials.append(None)
        _meshes[key] = me
    return _meshes[key]


def ring_mesh(r, thick, sides=24):
    """A flat ring, like the frame of glasses. Lies on its back like round_mesh."""
    key = ("ring", round(r, 4), round(thick, 4), sides)
    if key not in _meshes:
        points, faces = [], []
        for i in range(sides):
            a = i * math.tau / sides
            for rr, z in ((r, thick), (r + thick, 0), (r, -thick), (r - thick, 0)):
                points.append((math.cos(a) * rr, math.sin(a) * rr, z))
            for j in range(4):
                k, n = i * 4, ((i + 1) % sides) * 4
                faces.append((k + j, n + j, n + (j + 1) % 4, k + (j + 1) % 4))
        me = bpy.data.meshes.new("ring")
        me.from_pydata(points, [], faces)
        for f in me.polygons:
            f.use_smooth = True
        me.materials.append(None)
        _meshes[key] = me
    return _meshes[key]


def round_mesh(r0, r1, z, sides=16, smooth=True):
    """A cylinder or cone, standing on its middle."""
    key = ("round", round(r0, 4), round(r1, 4), round(z, 4), sides, smooth)
    if key not in _meshes:
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=sides, radius1=r0, radius2=max(r1, 1e-4), depth=z)
        bm.normal_update()
        _uv_box(bm)
        me = bpy.data.meshes.new("round")
        for f in bm.faces:
            f.smooth = smooth and len(f.verts) == 4
        bm.to_mesh(me)
        bm.free()
        me.materials.append(None)
        _meshes[key] = me
    return _meshes[key]


def ball_mesh(r, detail=2, smooth=True):
    key = ("ball", round(r, 4), detail, smooth)
    if key not in _meshes:
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=detail, radius=r)
        for f in bm.faces:
            f.smooth = smooth
        me = bpy.data.meshes.new("ball")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(None)
        _meshes[key] = me
    return _meshes[key]


def flat_mesh(x, z, upright=True):
    """A card. Upright cards look toward -y."""
    key = ("flat", x, z, upright)
    if key not in _meshes:
        me = bpy.data.meshes.new("flat")
        a, b = x / 2, z / 2
        v = [(-a, 0, -b), (a, 0, -b), (a, 0, b), (-a, 0, b)] if upright else [(-a, -b, 0), (a, -b, 0), (a, b, 0), (-a, b, 0)]
        me.from_pydata(v, [], [(0, 1, 2, 3)])
        uv = me.uv_layers.new(name="UVMap")
        for i, c in enumerate(((0, 0), (1, 0), (1, 1), (0, 1))):
            uv.data[i].uv = c
        me.materials.append(None)
        _meshes[key] = me
    return _meshes[key]


def prism_mesh(x, y, z):
    """A roof: ridge along x."""
    key = ("prism", x, y, z)
    if key not in _meshes:
        me = bpy.data.meshes.new("prism")
        a, b = x / 2, y / 2
        me.from_pydata([(-a, -b, 0), (a, -b, 0), (a, b, 0), (-a, b, 0), (-a, 0, z), (a, 0, z)], [],
                       [(0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)])
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.normal_update()
        _uv_box(bm)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(None)
        _meshes[key] = me
    return _meshes[key]


def drape(target_mesh, x, z, at, off=0.004, steps=14):
    """A sticker mesh that hugs the front (-y side) of a rounded shape."""
    from mathutils.bvhtree import BVHTree
    bm = bmesh.new()
    bm.from_mesh(target_mesh)
    tree = BVHTree.FromBMesh(bm)
    bm.free()
    verts, faces, uvs = [], [], []
    for j in range(steps + 1):
        for i in range(steps + 1):
            u, v = i / steps, j / steps
            p = Vector((at[0] + (u - .5) * x, -5, at[1] + (v - .5) * z))
            hit = tree.ray_cast(p, Vector((0, 1, 0)))[0]
            verts.append((p.x, (hit.y if hit else 0.0) - off, p.z))
            uvs.append((u, v))
    for j in range(steps):
        for i in range(steps):
            k = j * (steps + 1) + i
            faces.append((k, k + 1, k + steps + 2, k + steps + 1))
    me = bpy.data.meshes.new("drape")
    me.from_pydata(verts, [], faces)
    layer = me.uv_layers.new(name="UVMap")
    for lp in me.loops:
        layer.data[lp.index].uv = uvs[lp.vertex_index]
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(None)
    return me


# ---- model files (Meshy and others) --------------------------------------------------------------------------------
def find_model(name):
    """my_models/<name>.glb, or in a folder inside it, or a path from the main folder."""
    tries = [name] if name.lower().endswith((".glb", ".gltf", ".obj", ".fbx")) else \
        [name + e for e in (".glb", ".gltf", ".fbx", ".obj")]
    for t in tries:
        for base in (home("my_models"), home()):
            if os.path.isfile(os.path.join(base, t)):
                return os.path.join(base, t)
        for folder, _, files in os.walk(home("my_models")):
            if t in files:
                return os.path.join(folder, t)
    return None


def model(name, height=None, longest=None):
    """Load a model once and return (collection, size). It stands on the floor, centred, at the asked height."""
    path = find_model(name)
    if not path:
        raise Oops(f'I can\'t find a model called "{name}" in the my_models folder.')
    if path not in _models:
        before = set(bpy.data.objects)
        ext = path.lower().rsplit(".", 1)[1]
        if ext in ("glb", "gltf"):
            bpy.ops.import_scene.gltf(filepath=path)
        elif ext == "obj":
            bpy.ops.wm.obj_import(filepath=path)
        else:
            bpy.ops.import_scene.fbx(filepath=path)
        obs = [o for o in bpy.data.objects if o not in before]
        bpy.context.view_layer.update()
        parts = [o for o in obs if o.type == "MESH"]
        if not parts:
            raise Oops(f'The model "{name}" has no shapes in it.')
        pts = [o.matrix_world @ Vector(c) for o in parts for c in o.bound_box]
        lo = Vector([min(p[i] for p in pts) for i in range(3)])
        hi = Vector([max(p[i] for p in pts) for i in range(3)])
        base = Matrix.Translation(-Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z)))
        col = bpy.data.collections.new(os.path.basename(path))
        for o in parts:
            m = base @ o.matrix_world
            o.parent = None
            o.matrix_world = m
            for c in list(o.users_collection):
                c.objects.unlink(o)
            col.objects.link(o)
            for s in o.material_slots:
                if s.material:
                    haze_on(s.material)
        for o in obs:
            if o.type != "MESH":
                bpy.data.objects.remove(o)
        _models[path] = (col, hi - lo)
    return _models[path]


def haze_on(mat):
    """Give a loaded material the same distance haze, and keep it from being mirror-shiny."""
    if mat.get("btm") or not mat.node_tree:
        return
    mat["btm"] = True
    n, link = mat.node_tree.nodes, mat.node_tree.links
    outs = [x for x in n if x.type == "OUTPUT_MATERIAL"]
    if outs and outs[0].inputs[0].links:
        shader = outs[0].inputs[0].links[0].from_socket
        for o in outs:
            n.remove(o)
        _finish(mat, shader)


def stand_model(name, at, turn=0.0, height=None, parent=None):
    col, size = model(name)
    scale = (height / size.z) if height else 1.0
    ob = empty(name, parent, at)
    ob.instance_type = "COLLECTION"
    ob.instance_collection = col
    ob.rotation_euler = (0, 0, math.radians(turn))
    ob.scale = (scale,) * 3
    return ob, size * scale
