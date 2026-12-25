"""Colours, captions, weather, flashes and the final mp4. Works on the drawn frames, so a new caption style never
needs a new drawing."""
import math
import os
import random
import subprocess

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

from . import Oops, home
from .voice import ffmpeg

FONT = home("assets", "fonts", "LilitaOne-Regular.ttf")
KOREAN = home("assets", "fonts", "BlackHanSans-Regular.ttf")
WIDE_FONTS = ("/System/Library/Fonts/AppleSDGothicNeo.ttc", "C:/Windows/Fonts/malgunbd.ttf", "C:/Windows/Fonts/YuGothB.ttc",
              "C:/Windows/Fonts/Nirmala.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc")


def font(size, text=""):
    if any("\uac00" <= c <= "\ud7a3" for c in text):
        return ImageFont.truetype(KOREAN, size)
    if any(ord(c) > 0x250 and c.isalpha() for c in text):       # letters our font doesn't have (Korean, Japanese...)
        for p in WIDE_FONTS:
            if os.path.exists(p):
                return ImageFont.truetype(p, size)
        print("NOTE: no font on this computer has these letters, so the captions will be empty boxes.")
    return ImageFont.truetype(FONT, size)


_words = {}


def word_picture(word, size, color):
    key = (word, size, color)
    if key not in _words:
        f = font(size, word)
        edge = max(2, size // 9)
        a, b, c, d = f.getbbox(word, stroke_width=edge)
        im = Image.new("RGBA", (c - a + 8, int(size * 1.5)), (0, 0, 0, 0))
        dr = ImageDraw.Draw(im)
        dr.text((4 - a, edge + size // 14), word, font=f, fill=(0, 0, 0, 110), stroke_width=edge, stroke_fill=(0, 0, 0, 110))
        dr.text((4 - a, edge), word, font=f, fill=color, stroke_width=edge, stroke_fill="#17131f")
        _words[key] = im
    return _words[key]


def caption(im, phrase, t, y):
    """A short phrase; the word being spoken is yellow and a little bigger."""
    w, h = im.size
    size = int(w * .088)
    now = max((i for i, (_, a, _) in enumerate(phrase) if t >= a - .03), default=0)
    texts = [p[0].strip('"“”').upper() for p in phrase]
    row = [word_picture(x, size, "#ffffff") for x in texts]
    space = size // 7
    total = sum(p.width for p in row) + space * (len(row) - 1)
    k = min(1.0, w * .92 / total)
    x = (w - total * k) / 2
    pop = min(1.0, (t - phrase[now][1] + .03) / .10)
    for i, p in enumerate(row):
        cx, cy = x + p.width * k / 2, h * y
        grow = k
        if i == now:
            p = word_picture(texts[i], size, "#ffd23c")
            grow = k * (1.0 + .16 * math.sin(math.pi * min(1, pop) * .75) / math.sin(math.pi * .75))
        q = p.resize((max(1, int(p.width * grow)), max(1, int(p.height * grow))), Image.BILINEAR) if abs(grow - 1) > .01 else p
        im.paste(q, (int(cx - q.width / 2), int(cy - q.height / 2)), q)
        x += (row[i].width + space) * k


def weather(im, kind, t):
    w, h = im.size
    rng = random.Random(9)
    lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    if kind == "rain":
        for _ in range(170):
            x, y, v = rng.random(), rng.random(), rng.uniform(2.2, 3.2)
            px, py = (x * 1.2 - .1 - .1 * ((y + t * v) % 1.1)) * w, ((y + t * v) % 1.1) * h
            d.line([(px, py), (px - w * .008, py + h * .035)], fill=(205, 220, 240, 105), width=max(1, w // 400))
    else:
        n, speed, color = {"snow": (150, .16, (255, 255, 255, 215)), "embers": (60, -.22, (255, 160, 60, 220)),
                           "leaves": (26, .18, (215, 130, 50, 230)), "dust": (60, .02, (255, 240, 210, 90))}[kind]
        for i in range(n):
            x, y, s = rng.random(), rng.random(), rng.uniform(.5, 1.5)
            px = (x + .03 * math.sin(t * s * 2 + i)) % 1 * w
            py = ((y + t * speed * s) % 1.05) * h
            r = w * .005 * s * (1.9 if kind == "leaves" else 1)
            d.ellipse([px - r, py - r * (.5 if kind == "leaves" else 1), px + r, py + r * (.5 if kind == "leaves" else 1)], fill=color)
    im.paste(lay, (0, 0), lay)


GRADES = {  # contrast, colour, brightness, tint (r, g, b), dark edges
    "bright": (1.05, 1.08, 1.05, (1, 1, 1), .12), "film": (1.12, 1.02, 1.0, (1.02, 1.0, .98), .28),
    "dark": (1.16, .92, .90, (.96, .99, 1.06), .42), "cold": (1.1, .82, .97, (.92, 1.0, 1.1), .3),
    "warm": (1.08, 1.06, 1.03, (1.06, 1.0, .92), .2), "none": (1, 1, 1, (1, 1, 1), 0),
}
_edges = {}


def grade(im, name):
    if name not in GRADES:
        raise Oops(f'"colours" can be: {", ".join(GRADES)}.')
    con, col, bri, tint, edge = GRADES[name]
    if name == "none":
        return im
    im = ImageEnhance.Color(im).enhance(col)
    lut = []
    for k in tint:
        for v in range(256):
            x = v / 255 * bri * k
            x = x + (con - 1) * (x - .5) * (1 - abs(2 * min(1, x) - 1)) * 2
            lut.append(int(max(0, min(255, x * 255))))
    im = im.point(lut)
    key = (im.size, edge)
    if key not in _edges:
        w, h = im.size
        yy, xx = np.mgrid[0:h // 4, 0:w // 4]
        r = np.hypot((xx / (w / 4) - .5) * 1.5, (yy / (h / 4) - .5) * 1.7)
        mask = (np.clip((r - .45) / .75, 0, 1) ** 1.6 * edge * 255).astype(np.uint8)
        _edges[key] = Image.fromarray(mask).resize(im.size, Image.BICUBIC)
    im.paste((8, 4, 18), (0, 0), _edges[key])
    return im


def polish(im, story, t, size, captions):
    sc = next((s for s in reversed(story.scenes) if t >= s.start - 1e-6), story.scenes[0])
    if im.size != size:
        im = im.resize(size, Image.LANCZOS)
        if size[0] >= 1000:
            im = im.filter(ImageFilter.UnsharpMask(2.2, 55, 2))
    im = grade(im, sc.raw.get("colours", story.raw.get("colours", "film")))
    kind = sc.raw.get("weather", sc.place.get("weather"))
    if kind and kind != "none":
        weather(im, kind, t)
    for f in sc.flashes:
        k = t - sc.start - f
        if 0 <= k < .3:
            im = Image.blend(im, Image.new("RGB", im.size, "white"), .9 * (1 - k / .3) ** 2)
    if captions is not None:
        now = None
        for row in captions:
            if row[0][1] - .03 <= t < row[-1][2] + .22:
                now = row
        if now:
            caption(im, now, t, float(story.raw.get("caption_height", .72)))
    return im


def make_video(story, frames, fps, sound, out, size=(1080, 1920)):
    """frames = the picture files of the whole video, in order."""
    from concurrent.futures import ThreadPoolExecutor
    caps = story.captions() if story.raw.get("captions", True) else None
    tmp = out + ".part.mp4"
    cmd = [ffmpeg(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{size[0]}x{size[1]}", "-r", str(fps),
           "-i", "-", "-i", sound, "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-shortest",
           "-movflags", "+faststart", tmp]
    run = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    def one(i):
        with Image.open(frames[i]) as im:
            return polish(im.convert("RGB"), story, i / fps, size, caps).tobytes()
    with ThreadPoolExecutor(os.cpu_count() or 2) as pool:
        step = 24
        for a in range(0, len(frames), step):
            for data in pool.map(one, range(a, min(len(frames), a + step))):
                run.stdin.write(data)
    run.stdin.close()
    if run.wait():
        raise Oops("Joining the pictures and the sound failed.")
    os.replace(tmp, out)


def sheet(pictures, path, across=6, width=270):
    """Many small pictures on one page. pictures = [(image, label)]"""
    h = int(width * 16 / 9) if pictures[0][0].height > pictures[0][0].width else \
        int(width * pictures[0][0].height / pictures[0][0].width)
    rows = math.ceil(len(pictures) / across)
    page = Image.new("RGB", (across * (width + 8) + 8, rows * (h + 40) + 8), "#15131c")
    d = ImageDraw.Draw(page)
    for i, (im, label) in enumerate(pictures):
        x, y = 8 + (i % across) * (width + 8), 8 + (i // across) * (h + 40)
        page.paste(im.convert("RGB").resize((width, h), Image.LANCZOS), (x, y))
        d.text((x + 3, y + h + 5), label[:34], font=font(17, label), fill="#f3ead6")
    page.save(path, quality=88)


def cover(im, text, path):
    """The picture people see before they click."""
    im = grade(im.convert("RGB").resize((1080, 1920), Image.LANCZOS), "film")
    rows, row = [], ""
    for w in text.upper().split():
        if row and len(row + " " + w) > 11:
            rows.append(row)
            row = w
        else:
            row = (row + " " + w).strip()
    rows.append(row)
    y = 150
    for i, r in enumerate(rows):
        size = 250
        while font(size, r).getlength(r) > 960:
            size -= 6
        p = word_picture(r, size, "#ffd23c" if i == len(rows) - 1 else "#ffffff")
        im.paste(p, ((1080 - p.width) // 2, y), p)
        y += int(size * 1.08)
    im.save(path)
