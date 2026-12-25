"""Turns a folder of 3D models (for example from Meshy) into a town you can film in."""
import json
import math
import os
import random

from . import Oops, home
from .build import model, reset

BIG = ("house", "home", "shop", "tower", "school", "bank", "bakery", "church", "castle", "inn", "hut", "cottage", "clinic", "police",
       "building", "tavern", "barn", "mill")
LIGHTS = ("lantern", "lamp", "torch", "candle")
MIDDLE = ("well", "fountain", "statue", "tree", "cart", "stall")


def build_town(name, folder, houses=6, light="purple"):
    """Houses in a ring around an open square, a lamp next to every house, one big thing on the left."""
    base = folder if os.path.isdir(folder) else home(folder)
    if not os.path.isdir(base):
        base = home("my_models", folder)
    if not os.path.isdir(base):
        raise Oops(f'I can\'t find the folder "{folder}". Put the model files in my_models.')
    files = sorted(f for f in os.listdir(base) if f.lower().endswith((".glb", ".gltf", ".fbx", ".obj")))
    if not files:
        raise Oops(f'There are no model files (.glb) in "{folder}".')
    inside = os.path.relpath(base, home())
    reset()
    big, lamps, middle, small = [], [], [], []
    for f in files:
        _, size = model(os.path.join(inside, f))
        low = f.lower()
        kind = big if any(k in low for k in BIG) else lamps if any(k in low for k in LIGHTS) else \
            middle if any(k in low for k in MIDDLE) else small
        kind.append((os.path.join(inside, f).replace("\\", "/"), size.x / size.z, size.y / size.z))
    rng = random.Random(len(files))
    things = []
    n = max(3, houses)
    tall = 6.4
    ring = 10.5
    for i in range(n if big else 0):
        # The camera stands at the front (-y), so most houses go to the back and the sides.
        a = math.radians(-20 + 220 * i / (n - 1))
        x, y = math.cos(a) * ring * 1.05, math.sin(a) * ring
        path, wide, deep = big[i % len(big)]
        turn = math.degrees(math.atan2(-x, y)) + rng.uniform(-9, 9)
        h = tall * rng.uniform(.92, 1.12)
        things.append(f"{path} at={x:.2f},{y:.2f} turn={turn:.0f} high={h:.1f}")
        if lamps:
            r = math.radians(turn)
            side, front = wide * h * .5 + .35, deep * h * .5 + .5
            lx = x + math.cos(r) * side + math.sin(r) * front
            ly = y + math.sin(r) * side - math.cos(r) * front
            path, wide, _ = lamps[i % len(lamps)]
            up = 3.0 if wide < .4 else 1.3                      # a lamp post, or a lantern you could carry
            things.append(f"{path} at={lx:.2f},{ly:.2f} turn={turn:.0f} high={up}")
            things.append(f"glow at={lx:.2f},{ly:.2f},{up * .77:.1f}")
    for i in range(3 if big else 0):                            # and some behind the camera, for shots the other way
        a = math.radians(225 + 45 * i)
        x, y = math.cos(a) * 19, math.sin(a) * 19
        path, *_ = big[(i + 1) % len(big)]
        things.append(f"{path} at={x:.2f},{y:.2f} turn={math.degrees(math.atan2(-x, y)):.0f} high={tall:.1f}")
    for i, (path, *_) in enumerate(middle):
        x, y = [(-4.6, 2.6), (4.8, 2.8), (-5.2, -3.2), (5.4, -3.4)][i % 4]
        things.append(f"{path} at={x},{y} turn={rng.randrange(-25, 25)} high={3.6 if 'tree' in path else 2.3}")
    for i, (path, *_) in enumerate(small):
        x, y = [(3.4, 5.4), (-3.2, 5.8), (6.2, 4.2), (-6.4, .4), (6.4, -.6), (-2.1, 6.6)][i % 6]
        things.append(f"{path} at={x},{y} turn={rng.randrange(360)} high=1")
    data = {"about": f"a town built from {inside}", "light": light, "ground": "stone", "view": 15, "things": things,
            "scatter": ["pine count=30 from=26 to=50 high=8", "mountain count=8 from=95 to=125 high=30 front=0"],
            "lanes": [[[-7, 4.2], [7, 4.2]]], "chat_spots": [[2.6, 5.2, 40], [3.5, 5.7, -60], [-2.2, 5.4, 30], [-1.3, 5.9, -70]]}
    with open(home("places", name + ".json"), "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1)
