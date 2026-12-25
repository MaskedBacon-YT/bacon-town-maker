"""Draws every face from scratch. A face = eyes + brows + mouth + extras. Own pictures: put PNG files in
my_faces/<character>/<mood>.png and they are used instead."""
import math
import os

from PIL import Image, ImageChops, ImageDraw

from . import home

#         eyes       brows      mouth      extras
MOODS = {
    "calm": ("dot", "flat", "smile", ()), "happy": ("dot", "up", "grin", ()), "joy": ("arc", "up", "open", ("blush",)),
    "laugh": ("squint", "up", "open", ()), "smug": ("half", "one", "smirk", ()), "sad": ("dot", "worry", "frown", ()),
    "teary": ("shine", "worry", "wobble", ("tear",)), "crying": ("shut", "worry", "cryopen", ("stream",)),
    "angry": ("dot", "mad", "frown", ()), "furious": ("dot", "mad", "teeth", ("vein",)),
    "annoyed": ("half", "flat", "line", ()), "shocked": ("dot", "up", "o", ()),
    "scared": ("tiny", "worry", "wobble", ("sweat",)), "terror": ("tiny", "worry", "scream", ("shade",)),
    "scream": ("squint", "mad", "scream", ()), "hurt": ("cross", "worry", "teeth", ()),
    "dizzy": ("swirl", "worry", "wobble", ()), "asleep": ("shut", "flat", "line", ()),
    "love": ("heart", "up", "grin", ("blush",)), "shy": ("side", "worry", "smile", ("blush",)),
    "unsure": ("side", "one", "line", ()), "evil": ("glow", "mad", "fangs", ("shade",)),
    "pleading": ("shine", "worry", "smallfrown", ()), "talk": ("dot", "flat", "talk", ()),
    "empty": ("void", "none", "line", ("shade",)), "blank": ("none", "none", "none", ()),
}
S = 512
INK = (12, 10, 14, 255)


def draw(mood, look=None, size=512):
    """Simple and flat, black on skin, like the faces of classic Roblox people."""
    eyes, brows, mouth, more = MOODS[mood]
    k = 2
    im = Image.new("RGBA", (S * k, S * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    white, dark, tongue = (255, 255, 255, 255), (70, 12, 22, 255), (222, 84, 96, 255)

    def box(x, y, rx, ry):
        return [(x - rx) * k, (y - ry) * k, (x + rx) * k, (y + ry) * k]

    def line(points, width, fill=INK):
        pts = [(x * k, y * k) for x, y in points]
        d.line(pts, fill=fill, width=int(width * k), joint="curve")
        r = width * k / 2
        for x, y in (pts[0], pts[-1]):
            d.ellipse([x - r, y - r, x + r, y + r], fill=fill)

    def curve(x, y, wide, deep, width):
        """A smile (deep > 0) or a frown (deep < 0)."""
        line([(x - wide + 2 * wide * i / 24, y + deep * (1 - (i / 12 - 1) ** 2)) for i in range(25)], width)

    for side, x in ((-1, 192), (1, 320)):
        y = 196
        rx, ry = 23, 43
        if eyes in ("dot", "shine", "side", "half"):
            x += 14 if eyes == "side" else 0
            d.ellipse(box(x, y, rx, ry), fill=INK)
            if eyes == "half":
                d.rectangle([(x - 40) * k, (y - 60) * k, (x + 40) * k, (y - 8) * k], fill=(0, 0, 0, 0))
                line([(x - 34, y - 8), (x + 34, y - 8)], 9)
            elif eyes == "shine":
                d.ellipse(box(x, y, rx + 6, ry + 6), fill=INK)
                d.ellipse(box(x - 7, y - 20, 10, 15), fill=white)
                d.ellipse(box(x + 8, y + 22, 6, 8), fill=white)
        elif eyes in ("wide", "tiny"):
            d.ellipse(box(x, y, 42, 52), fill=INK)
            d.ellipse(box(x, y, 35, 45), fill=white)
            r = 13 if eyes == "wide" else 7
            d.ellipse(box(x, y, r, r * 1.4), fill=INK)
        elif eyes == "glow":
            d.polygon([((x + side * 40) * k, (y - 34) * k), ((x - side * 34) * k, (y + 8) * k), ((x - side * 10) * k, (y + 34) * k),
                       ((x + side * 34) * k, (y + 22) * k)], fill=(226, 18, 18, 255))
            d.ellipse(box(x + side * 4, y + 4, 7, 11), fill=INK)
        elif eyes == "arc":
            curve(x, y + 14, 34, -44, 13)
        elif eyes == "shut":
            curve(x, y, 34, 24, 12)
        elif eyes == "squint":
            line([(x + side * 34, y - 30), (x - side * 30, y), (x + side * 34, y + 30)], 13)
        elif eyes == "cross":
            line([(x - 28, y - 30), (x + 28, y + 30)], 14)
            line([(x + 28, y - 30), (x - 28, y + 30)], 14)
        elif eyes == "swirl":
            for r in (42, 27, 12):
                d.arc(box(x, y, r, r), r * 5, r * 5 + 290, fill=INK, width=9 * k)
        elif eyes == "heart":
            red = (226, 36, 76, 255)
            d.ellipse(box(x - 18, y - 12, 23, 23), fill=red)
            d.ellipse(box(x + 18, y - 12, 23, 23), fill=red)
            d.polygon([((x - 39) * k, (y - 2) * k), ((x + 39) * k, (y - 2) * k), (x * k, (y + 46) * k)], fill=red)
        elif eyes == "void":
            d.ellipse(box(x, y, 36, 56), fill=(4, 2, 6, 255))
        by = y - 74
        if brows in ("mad", "worry", "one"):
            tilt = {"worry": -30, "mad": 34, "one": (-16 if side > 0 else 12)}[brows]
            lift = {"one": -14 if side > 0 else 16, "mad": 14}.get(brows, 0)
            line([(x - side * 38, by + tilt * .6 + lift), (x + side * 40, by - tilt * .6 + lift)], 12)
        elif brows == "up":
            curve(x, by - 2, 30, -16, 9)
    x, y = 256, 344
    if mouth == "smile":
        curve(x, y - 22, 92, 62, 12)
    elif mouth == "frown":
        curve(x, y + 34, 80, -54, 12)
    elif mouth == "smallfrown":
        curve(x, y + 16, 40, -24, 11)
    elif mouth == "smirk":
        line([(x - 74, y + 4), (x - 40, y + 20), (x + 6, y + 24), (x + 52, y + 8), (x + 80, y - 26)], 12)
    elif mouth == "line":
        line([(x - 62, y + 6), (x + 62, y + 6)], 12)
    elif mouth == "wobble":
        line([(x - 70 + i * 5, y + 4 + 11 * math.sin(i * .9)) for i in range(29)], 11)
    elif mouth in ("grin", "open", "cryopen"):
        w, h = {"grin": (92, 58), "open": (92, 94), "cryopen": (72, 62)}[mouth]
        up = mouth == "cryopen"
        cy = y + 40 if up else y - 30
        a0, a1 = (180, 360) if up else (0, 180)
        d.pieslice(box(x, cy, w, h), a0, a1, fill=INK)
        d.pieslice(box(x, cy + (-6 if up else 6), w - 12, h - 14), a0, a1, fill=white if mouth == "grin" else dark)
        if mouth == "grin":
            line([(x - 70, cy + 24), (x + 70, cy + 24)], 4)
        elif mouth == "open":
            d.rounded_rectangle([(x - 68) * k, (cy + 6) * k, (x + 68) * k, (cy + 24) * k], 6 * k, fill=white)
            d.ellipse(box(x, cy + 66, 38, 16), fill=tongue)
    elif mouth == "talk":
        d.ellipse(box(x, y + 6, 44, 34), fill=INK)
        d.ellipse(box(x, y + 6, 35, 25), fill=dark)
        d.rectangle([(x - 24) * k, (y - 16) * k, (x + 24) * k, (y - 6) * k], fill=white)
    elif mouth == "o":
        d.ellipse(box(x, y + 10, 32, 46), fill=INK)
        d.ellipse(box(x, y + 10, 21, 35), fill=dark)
    elif mouth == "scream":
        d.rounded_rectangle([(x - 70) * k, (y - 46) * k, (x + 70) * k, (y + 92) * k], 52 * k, fill=INK)
        d.rounded_rectangle([(x - 46) * k, (y - 36) * k, (x + 46) * k, (y - 18) * k], 7 * k, fill=white)
        d.ellipse(box(x, y + 66, 38, 16), fill=tongue)
    elif mouth in ("teeth", "fangs"):
        d.rounded_rectangle(box(x, y + 10, 88, 40), 24 * k, fill=INK)
        if mouth == "teeth":
            d.rounded_rectangle(box(x, y + 10, 78, 30), 16 * k, fill=white)
            line([(x - 74, y + 10), (x + 74, y + 10)], 5)
            for i in (-48, -16, 16, 48):
                line([(x + i, y - 17), (x + i, y + 37)], 4)
        else:
            for i in range(-3, 4):
                for a, b in ((-22, 8), (42, 12)):
                    d.polygon([((x + i * 23 - 12) * k, (y + a) * k), ((x + i * 23 + 12) * k, (y + a) * k), ((x + i * 23) * k, (y + b) * k)],
                              fill=white)
    blue = (92, 178, 240, 235)
    if "blush" in more:
        for bx in (108, 404):
            d.ellipse(box(bx, 272, 34, 18), fill=(255, 96, 120, 110))
    if "tear" in more:
        d.ellipse(box(346, 288, 13, 17), fill=blue)
        d.polygon([(334 * k, 284 * k), (358 * k, 284 * k), (346 * k, 254 * k)], fill=blue)
    if "stream" in more:
        for bx in (192, 320):
            d.rounded_rectangle([(bx - 17) * k, 226 * k, (bx + 17) * k, 470 * k], 14 * k, fill=blue)
    if "sweat" in more:
        d.ellipse(box(420, 130, 14, 18), fill=blue)
        d.polygon([(407 * k, 126 * k), (433 * k, 126 * k), (420 * k, 94 * k)], fill=blue)
    if "vein" in more:
        for a in ((386, 70, 404, 88), (424, 70, 410, 90), (386, 116, 404, 100), (426, 116, 410, 100)):
            line([(a[0], a[1]), (a[2], a[3])], 8, (215, 40, 40, 255))
    im = ImageChops.offset(im, 0, -30 * k)                      # classic faces sit a little high on the head
    return im.resize((size, size), Image.LANCZOS)


def picture(look, mood):
    """Path of the face picture for this character and mood. Drawn once, then kept."""
    if mood not in MOODS and not os.path.exists(home("my_faces", look["id"], mood + ".png")):
        from . import Oops
        raise Oops(f'There is no mood "{mood}". Moods: {", ".join(MOODS)}.')
    for folder in (look["id"], look.get("faces") or "-"):
        for name in (mood, "calm" if mood == "talk" else mood):
            own = home("my_faces", folder, name + ".png")
            if os.path.exists(own):
                return own
    if look.get("face_picture") and mood in ("calm", "talk"):
        return home(look["face_picture"])
    folder = home("assets", "made", "faces")
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"flat2_{mood}.png")
    if not os.path.exists(path):
        part = f"{path}.{os.getpid()}.png"
        draw(mood, look).save(part)
        os.replace(part, path)
    return path
