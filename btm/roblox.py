"""Add a Roblox item to a character by its ID. The ID is the number in the item's web address:
roblox.com/catalog/607702162/Roblox-Baseball-Cap  ->  607702162

The item is downloaded from Roblox to THIS computer only. Nothing from Roblox comes inside Bacon Town Maker, and items
stay the property of Roblox and the people who made them, so never give the assets/roblox folder to anyone.

Items made by Roblox itself work without signing in. For most items made by other players Roblox wants an API key:
your own free key from create.roblox.com, saved in keys.env. That is not your password. This program never asks for a
password or a login cookie, and you should never give those to any program.
"""
import json
import os
import re
import struct
import time
import urllib.error
import urllib.request

import numpy as np

from . import Oops, home

KINDS = {2: "tshirt", 11: "shirt", 12: "pants", 18: "face", 8: "hat", 41: "hair", 42: "face item", 43: "neck item",
         44: "shoulder item", 45: "front item", 46: "back item", 47: "waist item"}
OTHER = {17: "a head", 27: "a torso", 28: "an arm", 29: "an arm", 30: "a leg", 31: "a leg", 61: "an emote", 24: "an animation",
         64: "layered clothing", 65: "layered clothing", 66: "layered clothing", 67: "layered clothing",
         68: "layered clothing", 69: "layered clothing", 72: "layered clothing", 79: "a moving head", 19: "gear"}


def _get(url, headers=None):
    req = urllib.request.Request(url, headers={"User-Agent": "BaconTownMaker/1.0", **(headers or {})})
    with urllib.request.urlopen(req, timeout=40) as r:
        data = r.read()
    if data[:2] == b"\x1f\x8b":
        import gzip
        data = gzip.decompress(data)
    return data


def content(item):
    """The file behind an ID."""
    path = home("assets", "roblox", "files", str(item))
    if os.path.exists(path):
        with open(path, "rb") as f:
            return f.read()
    data = None
    try:
        data = _get(f"https://assetdelivery.roblox.com/v1/asset/?id={item}")
    except urllib.error.HTTPError as e:
        if e.code not in (401, 403):
            raise Oops(f"Roblox has no file for {item} (error {e.code}). Check the number.")
    except urllib.error.URLError:
        raise Oops("I can't reach Roblox. Check the internet.")
    if data is None:
        from .voice import key
        try:
            k = key("ROBLOX_API_KEY")
        except Oops:
            raise Oops(f"Roblox only gives item {item} to people with a key, because another player made it. Two ways on: "
                       "pick an item made by the Roblox account itself, or make your own free key (see ROBLOX_ITEMS.md).")
        try:
            info = json.loads(_get(f"https://apis.roblox.com/asset-delivery-api/v1/assetId/{item}", {"x-api-key": k}))
            data = _get(info["location"])
        except (urllib.error.HTTPError, KeyError):
            raise Oops(f"Roblox refused your key for item {item}. In create.roblox.com check that the key has "
                       '"legacy-asset: manage", that it has not expired, and that your internet address is allowed.')
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as f:
        f.write(data)
    return data


# ---- Roblox's own file format --------------------------------------------------------------------------------------
def _lz4(src, size):
    out, i = bytearray(), 0
    while i < len(src):
        token = src[i]
        i += 1
        n = token >> 4
        if n == 15:
            while True:
                n += src[i]
                i += 1
                if src[i - 1] != 255:
                    break
        out += src[i:i + n]
        i += n
        if i >= len(src):
            break
        back = src[i] | src[i + 1] << 8
        i += 2
        n = (token & 15) + 4
        if n == 19:
            while True:
                n += src[i]
                i += 1
                if src[i - 1] != 255:
                    break
        for _ in range(n):
            out.append(out[-back])
    return bytes(out[:size])


def _mixed(buf, n, kind=">u4"):
    """Numbers are stored with all first bytes together, then all second bytes..."""
    return np.frombuffer(np.frombuffer(buf[:n * 4], np.uint8).reshape(4, n).T.tobytes(), kind)


def _floats(buf, n):
    v = _mixed(buf, n).astype(np.uint32)
    return ((v >> 1) | ((v & 1) << 31)).astype(np.uint32).view(np.float32)


def _ints(buf, n):
    v = _mixed(buf, n).astype(np.int64)
    return (v >> 1) ^ -(v & 1)


def _axis(code):
    """The 24 straight rotations have short codes."""
    n = [np.array(v, float) for v in ((1, 0, 0), (0, 1, 0), (0, 0, 1), (-1, 0, 0), (0, -1, 0), (0, 0, -1))]
    x, y = divmod(code - 1, 6)
    if x > 5:
        return np.eye(3)
    return np.stack([n[x], n[y], np.cross(n[x], n[y])], 1)


def read_file(data):
    """[{"class":, "parent":, "id":, properties...}] from a Roblox model file."""
    if not data.startswith(b"<roblox!"):
        return _read_xml(data)
    at, classes, things = 32, {}, {}
    while at < len(data):
        name, small, big = data[at:at + 4].rstrip(b"\0"), *struct.unpack("<II", data[at + 4:at + 12])
        at += 16
        raw = data[at:at + (small or big)]
        at += small or big
        if small:
            if raw[:4] == b"\x28\xb5\x2f\xfd":
                import zstandard
                raw = zstandard.ZstdDecompressor().decompress(raw, max_output_size=big)
            else:
                raw = _lz4(raw, big)

        def text(p):
            n = struct.unpack("<I", raw[p:p + 4])[0]
            return raw[p + 4:p + 4 + n], p + 4 + n
        if name == b"END":
            break
        if name == b"INST":
            c = struct.unpack("<I", raw[:4])[0]
            kind, p = text(4)
            n = struct.unpack("<I", raw[p + 1:p + 5])[0]
            ids = np.cumsum(_ints(raw[p + 5:], n))
            classes[c] = [int(i) for i in ids]
            for i in classes[c]:
                things[i] = {"class": kind.decode(), "id": i, "parent": -1}
        elif name == b"PROP":
            c = struct.unpack("<I", raw[:4])[0]
            prop, p = text(4)
            prop = prop.decode()
            kind, p, ids = raw[p], p + 1, classes.get(c, [])
            n = len(ids)
            if kind == 0x01:
                for i in ids:
                    v, p = text(p)
                    things[i][prop] = v.decode("utf-8", "replace")
            elif kind == 0x0E:
                xyz = [_floats(raw[p + k * 4 * n:], n) for k in range(3)]
                for j, i in enumerate(ids):
                    things[i][prop] = np.array([float(a[j]) for a in xyz])
            elif kind == 0x10:
                turns = []
                for _ in ids:
                    code = raw[p]
                    p += 1
                    if code == 0:
                        turns.append(np.frombuffer(raw[p:p + 36], "<f4").reshape(3, 3).astype(float))
                        p += 36
                    else:
                        turns.append(_axis(code))
                xyz = [_floats(raw[p + k * 4 * n:], n) for k in range(3)]
                for j, i in enumerate(ids):
                    things[i][prop] = (turns[j], np.array([float(a[j]) for a in xyz]))
            elif kind == 0x22:                                  # newer files keep links in one list at the front
                things.setdefault("links", {})[(c, prop)] = _ints(raw[p:], n)
        elif name == b"PRNT":
            n = struct.unpack("<I", raw[1:5])[0]
            kid, par = np.cumsum(_ints(raw[5:], n)), np.cumsum(_ints(raw[5 + 4 * n:], n))
            for a, b in zip(kid, par):
                if int(a) in things:
                    things[int(a)]["parent"] = int(b)
    things.pop("links", None)
    return list(things.values())


def _read_xml(data):
    import xml.etree.ElementTree as ET
    out = []

    def go(node, parent):
        for it in node.findall("Item"):
            row = {"class": it.get("class"), "id": len(out), "parent": parent}
            out.append(row)
            for p in it.find("Properties") if it.find("Properties") is not None else []:
                kids = {c.tag: (c.text or "").strip() for c in p}
                if p.tag == "Vector3":
                    row[p.get("name")] = np.array([float(kids[k]) for k in "XYZ"])
                elif p.tag == "CoordinateFrame":
                    row[p.get("name")] = (np.array([float(kids[f"R{a}{b}"]) for a in range(3) for b in range(3)]).reshape(3, 3),
                                          np.array([float(kids[k]) for k in "XYZ"]))
                elif "url" in kids:
                    row[p.get("name")] = kids["url"]
                elif p.text:
                    row[p.get("name")] = p.text
            go(it, row["id"])
    go(ET.fromstring(data), -1)
    return out


def number(link):
    m = re.search(r"(\d{4,})", link or "")
    return int(m.group(1)) if m else None


def read_mesh(data):
    """Points, picture coordinates and triangles of a Roblox mesh file."""
    head, _, rest = data.partition(b"\n")
    version = head.strip().split()[-1].decode()
    if version.startswith("1."):
        nums = np.array([float(v) for v in re.findall(rb"-?\d+\.?\d*(?:[eE][-+]?\d+)?", rest.split(b"\n", 1)[1])])
        v = nums.reshape(-1, 9)
        pos = v[:, :3] * (.5 if version == "1.00" else 1)
        return pos, v[:, 6:8], np.arange(len(v)).reshape(-1, 3)
    base = len(head) + 1
    size = struct.unpack("<H", data[base:base + 2])[0]
    if version.startswith("2."):
        step, _, nv, nf = struct.unpack("<BBII", data[base + 2:base + 12])
        lods, bones = 0, 0
    elif version.startswith("3."):
        step, _, _, lods, nv, nf = struct.unpack("<BBHHII", data[base + 2:base + 16])
        bones = 0
    elif version[0] in "45":
        _, nv, nf, lods, bones = struct.unpack("<HIIHH", data[base + 2:base + 16])
        step = 40
    else:
        raise Oops(f"This item uses Roblox's newest shape format (version {version}), which I can't read yet. Try another item.")
    p = base + size
    raw = np.frombuffer(data[p:p + step * nv], np.uint8).reshape(nv, step)
    f = np.frombuffer(raw[:, :32].tobytes(), "<f4").reshape(nv, 8)
    p += step * nv + (8 * nv if bones else 0)
    tri = np.frombuffer(data[p:p + 12 * nf], "<u4").reshape(nf, 3)
    p += 12 * nf
    if lods > 1:
        marks = np.frombuffer(data[p:p + 4 * lods], "<u4")
        if marks[1] > 0:
            tri = tri[:marks[1]]
    uv = f[:, 6:8].copy()
    return f[:, :3].astype(float), uv, tri


# Where an attachment sits, in Roblox units from the middle of the head or chest
SPOTS = {"HatAttachment": ("head", (0, .6, 0)), "HairAttachment": ("head", (0, .6, 0)),
         "FaceFrontAttachment": ("head", (0, -.12, -.6)), "FaceCenterAttachment": ("head", (0, 0, 0)),
         "NeckAttachment": ("chest", (0, 1, 0)), "BodyFrontAttachment": ("chest", (0, 0, -.5)),
         "BodyBackAttachment": ("chest", (0, 0, .5)), "LeftCollarAttachment": ("chest", (-1, 1, 0)),
         "RightCollarAttachment": ("chest", (1, 1, 0)), "WaistFrontAttachment": ("chest", (0, -1, -.5)),
         "WaistBackAttachment": ("chest", (0, -1, .5)), "WaistCenterAttachment": ("chest", (0, -1, 0))}


def worn_by(user):
    """Item IDs and skin colour of what a Roblox player is wearing now. Roblox shows this to everybody."""
    try:
        req = urllib.request.Request("https://users.roblox.com/v1/usernames/users", json.dumps({"usernames": [user]}).encode(),
                                     {"Content-Type": "application/json", "User-Agent": "BaconTownMaker/1.0"})
        with urllib.request.urlopen(req, timeout=40) as r:
            found = json.load(r)["data"]
        if not found:
            raise Oops(f'Roblox has no player called "{user}".')
        look = json.loads(_get(f"https://avatar.roblox.com/v2/avatar/users/{found[0]['id']}/avatar"))
    except urllib.error.URLError as e:
        raise Oops(f"Roblox didn't show me that avatar ({e}). Try again in a minute.")
    skin = (look.get("bodyColor3s") or {}).get("headColor3")
    return [a["id"] for a in look.get("assets", []) if a["assetType"]["id"] in KINDS], "#" + skin if skin else None


def add(item):
    """Download one item. Returns what to write into the character file."""
    item = int(number(str(item)) or 0)
    if not item:
        raise Oops("That is not an item ID. It is the number in the item's web address.")
    try:
        info = json.loads(_get(f"https://economy.roblox.com/v2/assets/{item}/details"))
    except urllib.error.HTTPError as e:
        if e.code == 429:
            raise Oops("Roblox says we are asking too fast. Wait a minute and try again.")
        raise Oops(f"Roblox has no item with the number {item}. (Bundles have a different kind of number and don't work.)")
    except urllib.error.URLError:
        raise Oops("I can't reach Roblox. Check the internet.")
    kind, name = KINDS.get(info.get("AssetTypeId")), info.get("Name", "?")
    if not kind:
        what = OTHER.get(info.get("AssetTypeId"), "something I can't put on a character")
        raise Oops(f'"{name}" is {what}. I can add shirts, pants, T-shirts, faces, hats, hair and accessories.')
    folder = f"assets/roblox/{item}"
    os.makedirs(home(folder), exist_ok=True)
    if kind in ("shirt", "pants", "tshirt", "face"):
        rows = read_file(content(item))
        want = {"shirt": "ShirtTemplate", "pants": "PantsTemplate", "tshirt": "Graphic", "face": "Texture"}[kind]
        pic = next((number(r[k]) for r in rows for k in r if k.startswith(want) and isinstance(r[k], str) and number(r[k])), None)
        if not pic:
            raise Oops(f'I opened "{name}" but found no picture in it.')
        import io
        from PIL import Image
        with Image.open(io.BytesIO(content(pic))) as im:
            im.convert("RGBA").save(home(folder, "picture.png"))
        put = {"shirt": "shirt_picture", "pants": "pants_picture", "tshirt": "print_picture", "face": "face_picture"}[kind]
        return kind, name, {put: folder + "/picture.png"}
    rows = read_file(content(item))
    meshes = [r for r in rows if number(str(r.get("MeshId", ""))) or number(str(r.get("MeshID", "")))]
    if not meshes:
        raise Oops(f'"{name}" has no 3D shape I can read.')
    m = meshes[0]
    pos, uv, tri = read_mesh(content(number(str(m.get("MeshId") or m.get("MeshID")))))
    pos = pos.copy()
    if m["class"] == "MeshPart":
        full = m.get("InitialSize", m.get("initialSize"))
        now = m.get("size", m.get("Size"))
        if full is not None and now is not None and np.all(full > 1e-6):
            pos *= now / full
        handle = m["id"]
    else:
        pos = pos * m.get("Scale", np.ones(3)) + m.get("Offset", np.zeros(3))
        handle = m["parent"]
    spot = next((r for r in rows if r["class"] == "Attachment" and r.get("Name") in SPOTS and r["parent"] == handle), None)
    if spot:
        on, base = SPOTS[spot["Name"]]
        turn, at = spot.get("CFrame", (np.eye(3), np.zeros(3)))
        pos = (pos - at) @ turn + np.array(base)
    else:
        on = "head"
        pos = pos + np.array([0, .6, 0])
    k = .356                                                    # one stud, see body.py
    points = np.stack([-pos[:, 0], pos[:, 2], pos[:, 1]], 1) * k
    pic = number(str(m.get("TextureId") or m.get("TextureID") or ""))
    if pic:
        import io
        from PIL import Image
        with Image.open(io.BytesIO(content(pic))) as im:
            im.convert("RGB").save(home(folder, "picture.png"))
    with open(home(folder, "shape.json"), "w", encoding="utf-8") as f:
        json.dump({"on": on, "points": points.round(5).tolist(), "uv": np.asarray(uv, float).round(5).tolist(),
                   "faces": np.asarray(tri).tolist(), "picture": bool(pic)}, f)
    return kind, name, {"extra": {"roblox": item, "name": name}}


def tinted(item, color):
    """The picture of an item in another colour (for hair)."""
    path = home("assets", "roblox", str(item), "picture.png")
    if not color:
        return path
    out = home("assets", "made", "hair", f"{item}_b{color.lstrip('#')}.png")
    if not os.path.exists(out):
        from PIL import Image
        os.makedirs(os.path.dirname(out), exist_ok=True)
        grey = np.asarray(Image.open(path).convert("L"), np.float32)
        light = (.7 if sum(int(color.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)) < 600 else .84) + .16 * grey / max(1.0, np.percentile(grey, 80))
        rgb = np.array([int(color.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)], np.float32)
        part = f"{out}.{os.getpid()}.png"
        Image.fromarray(np.clip(light[..., None] * rgb, 0, 255).astype(np.uint8), "RGB").save(part)
        os.replace(part, out)
    return out


def dress_everybody(say=print):
    """Fetch the Roblox hair and clothes our own characters like to wear. Without them they wear our own."""
    from concurrent.futures import ThreadPoolExecutor
    wanted = set()
    for f in os.listdir(home("characters")):
        if f.endswith(".json"):
            with open(home("characters", f), encoding="utf-8") as h:
                real = json.load(h).get("roblox", {})
            wanted |= {int(real[k]) for k in ("hair", "shirt", "pants", "face", "logo") if k in real} | {int(k) for k in real.get("wear", {})}
    todo = sorted(i for i in wanted if not any(os.path.exists(home("assets", "roblox", str(i), n)) for n in ("shape.json", "picture.png")))

    def one(i):
        for wait in (3, 12, 0):
            try:
                add(i)
                return True
            except (Oops, OSError) as e:
                problem = e
                time.sleep(wait)
        say(f"  {i}: {problem}")
        return False
    with ThreadPoolExecutor(3) as pool:
        good = sum(pool.map(one, todo))
    say(f"{len(wanted) - len(todo) + good} of {len(wanted)} Roblox items are here." +
        ("" if good == len(todo) else " The characters wear our own clothes for the rest. Run: python bacon.py dress"))


def wear(body, item, color=None):
    """Blender side: hang a downloaded item on a body."""
    import bpy
    from .build import paint, sticker, thing
    path = home("assets", "roblox", str(item), "shape.json")
    if not os.path.exists(path):
        raise Oops(f"The Roblox item {item} is not on this computer. Run: python bacon.py item <character> {item}")
    with open(path, encoding="utf-8") as f:
        s = json.load(f)
    me = bpy.data.meshes.new(f"roblox{item}")
    me.from_pydata(s["points"], [], s["faces"])
    layer = me.uv_layers.new(name="UVMap")
    for lp in me.loops:
        u, v = s["uv"][lp.vertex_index]
        layer.data[lp.index].uv = (u, 1 - v)
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(sticker(tinted(item, color), "#888888") if s["picture"] else paint("#8d8d95"))
    parent, z = (body.neck, .178) if s["on"] == "head" else (body.chest, body.tall / 2)
    thing(f"{body.tag}.item", me, parent, (0, 0, z))
