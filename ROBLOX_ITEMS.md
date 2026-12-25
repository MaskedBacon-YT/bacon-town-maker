# Put Roblox items on your character

Say to Claude: **"Put Roblox item 607702162 on Bacon."**

The ID is the number in the item's web address: roblox.com/catalog/**607702162**/Roblox-Baseball-Cap

## The clothes your characters already have

Setup fetches 30 pieces of hair and clothing for the built-in characters, straight from Roblox to your computer. All of them were made by
the Roblox account. If that fails, the characters wear simple clothes from this program, and `python bacon.py dress` tries again.

## What works

| | |
|---|---|
| works | hats, hair, face, neck, shoulder, front, back and waist accessories, classic faces, shirts, pants, T-shirts |
| doesn't work | bundles, bodies and heads, 3D (layered) clothing, moving faces, emotes, gear, and a few items in Roblox's newest file format |

**Items made by the Roblox account itself work right away.** Many old hats and faces are made by it.

**Items made by other players need your own free key,** because Roblox doesn't give those files to programs without one.

## Make your free key

A key is not your password. It can only do what you tick, and you can delete it whenever you want.

1. Go to create.roblox.com/dashboard/credentials and sign in.
2. Click **Create API Key** and give it a name.
3. At **Access Permissions** choose the API system **legacy-asset**, add it, and tick **manage**.
4. At **Security** add your own internet address to the accepted IP addresses. Search for "what is my IP" to find it.
5. Save, and copy the key. Roblox shows it only once.
6. Open the file `keys.env` in this folder with Notepad or TextEdit. Paste the key after `ROBLOX_API_KEY=` and save.

Never paste the key into a chat, and don't show it in a video. When your internet address changes, Roblox refuses the key: add the new
address on the same page. Some items can still be refused, because Roblox decides that for each item.

## Copy what a player wears

Say: **"Make a character that wears what the player SomeName wears."** Pieces that can't be used are skipped and Claude tells you which.

## Be careful

- **Never give your Roblox password or a login cookie (`.ROBLOSECURITY`) to any program or person.** This program never asks for it.
- The items belong to Roblox and the people who made them. They are downloaded to your computer only. Don't put the folder
  `assets/roblox` online, and don't share this folder with those items inside.
