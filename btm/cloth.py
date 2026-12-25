"""Clothes for the people. Everything is painted on one flat picture (585 x 559, the same layout as Roblox's classic
clothing pictures), so our own clothes, a picture you drew yourself and a downloaded item all work the same way."""
import hashlib
import json
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from . import home

SIZE, K = (585, 559), 2
# Where each side of the body is: (x, y, width, height). The body looks at us, so its own left hand is on our right.
LIMB = {"R": dict(left=(19, 355), back=(85, 355), right=(151, 355), front=(217, 355), up=(217, 289), down=(217, 485)),
        "L": dict(front=(308, 355), left=(374, 355), back=(440, 355), right=(506, 355), up=(308, 289), down=(308, 485))}
CHEST = dict(front=(231, 74, 128, 128), back=(427, 74, 128, 128), right=(165, 74, 64, 128), left=(361, 74, 64, 128),
             up=(231, 8, 128, 64), down=(231, 204, 128, 64))


def area(part, side):
    return CHEST[side] if part == "chest" else (*LIMB[part][side], 64, 64 if side in ("up", "down") else 128)


def mix(color, much, to=(0, 0, 0)):
    c = [int(color.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    return tuple(int(a + (b - a) * much) for a, b in zip(c, to)) + (255,)


class Sheet:
    def __init__(self):
        self.im = Image.new("RGBA", (SIZE[0] * K, SIZE[1] * K), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def fill(self, part, side, color, a=0.0, b=1.0, x0=0.0, x1=1.0):
        """Paint a piece of one side; a..b goes from top to bottom, x0..x1 from left to right, all 0 to 1."""
        x, y, w, h = area(part, side)
        self.d.rectangle([(x + x0 * w - (x0 == 0)) * K, (y + a * h - (a == 0)) * K, (x + x1 * w + (x1 == 1)) * K - 1,
                          (y + b * h + (b == 1)) * K - 1], fill=color)

    def around(self, part, color, a=0.0, b=1.0):
        for side in ("front", "back", "left", "right"):
            self.fill(part, side, color, a, b)

    def draw(self, part, side, shape, points, **k):
        x, y, w, h = area(part, side)
        pts = [((x + u * w) * K, (y + v * h) * K) for u, v in points]
        if shape in ("ellipse", "rectangle", "arc"):
            pts = [pts[0][0], pts[0][1], pts[1][0], pts[1][1]]
        getattr(self.d, shape)(pts, **k)


def shade(im, seed):
    """Folds, soft light from above and darker seams, only where there is cloth."""
    rng = np.random.default_rng(seed)
    h, w = im.height, im.width
    folds = Image.new("L", (w, h), 128)
    d = ImageDraw.Draw(folds)
    light = Image.new("L", (w, h), 255)
    e = ImageDraw.Draw(light)
    for part in ("chest", "L", "R"):
        for side in ("front", "back", "left", "right"):
            x, y, bw, bh = [v * K for v in area(part, side)]
            for _ in range(7 if bw > 200 else 5):
                x0, y0 = x + rng.uniform(-.1, 1) * bw, y + rng.uniform(.05, .95) * bh
                tone = int(rng.choice([88, 100, 156, 170]))
                d.line([(x0, y0), (x0 + rng.uniform(.2, .6) * bw, y0 + rng.uniform(-.14, .14) * bh)], fill=tone, width=int(rng.uniform(4, 11)))
            for i in range(10):
                e.rectangle([x + i, y + i, x + bw - 1 - i, y + bh - 1 - i], outline=214 + i * 4)
            e.rectangle([x + 10, y + 10, x + bw - 11, y + bh - 11], fill=255)
    soft = np.asarray(folds.filter(ImageFilter.GaussianBlur(7)), np.float32) / 128
    edge = np.asarray(light.filter(ImageFilter.GaussianBlur(3)), np.float32) / 255
    a = np.asarray(im, np.float32).copy()
    k = (1 + (soft - 1) * .8) * edge
    a[..., :3] = np.clip(a[..., :3] * k[..., None] + (soft - 1)[..., None] * 14, 0, 255)
    return Image.fromarray(a.astype(np.uint8), "RGBA")


def shirt(top):
    s = Sheet()
    kind, c, two = top.get("kind", "plain"), top.get("color", "#3f7fd0"), top.get("second", "#ffffff")
    main, dark, second = mix(c, 0), mix(c, .32), mix(two, 0)
    sleeves = {"long": .86, "short": .42, "none": 0}[top.get("sleeves", "long")]
    under = None
    if kind in ("apron", "overalls"):
        under = main
    for side in ("front", "back", "left", "right", "up", "down"):
        s.fill("chest", side, main)
    for arm in "LR":
        if sleeves:
            s.fill(arm, "up", main)
            s.around(arm, main, 0, sleeves)
            s.around(arm, dark, sleeves - .06, sleeves)
    front, back = ("chest", "front"), ("chest", "back")
    neck = [(.32, -.16), (.68, .13)]
    if kind == "stripes":
        for i in range(4):
            s.around("chest", second, .1 + i * .25, .22 + i * .25)
            for arm in "LR":
                if .1 + i * .25 < sleeves - .06:
                    s.around(arm, second, .1 + i * .25, min(sleeves - .06, .22 + i * .25))
    if kind == "sweater":
        for y in (.3, .44):
            for part, sides in (("chest", ("front", "back", "left", "right")), *(((arm, ("front", "back", "left", "right")) for arm in "LR"))):
                for side in sides:
                    n = 8 if part == "chest" and side in ("front", "back") else 4
                    s.draw(part, side, "line", [(i / n, y + (.035 if i % 2 else -.035)) for i in range(n + 1)], fill=second, width=8)
    if kind == "hoodie":
        s.draw(*front, "polygon", [(.2, .62), (.8, .62), (.92, .92), (.08, .92)], fill=mix(c, .12), outline=dark, width=4)
        s.draw(*front, "ellipse", [(.24, -.24), (.76, .17)], fill=mix(c, .2), outline=dark, width=4)
        for x in (.4, .6):
            s.draw(*front, "line", [(x, .14), (x + (.02 if x > .5 else -.02), .42)], fill=(244, 242, 238, 255), width=6)
        s.draw(*back, "polygon", [(.16, 0), (.84, 0), (.68, .3), (.32, .3)], fill=mix(c, .14), outline=dark, width=4)
        neck = [(.34, -.17), (.66, .1)]
    if kind in ("suit", "jacket", "coat"):
        inside = (246, 245, 242, 255) if kind == "suit" else second
        s.draw(*front, "polygon", [(.3, 0), (.7, 0), (.5, .62)] if kind != "jacket" else [(.34, 0), (.66, 0), (.62, 1), (.38, 1)], fill=inside)
        if kind == "suit":
            s.draw(*front, "polygon", [(.45, .06), (.55, .06), (.565, .5), (.5, .6), (.435, .5)], fill=second)
            s.draw(*front, "polygon", [(.44, .02), (.56, .02), (.54, .1), (.46, .1)], fill=mix(two, .2))
        for m in (0, 1):
            f = (lambda x, m=m: 1 - x if m else x)
            if kind == "jacket":
                s.draw(*front, "polygon", [(f(.2), 0), (f(.36), 0), (f(.4), .3), (f(.24), .22)], fill=mix(c, .18), outline=dark, width=3)
                s.draw(*front, "line", [(f(.38), .28), (f(.38), 1)], fill=dark, width=5)
                s.draw(*front, "line", [(f(.12), .64), (f(.26), .6)], fill=dark, width=6)
            else:
                s.draw(*front, "polygon", [(f(.2), 0), (f(.32), 0), (f(.5), .62), (f(.4), .6), (f(.17), .24)], fill=mix(c, .2), outline=dark, width=3)
        if kind != "jacket":
            s.draw(*front, "line", [(.5, .62), (.5, 1)], fill=dark, width=5)
            for y in (.7, .84):
                s.draw(*front, "ellipse", [(.535, y), (.58, y + .045)], fill=mix(c, .55))
    if kind == "robe":
        s.fill(*front, second, 0, 1, .42, .58)
        for arm in "LR":
            s.around(arm, second, .78, .86)
    if kind == "badge":
        s.draw(*front, "line", [(.5, .1), (.5, 1)], fill=dark, width=4)
        for y in (.3, .5, .7):
            s.draw(*front, "ellipse", [(.485, y), (.515, y + .03)], fill=(230, 220, 190, 255))
        for x in (.12, .62):
            s.draw(*front, "rectangle", [(x, .3), (x + .26, .5)], fill=mix(c, .12), outline=dark, width=3)
        s.draw(*front, "polygon", [(.74, .1), (.77, .17), (.84, .17), (.785, .215), (.805, .285), (.74, .24), (.675, .285), (.695, .215), (.64, .17), (.71, .17)],
               fill=(245, 205, 70, 255))
        s.around("chest", (34, 32, 36, 255), .92, 1)
    if kind == "star":
        import math
        s.draw(*front, "polygon", [(.5 + r * math.sin(i * math.pi / 5), .5 - r * math.cos(i * math.pi / 5))
                                   for i in range(10) for r in [.27 if i % 2 == 0 else .11]], fill=second)
    if kind == "apron":
        s.draw(*front, "polygon", [(.24, .2), (.76, .2), (.94, .5), (.94, 1.0), (.06, 1.0), (.06, .5)], fill=second)
        s.draw(*front, "rectangle", [(.32, .58), (.68, .84)], outline=mix(two, .25), width=4)
        for x in (.26, .74):
            s.draw(*front, "line", [(x, .22), (x + (.06 if x < .5 else -.06), 0)], fill=second, width=12)
        s.fill(*back, second, .5, .58)
        for side in ("left", "right"):
            s.fill("chest", side, second, .5, .58)
    if kind == "overalls":
        for side in ("front", "back", "left", "right"):
            s.fill("chest", side, second, .62, 1)
        for side in ("front", "back"):
            s.draw("chest", side, "rectangle", [(.2, .3), (.8, .7)], fill=second)
            for x in (.25, .75):
                s.draw("chest", side, "line", [(x, .34), (x - (.04 if x < .5 else -.04), 0)], fill=second, width=20)
        s.draw(*front, "rectangle", [(.36, .42), (.64, .62)], outline=mix(two, .3), width=4)
        for x in (.25, .75):
            s.draw(*front, "ellipse", [(x - .035, .32), (x + .035, .39)], fill=(240, 205, 90, 255))
    if kind in ("plain", "stripes", "sweater", "star", "apron", "overalls", "hoodie", "robe"):
        s.draw(*front, "ellipse", [(neck[0][0] - .035, neck[0][1] - .04), (neck[1][0] + .035, neck[1][1] + .04)], fill=dark)
        s.draw(*front, "ellipse", neck, fill=(0, 0, 0, 0))
    if kind not in ("overalls", "badge"):
        s.around("chest", dark if not under else mix(c, .3), .965, 1)
    # the drawing above may have run over the border into other sides, so nothing is drawn outside the used areas later
    return s.im


def pants(low, shoes, top):
    s = Sheet()
    kind, c = low.get("kind", "long"), low.get("color", "#33415c")
    if top.get("kind") in ("robe", "coat"):
        c, kind = top.get("color", c), top["kind"]
    main, dark = mix(c, 0), mix(c, .35)
    end = {"long": .8, "shorts": .46, "short": .46, "skirt": .44, "bare": 0, "robe": .84, "coat": .84}.get(kind, .8)
    for leg in "LR":
        if end:
            s.fill(leg, "up", main)
            s.around(leg, main, 0, end)
            s.around(leg, dark, end - .035, end)
        if kind in ("skirt", "robe"):
            for side in ("front", "back", "left", "right"):
                for i in range(1, 6):
                    s.draw(leg, side, "line", [(i / 6, .04), (i / 6, end - .04)], fill=mix(c, .18), width=4)
        elif end:
            for side in ("left", "right"):
                s.draw(leg, side, "line", [(.5, 0), (.5, end)], fill=dark, width=3)
            s.draw(leg, "front", "line", [(.12, .06), (.5, .16)], fill=dark, width=4)
        shoe, sole = mix(shoes, 0), mix(shoes, .72, (255, 255, 255)) if sum(mix(shoes, 0)[:3]) < 560 else mix(shoes, .25)
        s.around(leg, shoe, .82, 1)
        s.around(leg, sole, .955, 1)
        s.fill(leg, "down", mix(shoes, .4))
        for y in (.85, .885, .92):
            s.draw(leg, "front", "line", [(.32, y), (.68, y)], fill=sole, width=4)
    return s.im


def open_picture(path):
    im = Image.open(home(path)).convert("RGBA")
    return im.resize((SIZE[0] * K, SIZE[1] * K), Image.LANCZOS)


def dressed(look):
    """The finished pictures for (chest and arms, legs) of one character."""
    skin = look.get("skin", "#e9b48c")
    top, low = look.get("top", {}), look.get("bottom", {})
    pics = [look.get("shirt_picture"), look.get("pants_picture")]
    mark = hashlib.sha1(json.dumps(["2", skin, top, low, look.get("shoes"), pics, [os.path.getmtime(home(p)) if p else 0 for p in pics]],
                                   sort_keys=True).encode()).hexdigest()[:14]
    out = [home("assets", "made", "clothes", f"{mark}_{n}.png") for n in ("top", "legs")]
    if all(os.path.exists(p) for p in out):
        return out
    os.makedirs(os.path.dirname(out[0]), exist_ok=True)
    seed = int(mark[:6], 16)
    legs = open_picture(pics[1]) if pics[1] else shade(pants(low, look.get("shoes", "#2a2a30"), {} if pics[0] else top), seed)
    body = open_picture(pics[0]) if pics[0] else shade(shirt(top), seed + 1)
    bare = Image.new("RGBA", body.size, mix(skin, 0))
    waist = bare.copy()
    waist.alpha_composite(legs)                                 # trousers reach a little over the belly, as in Roblox
    cut = Image.new("L", body.size, 0)
    ImageDraw.Draw(cut).rectangle([0, 0, body.width, 270 * K], fill=255 if pics[1] else 0)
    upper = Image.composite(waist, bare, cut)
    upper.alpha_composite(body)
    lower = bare.copy()
    lower.alpha_composite(legs)
    for im, path in ((upper, out[0]), (lower, out[1])):
        part = f"{path}.{os.getpid()}.png"
        im.convert("RGB").save(part)
        os.replace(part, path)
    return out
