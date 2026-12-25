---
name: dress-a-character
description: Makes or changes characters - hair, clothes, faces, Roblox items by ID, a Roblox player's outfit, or somebody's own 3D character. Use when somebody wants a new character, their own avatar, or gives a Roblox item link or number.
---

# Dress a character

See everybody: `python bacon.py people --picture`, then look at `characters/people.jpg`. Every command below draws the character too, so
look at that picture before you say it is done.

The built-in characters have a `"roblox"` part in their file: hair, shirt and pants that setup fetched from Roblox. `"hair_color"` gives
that hair another colour. Characters in simple clothes and drawn hair mean the download is missing: `python bacon.py dress`.

**Mix and match**
```
python bacon.py person coach --like otis --hair short:#222222 --top jacket:#2f6fb2:#ffffff --extras cap:#c8433b,beard:#222222
```
- skin: light, fair, tan, brown, dark, yellow, green, blue, grey, or a colour like `#cf9468`
- hair: strips, short, spiky, bob, long, ponytail, pigtails, bun, curly, mohawk, bald
- top: plain, stripes, hoodie, suit, jacket, apron, overalls, badge, robe, coat (kind:colour:second colour)
- bottom: long, short, skirt, bare
- extras: mask, glasses, headset, cap, beanie, tophat, crown, chefhat, hood, scarf, backpack, beard, bow, horns, cape, ears, medal
- their own pictures: `--shirt file.png --pants file.png` (Roblox clothing pictures, 585 x 559), `--logo`, `--face`
- `--top-from`, `--bottom-from`, `--hair-from` take over parts of another character

**Roblox items by ID**
```
python bacon.py item bacon 607702162 144075659
python bacon.py item me --copy-user SomePlayerName
```
The ID is the number in the item's web address. Hats, hair, faces, shirts, pants, T-shirts and accessories work. Items made by the
Roblox account itself work right away. Items made by other players need the person's own free key: help them with
`ROBLOX_ITEMS.md`. Tell them plainly when something doesn't work, the program says why. **Never ask for a Roblox password or login
cookie, and never let them paste a key into the chat.**

Items keep belonging to Roblox and the people who made them. Don't put the folder `assets/roblox` online or in a zip for others.

**Their own 3D character**
Roblox Studio: right-click the character, Export Selection, save the .obj with its .mtl and pictures in `my_models/me/`. Then
`python bacon.py person me --model my_models/me/me.obj`. If it looks away from the camera, add `--turn 180`. If it is white, the
pictures or the .mtl file are missing. A figure made of one single piece (most Meshy characters) can hop, lean and fall, but can't bend
arms or legs, so tell them that.

**Own faces:** pictures in `my_faces/<character>/<mood>.png`.
