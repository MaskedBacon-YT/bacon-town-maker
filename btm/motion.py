"""How bodies move.

Every joint angle is a "dial". Moves only say where a dial should be at a time (`Puppet.set`). The dials then chase
those targets like a weight on a rubber band (a second-order filter), which gives the bounce, the overshoot and the
follow-through for free. Walking, breathing and repeated motions are added on top.

World: metres, z is up. A person with facing 0 looks toward -y, where the camera normally stands.
Angles are degrees. "swing" forward is +, "out" away from the body is +, bends are +.
"""
import math

import numpy as np

RATE = 60
SIDES = ("L", "R")
DIALS = ["hip", "tip", "roll", "crouch", "lean", "twist", "side", "nod", "look", "tilt", "size", "fat"]
for _s in SIDES:
    DIALS += [f"arm{_s}", f"out{_s}", f"turn{_s}", f"elbow{_s}", f"leg{_s}", f"split{_s}", f"knee{_s}"]
DIALS += ["facing", "lift"]
INDEX = {d: i for i, d in enumerate(DIALS)}
REST = {d: 0.0 for d in DIALS}
REST.update(hip=1.0, size=1.0, fat=1.0, outL=4.0, outR=4.0, elbowL=8.0, elbowR=8.0)

# speed (Hz), damping (1 = no bounce), eagerness (>1 jumps ahead, <0 winds up first)
FEEL = {d: (4.2, 0.55, 1.0) for d in DIALS}
FEEL.update({"look": (3.6, 0.6, 0.6), "nod": (3.6, 0.5, 0.6), "tilt": (3.2, 0.5, 0.5), "facing": (3.4, 0.75, 0.8),
             "tip": (4.5, 0.85, 1.0), "hip": (4.5, 0.75, 1.0), "size": (3.0, 0.4, 1.0), "fat": (3.0, 0.4, 1.0),
             "lift": (5.0, 1.0, 1.0), "lean": (3.6, 0.55, 0.8)})

GAITS = {  # metres per second, step length, leg swing, arm swing, knee, bounce, lean
    "walk": (1.7, 0.62, 30, 28, 30, 0.035, 4),
    "run": (4.6, 1.15, 52, 62, 75, 0.09, 16),
    "sneak": (0.9, 0.42, 24, 8, 48, 0.02, 20),
    "limp": (0.9, 0.45, 20, 10, 18, 0.06, 12),
    "scurry": (3.4, 0.5, 38, 46, 50, 0.05, 10),
    "march": (1.6, 0.6, 46, 40, 60, 0.05, 0),
    "stomp": (1.3, 0.7, 34, 18, 40, 0.07, 6),
}


def smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def heading(dx, dy):
    """The facing that looks along (dx, dy)."""
    return math.degrees(math.atan2(dx, -dy))


def forward(deg):
    a = math.radians(deg)
    return math.sin(a), -math.cos(a)


class Puppet:
    """One moving body in one scene. Times are seconds from the start of the scene."""

    def __init__(self, name, look, x=0.0, y=0.0, facing=0.0, extra=False):
        self.name, self.look, self.extra = name, look, extra
        self.start = (x, y, facing)
        self.targets = {d: [(-9.0, REST[d], 0.0)] for d in DIALS}
        self.targets["facing"] = [(-9.0, facing, 0.0)]
        self.trips = []            # (t0, t1, (x0, y0), (x1, y1), gait or "slide")
        self.faces = [(-9.0, "calm")]
        self.shown = [(-9.0, True)]
        self.items = []            # (t0, t1, item, hand)
        self.outfits = [(-9.0, look)]
        self.loops = []            # (t0, t1, dial, size, beats per second, phase)
        self.still = []            # (t0, t1) no breathing: asleep, frozen, dead
        self.busy = []             # (t0, t1, label)
        self.seated = [(-9.0, False)]   # sitting or lying: poses then leave the legs alone
        self.baked = None

    # ---- writing -------------------------------------------------------------------------------------------------
    def set(self, t, ramp=0.07, **dials):
        """Aim dials at new values at time t. `arms`, `outs`, `elbows`, `legs`, `knees`, `splits` set both sides."""
        both = {"arms": "arm", "outs": "out", "turns": "turn", "elbows": "elbow", "legs": "leg", "knees": "knee",
                "splits": "split"}
        rests = self.resting(t)
        for key, value in dials.items():
            if rests and key.rstrip("sLR") in ("leg", "knee", "split", "crouch", "hip", "tip"):
                continue
            names = [both[key] + s for s in SIDES] if key in both else [key]
            for n in names:
                row = self.targets[n]
                while len(row) > 1 and row[-1][0] > t + 1e-6 and row[-1][0] - t < 0.02:
                    row.pop()
                row.append((t, float(value), max(ramp, 1e-3)))
                row.sort(key=lambda k: k[0])
        self.baked = None

    def resting(self, t):
        return max((k for k in self.seated if k[0] <= t + 1e-6), key=lambda k: k[0])[1]

    def aimed(self, dial, t):
        value = self.targets[dial][0][1]
        for t0, v, _ in self.targets[dial]:
            if t0 <= t + 1e-6:
                value = v
        return value

    def relax(self, t, *groups, ramp=0.16):
        """Let go: back to standing at ease. No groups = everything except where the body faces."""
        pick = {"arms": ("arm", "out", "turn", "elbow"), "legs": ("leg", "split", "knee", "crouch"),
                "head": ("nod", "look", "tilt"), "body": ("lean", "twist", "side", "hip", "tip", "roll", "lift")}
        stems = sum((pick[g] for g in (groups or pick)), ())
        for d in DIALS:
            if d.rstrip("LR") in stems or d in stems:
                self.set(t, ramp, **{d: REST[d]})

    def turn_to(self, t, facing, ramp=0.12):
        now = self.aimed("facing", t)
        self.set(t, ramp, facing=now + (facing - now + 180) % 360 - 180)

    def face(self, t, name):
        self.faces.append((t, name))
        self.faces.sort(key=lambda k: k[0])

    def loop(self, t0, t1, dial, size, speed, phase=0.0):
        self.loops.append((t0, t1, dial, size, speed, phase))

    def go(self, t0, x, y, gait="walk", seconds=None, turn=True):
        """Travel to (x, y). Returns the arrival time."""
        for i, (a, b, p, q, g) in enumerate(self.trips):      # interrupt a trip that is still going
            if a < t0 < b:
                self.trips[i] = (a, t0, p, self.where(t0), g)
        self.trips = [k for k in self.trips if k[0] < t0]
        x0, y0 = self.where(t0)
        gap = math.hypot(x - x0, y - y0)
        if gap < 0.03:
            return t0
        seconds = seconds or gap / GAITS.get(gait, GAITS["run"])[0]
        self.trips.append((t0, t0 + seconds, (x0, y0), (x, y), gait))
        if turn:
            self.turn_to(max(0, t0 - 0.03), heading(x - x0, y - y0), 0.1)
        if gait in GAITS:
            self.set(t0, 0.1, lean=GAITS[gait][6])
            self.set(t0 + seconds, 0.06, lean=-3)
            self.set(t0 + seconds + 0.12, 0.1, lean=0)
        return t0 + seconds

    # ---- reading -------------------------------------------------------------------------------------------------
    def where(self, t):
        x, y = self.start[:2]
        for t0, t1, p, q, gait in self.trips:
            if t < t0:
                break
            u = min(1.0, (t - t0) / max(1e-6, t1 - t0))
            if gait == "slide":
                u = 1 - (1 - u) ** 2.2
            else:                                              # short speed-up and slow-down, steady in the middle
                r = min(0.25, 0.18 / max(0.2, t1 - t0))
                u = (u * u / (2 * r) if u < r else u - r / 2 if u < 1 - r else 1 - r - (1 - u) ** 2 / (2 * r)) / (1 - r)
            x, y = p[0] + (q[0] - p[0]) * u, p[1] + (q[1] - p[1]) * u
        return x, y

    def trip_at(self, t):
        for trip in self.trips:
            if trip[0] <= t < trip[1] and trip[4] in GAITS:
                return trip
        return None

    @staticmethod
    def _last(rows, t):
        value = rows[0][1]
        for t0, v in rows:
            if t0 <= t + 1e-6:
                value = v
        return value

    def face_at(self, t):
        return self._last(self.faces, t)

    def visible(self, t):
        return self._last(self.shown, t)

    def outfit_at(self, t):
        return self._last(self.outfits, t)

    def items_at(self, t):
        held = {}
        for t0, t1, item, hand in self.items:
            if t0 <= t < t1:
                held[hand] = item
        return held

    def bake(self, seconds):
        """Run the rubber bands for the whole scene."""
        steps = int((seconds + 0.5) * RATE) + 2
        times = np.arange(steps) / RATE
        goal = np.zeros((steps, len(DIALS)))
        for d, i in INDEX.items():
            rows = self.targets[d]
            now = np.full(steps, rows[0][1])
            for t0, v, ramp in rows[1:]:
                k = np.clip((times - t0) / ramp, 0, 1)
                now = now + (v - now) * k
            goal[:, i] = now
        f = np.array([FEEL[d][0] for d in DIALS])
        z = np.array([FEEL[d][1] for d in DIALS])
        r = np.array([FEEL[d][2] for d in DIALS])
        w = 2 * math.pi * f
        dt = 1 / RATE / 2
        a, b, c = 2 * z / w, 1 / (w * w), r * z / w
        pos, vel, prev = goal[0].copy(), np.zeros(len(DIALS)), goal[0].copy()
        out = np.zeros_like(goal)
        for n in range(steps):
            speed = (goal[n] - prev) * RATE
            prev = goal[n].copy()
            for _ in range(2):
                vel = vel + dt * (goal[n] + c * speed - pos - a * vel) / b
                pos = pos + dt * vel
            out[n] = pos
        self.baked = out
        return out

    def pose(self, t):
        """All dials at time t, with walking, loops and breathing mixed in, plus x, y and the step bounce."""
        k = max(0.0, t * RATE)
        i = min(int(k), len(self.baked) - 2)
        row = self.baked[i] + (self.baked[i + 1] - self.baked[i]) * min(1.0, k - i)
        p = {d: float(row[n]) for d, n in INDEX.items()}
        p["x"], p["y"] = self.where(t)
        p["bob"] = 0.0
        trip = self.trip_at(t)
        if trip:
            t0, t1, a, b, gait = trip
            _, step, leg, arm, knee, bob, _ = GAITS[gait]
            here = self.where(t)
            phase = math.pi * math.hypot(here[0] - a[0], here[1] - a[1]) / (step * self.look_height() / 1.7)
            power = smooth((t - t0) / 0.12) * smooth((t1 - t) / 0.12)
            held = self.items_at(t)
            for s, sign in (("L", 1), ("R", -1)):
                w = math.sin(phase) * sign
                p["leg" + s] += leg * w * power
                p["knee" + s] += knee * max(0.0, math.cos(phase) * sign) * power + 6 * power
                if s not in held and p["arm" + s] < 45:
                    p["arm" + s] += -arm * w * power
                    p["elbow" + s] += (55 if gait in ("run", "scurry") else 12) * power
            p["bob"] = bob * abs(math.cos(phase)) * power
            p["twist"] += 7 * math.sin(phase) * power
            if gait == "limp":
                p["side"] += 9 * math.sin(phase) * power
        for t0, t1, dial, size, speed, phase in self.loops:
            if t0 <= t <= t1:
                power = smooth((t - t0) / 0.1) * smooth((t1 - t) / 0.1)
                p[dial] += size * power * math.sin(2 * math.pi * (speed * (t - t0) + phase))
        if not any(a <= t < b for a, b in self.still):
            seed = sum(map(ord, self.name)) % 17
            slow = math.sin(t * 2.3 + seed)
            p["lean"] += 0.9 * slow
            p["nod"] += 1.3 * math.sin(t * 1.7 + seed * 2)
            p["look"] += 2.2 * math.sin(t * 0.9 + seed)
            p["armL"] += 1.6 * slow
            p["armR"] -= 1.4 * math.sin(t * 2.1 + seed)
        bend = max(0.0, p["crouch"]) * 62                      # feet stay planted while the hips go down
        for s in SIDES:
            p["leg" + s] += bend
            p["knee" + s] += 2 * bend
        p["drop"] = 1 - math.cos(math.radians(bend))
        return p

    def look_height(self):
        return float(self.look.get("height", 1.6)) if isinstance(self.look, dict) else 1.6
