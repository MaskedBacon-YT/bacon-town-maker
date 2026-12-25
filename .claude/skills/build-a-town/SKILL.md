---
name: build-a-town
description: Makes new places for videos, from built-in pieces or from 3D models made with Meshy or another program. Use when somebody wants a town, room or place, has .glb files, or connects Meshy.
---

# Build a town

## With their own 3D models (Meshy)

1. The models go in a folder in `my_models/`, for example `my_models/my_town/`, with clear names: `house.glb`, `lantern.glb`,
   `well.glb`. The names matter: houses, shops and towers go around the square, lanterns and lamps go next to the doors, wells,
   trees and statues stand in the middle part.
2. If you are connected to Meshy, you can make them. **Say how many credits it costs and wait for a yes before you make
   anything**: that is their money. Ask for one style for all models, "low poly, one single object, no ground", and textures. Download
   the .glb right away, because the links stop working after a while.
3. `python bacon.py place my_town --models my_models/my_town --houses 6 --light purple` builds the town and draws it from three
   sides. Look at `places/pictures/my_town.jpg` and show it.
4. Change what they don't like in `places/my_town.json`. Every thing is one line of text: `"my_models/my_town/well.glb at=-4.6,2.6
   turn=20 high=2.3"`. `at` is right and back in metres, `turn` in degrees, `high` in metres (a person is 1.65). Leave about 5 by 5
   metres around `0,0` empty for the actors. Draw it again: `python bacon.py place my_town`.

A model that looks wrong by itself (melted faces, holes) can't be fixed here. Say so, and say a new one costs credits again.

## With the built-in pieces

Copy the nearest file in `places/`, or make a new one. `python bacon.py lists` shows every piece, ground and light.

```json
{"about": "a harbour at night", "light": "night", "ground": "concrete", "view": 12,
 "things": ["shop at=-6,8 turn=10 color=#7a5b8a", "lamp_post at=3,4", "crate at=4,2", "bench at=-3,3 turn=15"],
 "scatter": ["rock count=12 from=20 to=40"],
 "lanes": [[[-8, 5], [8, 5]]], "chat_spots": [[3.5, 5, -40], [4.3, 5.4, 140]], "weather": "rain"}
```

- `lanes` are where background people walk, `chat_spots` where they stand (right, back, facing).
- A room has `"room": {"wide": 8, "deep": 6, "high": 3, "floor": "wood", "wall": "#dcc9a8"}`. The wall in front of the camera
  disappears by itself.
- `glow at=1,4,2.5` is an invisible warm light. Put one where a window or lamp of their own model should shine.
- `turn=0` looks at the camera, `90` to the right, `-90` to the left, `180` away.
