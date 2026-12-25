"""The part that talks to Blender. Started by the other commands; it reads one job from standard input."""
import json
import os
import shutil
import sys

from . import Oops, home


def one_scene(raw_place, light=None, stand=None, cast=None, people=0):
    """A tiny one-line story, for pictures of places and people."""
    from .story import Scene, Line, guess_timing
    from types import SimpleNamespace as NS
    raw = {"place": raw_place, "stand": stand or {}, "people": people, "lines": [{"say": "Hello."}]}
    if light:
        raw["light"] = light
    g = guess_timing("Hello there town.")
    return Scene(NS(raw={"cast": cast or {}}), 0, raw, [Line({"say": "", "do": [], "shots": ["place"]}, 0, g["words"], 2.0)], 0)


def main(job):
    from . import stage
    from .story import Story
    say = print
    if job["do"] in ("draw", "stills", "check"):
        st = Story(job["story"])
    if job["do"] == "draw":
        last = (None, None)
        for number, folder, frames in job["jobs"]:
            sc = st.scenes[number]
            keep = last[1] if last[0] == number else None
            last = (number, stage.draw(sc, {f: f / job["fps"] for f in frames}, folder, job["quality"], job["engine"], stage=keep) or keep)
    elif job["do"] == "stills":
        for number, folder, times in job["jobs"]:
            stage.draw(st.scenes[number], dict(enumerate(times)), folder, job["quality"], job["engine"])
    elif job["do"] == "check":
        found = []
        for sc in st.scenes:
            for tag, where, text in stage.Set(sc).inspect():
                at = f"scene {sc.number + 1}, " + (f"shot {where + 1} ({sc.start + sc.shots[where]['t']:.1f}s)" if isinstance(where, int)
                                                   else f"{sc.start + where:.1f}s")
                found.append((tag, 0, f"{at}: {text}"))
        say("ANSWER " + json.dumps(found))
    elif job["do"] == "town":
        from .towns import build_town
        build_town(job["name"], job["models"], job["houses"], job["light"])
    elif job["do"] == "place":
        from PIL import Image
        from .finish import grade, sheet
        rows = []
        from .story import load_json
        hx, hy = load_json(home("places", job["place"] + ".json"), "the place").get("free_floor", [0, 0])
        sc = one_scene(job["place"], job.get("light"), {"Bacon": [hx, hy, "camera"], "Remy": [hx + 1.2, hy + .2, "camera"]},
                       {"Bacon": "bacon", "Remy": "remy"}, 3)
        room = "room" in sc.place
        views = [("from the front", 12, 7), ("from the side", -48, 9), ("from above", 20, 50)]
        sc.shots = [dict(t=i, end=i + 1, kind="place", on=[], move="still", **{"from": a, "up": u}) for i, (_, a, u) in enumerate(views)]
        if not room:
            sc.shots[2]["wide"] = sc.place.get("view", 11) * 2.2
        st = stage.Set(sc)
        folder = home("assets", "made", f"place{os.getpid()}")
        os.makedirs(folder, exist_ok=True)
        for i, (label, *_) in enumerate(views):
            f = os.path.join(folder, f"{i:05d}.png")
            if os.path.exists(f):
                os.remove(f)
        st.go(.2)
        stage.ready_engine("good", job["engine"], (480, 640))
        st.shape = 3 / 4
        import bpy
        for i, (label, *_) in enumerate(views):
            t = i + .5
            st.go(.2)
            st._place_shot(sc.shots[i])
            st.shoot(t)
            bpy.context.scene.render.filepath = os.path.join(folder, f"{i:05d}.png")
            os.makedirs(folder, exist_ok=True)
            bpy.ops.render.render(write_still=True)
            rows.append((Image.open(os.path.join(folder, f"{i:05d}.png")).convert("RGB"), label))
        w, h = rows[0][0].size
        page = Image.new("RGB", (w * 3 + 16, h))
        for i, (im, _) in enumerate(rows):
            page.paste(grade(im, "film"), (i * (w + 8), 0))
        page.save(job["out"], quality=90)
        shutil.rmtree(folder, ignore_errors=True)
    elif job["do"] == "people":
        import bpy
        from PIL import Image
        from .finish import grade, sheet
        rows = []
        folder = home("assets", "made", f"people{os.getpid()}")
        os.makedirs(folder, exist_ok=True)
        names = job["names"]
        per = 1 if len(names) == 1 else 6
        for i in range(0, len(names), per):
            some = names[i:i + per]
            if per == 1:
                stand = {"a": [-.75, 0, -25], "b": [.75, 0, 160]}
                cast = {"a": some[0], "b": some[0]}
            else:
                stand = {f"p{j}": [(j - (per - 1) / 2) * 1.15, 0, "camera"] for j in range(len(some))}
                cast = {f"p{j}": n for j, n in enumerate(some)}
            sc = one_scene("blank", "day", stand, cast)
            s = stage.Set(sc)
            s.shape = 1.8 if per > 1 else 1.0
            stage.ready_engine("good", job["engine"], (1260, 700) if per > 1 else (700, 700))
            sc.shots = [dict(t=0, end=2, kind="place", on=[], move="still", wide=7.2 if per > 1 else 3.1, up=6, **{"from": 0})]
            sc.shots[0]["lens"] = 30
            s._place_shot(sc.shots[0])
            shot = sc.shots[0]
            shot["track"][0][1].z, shot["track"][0][1].y = 1.0, 0
            s.go(.3)
            s.shoot(.3)
            f = os.path.join(folder, f"{i}.png")
            bpy.context.scene.render.filepath = f
            bpy.ops.render.render(write_still=True)
            rows.append((Image.open(f).convert("RGB"), "      ".join(some)))
        if per == 1:
            rows[0][0].save(job["out"], quality=92)
        else:
            sheet(rows, job["out"], across=1, width=1260)
            from PIL import ImageDraw
            from .finish import font
            page = Image.open(job["out"]).convert("RGB")
            d = ImageDraw.Draw(page)
            for r, i in enumerate(range(0, len(names), per)):
                d.rectangle([0, 8 + r * 740 + 700, 1280, 8 + r * 740 + 740], fill="#15131c")
                for j, n in enumerate(names[i:i + per]):
                    d.text((8 + 1260 * (.5 + (j - 2.5) * 1.15 / 7.2), 8 + r * 740 + 716), n, font=font(26), fill="#ffd23c", anchor="mm")
            page.save(job["out"], quality=90)
        shutil.rmtree(folder, ignore_errors=True)


if __name__ == "__main__":
    try:
        main(json.loads(sys.stdin.read()))
    except Oops as e:
        print("OOPS " + str(e).replace("\n", " "), flush=True)
        sys.exit(2)
