# How a story file works

One video = one file: `stories/<name>/story.json`. A complete example is `stories/one_candle/story.json`.

```json
{
 "title": "One Candle",
 "voice": "story", "speed": 14, "music": "scary", "colours": "film",
 "cover": {"scene": 1, "at": "@someone", "text": "NEVER BLOW IT OUT"},
 "cast": {"Bacon": "bacon", "Remy": "remy"},
 "scenes": [
  {"place": "forest", "light": "night",
   "stand": {"Bacon": [-0.5, 0.4, "Remy"], "Remy": [0.8, 0.5, "Bacon"]},
   "faces": {"Bacon": "sad"},
   "lines": [
    {"say": "Every year, Remy baked him a secret cake.",
     "do": ["Remy hide_item cake", "Remy reveal @cake-0.3", "Bacon hop @cake mood=joy"],
     "shots": ["two Bacon Remy", "item Remy @cake"]}
   ]}
 ]
}
```

## The whole video

| key | what |
|---|---|
| `voice`, `speed` | who tells the story, and how many percent faster than normal |
| `voice_maker` | `free` (needs internet), `offline`, `elevenlabs`, `fish` (the last two need a key and cost money) |
| `music`, `music_loud` | calm, happy, tense, sad, scary, epic or none; loudness, normal is 0.16 |
| `colours` | bright, film, dark, cold, warm, none. Also possible for one scene |
| `captions`, `caption_height` | `false` turns captions off; 0 is the top of the picture, 1 the bottom, normal is 0.72 |
| `cast` | the name in this story, then the character file. Actions use the name on the left |
| `cover` | which scene, which moment, which words |

## A scene

| key | what |
|---|---|
| `place`, `light` | a file from `places/`, and a light |
| `stand` | who is here: `[right, back, facing]` in metres. `0,0` is the middle, a person is 1.65 high. Facing is a name, `camera`, `left`, `right`, `away`, or degrees (0 = to the camera, 90 = right). Keep people 1.3 to 1.6 apart |
| `faces` | the mood somebody has when the scene starts |
| `people` | number of townspeople in the background. They walk or chat by themselves |
| `crowd` | a group right behind somebody: `{"behind": "Bacon", "count": 20}` |
| `things` | extra scenery only here: `["bench at=2,3 turn=-20"]` |
| `passing` | something that drives past: `["bus from=-20,-7 to=20,-7 seconds=3 @bus"]` |
| `weather` | rain, snow, leaves, embers, dust or none |

## A line

| key | what |
|---|---|
| `say` | one or two sentences for the narrator. `""` with `"seconds": 1.5` is a silent moment |
| `do` | actions, see below |
| `shots` | pictures, see below. Leave it out and the program chooses |
| `sounds` | extra sounds: `["bell @midnight loud=0.8"]` |
| `wait` | silence after the line, in seconds |
| `voice`, `speed` | another voice for only this line |
| `not_shown` | words that `check` should not complain about, because you leave them out on purpose |

## When: the @ sign

`@cake` when the narrator says "cake" · `@cake#2` the second time · `@cake-0.3` a bit earlier · `@cake+0.5` a bit later ·
`@1.2` seconds into the line · `@end` · nothing = the start of the line.

## Actions: `"Name move option=... @when"`

`everyone`, `crowd` (the background people) and `all` also work as a name. `mood=` changes the face at the same moment. `to=` is somebody's
name, or a spot like `2,0.5`.

- **Getting around:** `walk run sneak limp scurry march stomp` (`to=`, `by=2` metres straight on, `near=1.2` how close to stop,
  `seconds=`), `dash`, `turn to=Mum`, `look to=Mum` or `look side=left`, `jump to= high=0.7`, `hop times=2`, `follow to=Remy`,
  `ride on=bike to=5,0` (or skateboard), `fly` / `float high=1.2`, `land`, `sink`
- **Hits and falls:** `punch uppercut kick slap push` (`to=`), `hurt`, `block`, `dodge`, `thrown by=2.5`, `knockback`, `fall way=back`,
  `faint`, `trip`, `getup`
- **Resting:** `sit on=chair` (chair, bench, sofa, bed, swings; without `on` on the floor), `stand`, `lie on=bed`, `sleep on=bed`,
  `kneel`
- **Things in hands:** `hold candle`, `hide_item candle` (behind the back) and later `reveal`, `drop`, `give to=Mum item=letter`,
  `throw item=ball to=Remy`, `eat apple`, `drink cup`, `read book`, `blow` (puts out a candle, cake or lantern; `to=Remy` when somebody
  else holds it), `photo`, `selfie`
- **Feelings:** `shock scared cheer think shrug beg cower facepalm guard power laugh cry scream tremble`, `laugh evil=yes`,
  `pose sad` (any pose from the list), `face smug` (only the face)
- **With others:** `talk`, `wave`, `point to=Remy`, `nod`, `shake_head`, `clap`, `dance`, `hug to=Mum`, `highfive to=Mum`,
  `grab to=Mum`, `knock`
- **Strange things:** `vanish`, `appear`, `become look=mum_old` (turn into another character), `grow`, `shrink`, `inflate`, `freeze`
- `repeat dial=armR size=25 hold=2` stirs, saws, hammers. `relax` stops whatever somebody was doing. Most of them take `hold=` in
  seconds.

## Pictures: `"kind Name option=... @when"`

`wide full medium close face` from far to near · `low` looks up, `high` looks down, `top` from above · `two Bacon Remy`, `group` ·
`over Bacon Remy` over Bacon's shoulder at Remy · `behind` · `side` · `follow` walks along · `item Remy` what Remy holds · `place` the whole
place. A piece of scenery works too: `close well`.

Options: `from=-40` side to look from (0 = straight at the face) · `move=push`, `pull`, `orbit`, `crash`, `still` · `tilt=8` crooked ·
`lens=60` wider · `stay=3` keep it longer.

The camera looks for a free view by itself. `python bacon.py check <name>` says when it can't find one.

## All words

`python bacon.py lists`
