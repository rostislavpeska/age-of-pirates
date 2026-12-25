---
name: aoe3de-ship-export
description: "Put any finished Blender ship into Age of Empires III DE as a complete unit: model, sail clips, break-up, textures, animfile, stats, upgrade, Dock button, abilities, random names, voices, portrait, icon and checks. Use for a new warship, fishing or scout boat, for replacing a ship of a civilisation, and for exporting a changed ship again."
---

# A new ship in the game, from the Blender file to the Dock button

One settings file per ship (`ship.json`), six scripts, no ship-specific code. A vanilla ship of the same class is the
**donor**: it gives the skeleton, the break-up (Havok) and the numbers. Our model, clips and textures replace what is seen.

Work from an Age of Pirates checkout. `MOD` is the mod that gets the ship (Age of Pirates or an add-on: content of one
civilisation's add-on never goes into Age of Pirates). `WORK` is a scratch folder outside every repository: vanilla
files live only there. Read [the settings](references/config.md) before writing `ship.json`.

| Part | Skill |
| --- | --- |
| How the engine moves sails, why cloth needs its own child bone | [ship-sails](../ship-sails/SKILL.md) |
| Break-up pieces and Havok pairing | [havok-destruction](../havok-destruction/SKILL.md) |
| Getting the donor out of the game archives | [aoe3de-bar-archives](../aoe3de-bar-archives/SKILL.md) |
| Portrait and icon | [icon-forge](../icon-forge/SKILL.md), "Ship portraits" |
| Voices | [aoe3de-soundsets](../aoe3de-soundsets/SKILL.md) |
| Any XML, and copying a unit completely | [aoe-xml](../aoe-xml/SKILL.md) |

## 1. Before the export: the Blender file

- Scale and position do not matter (`scale`, `lift` in the settings); the bow must point to **-Y**, up is +Z.
- One armature at identity. Every vertex on exactly **one** bone, weight 1. Only Armature modifiers. Quads are fine.
- Two actions, `idle` (sails furled) and `walk` (sails open), or other names given to `--clips`. Each loops: last frame = first.
- Cloth on a child bone of its bar; ropes between two moving ends weighted by end: the build makes stretching bones of them.
- One UV map named `UVMap`. The material name contains the page name (`mata`, `matb`, ...).
- Colours that follow the player: the red channel of the page's `Details` picture, over a light grey BaseColor.
- Sample flags, water and cameras stay in the file; leave them out with `--skip TEXT`.
- Props: use the project's props library and its page, do not paint them again. A page that already lives in the mod is
  named with `shared` and is not copied. Scale a prop by 1 / `scale`, so that it has its own size in the game.
- Nothing on deck may touch a sail, boom or rope in **any** frame of both clips. Test it with overlap trees, not by eye.

## 2. Choose the donor

The vanilla ship the owner names as its equal, else the one with the same number of guns and masts. Extract into
`WORK/donor/`: intact gr2, damaged gr2, its `.hkt`. The donor decides:

- **Guns:** the number of `bone_muzzle*` bones. More or fewer guns on our model: put the muzzles between them (`place`).
- **Fishing:** a donor that gathers needs `"fishing": true`, or our boat fishes without an animation.
- **Spelling:** bone names are copied as the donor spells them (`bone_muzzleL01` or `bone_muzzlel01`). Never retype them.

## 3. Build, check, install

Run in this order; `X=.claude/skills/aoe3de-ship-export/scripts`.

```bash
blender -b SHIP.blend --factory-startup -P $X/ship_export.py -- WORK/ship.pkl --skip "flag (sample)"
python $X/ship_build.py    MOD/tools/<ship>/ship.json WORK
python $X/ship_verify.py   MOD/tools/<ship>/ship.json WORK        # exit 1 = do not install
python $X/ship_textures.py MOD/tools/<ship>/ship.json WORK mata   # one page per call, pages can run side by side
python $X/ship_install.py  MOD/tools/<ship>/ship.json WORK MOD
python $X/ship_preview.py  MOD/tools/<ship>/ship.json WORK MOD BLENDER_EXE
```

`ship_verify` poses the finished game files and measures the distance of every vertex to Blender in both clips, on both
models: 0.0 is the normal result. `ship_preview` draws the **installed** files. Look at every view:

- `walk`, `idle`: sails open and furled, bars keep their thickness, ropes reach both ends, player colour where it belongs;
- `broken`: masts fall with their sails, deck and hull planks have an inside, no part hangs in the air;
- `size`: beside the donor. Hulls are compared, not masts. Change `scale` **and** `lift`, `selection`, `splash` together.

After a changed model only this section is repeated.

## 4. The unit

Copy the donor's record from the live game archives by script, never by hand and never from memory. Write it so that it
can run again after a game patch, inside marked blocks.

1. **Unit** (`protomods.xml`): the donor's whole record with a new free id. Only these change: name, `dbid`, the four text
   ids, `animfile`, `icon`, `portraiticon`, and `train` when it trains land units of another culture.
2. **Other mod first:** see what the base mod changes on every warship (Age of Pirates removes the slow artillery loading)
   and what it does to the donor by name in tactics, techs and maps. A bonus **against the donor's name** does not reach the
   new ship. Say so to the owner; do not edit the base mod for an add-on.
3. **Upgrade** (`techtreemods.xml`): copy the donor's own upgrade with the target renamed. When a base game tech gives it for
   free in a late age, or a map forbids big ships, add a shadow tech with the same condition for the new ship.
4. **Replacing a ship:** in the civilisation's start tech set `Enable` 0 on the old and 1 on the new unit, `CommandRemove` its
   buttons and `CommandAdd` ours on the **same** place in **every** dock that trains it (also the base mod's dry docks), and make
   its upgrades unobtainable. List the home city cards and AI plans that still ask for the old ship and report them.
5. **Abilities** (`abilitymods.xml`): the donor's block under the new name, in lower case. The action it uses must be in the
   unit's tactics.
6. **Names:** `HeroName1` and `HideBaseName` flags (the big vanilla warships have them) and one `<protounit>` list in
   `randomnamemods.xml`; about 14 names, each a new string. Historical ships first; where few ships are named in sources,
   use naval bases and battle places of the time and say that is what they are.
7. **Voices:** `sound/<unit in lower case>_snds.xml` with the civilisation's sets. A copied vanilla file does not know a new
   civilisation, and the ship is silent.
8. **Texts:** name, editor name, long and short description. All languages are built from the English file.
9. **Portrait and icon:** `icon-forge`, "Ship portraits", with `--action walk` for open sails. The finished render is a
   complete portrait without a paid picture. Crop the icon to bow and foremast.

## 5. Checks before the game

- The mod's data build, then all its tests. Add a test for the ship: every field equals the live donor except the listed
  ones, upgrade equal, buttons in every dock, names, voices, all files present, bone names present in **both** gr2 files with
  the same spelling, portrait sizes.
- `python .claude/skills/aoe-xml/scripts/xmlcheck.py <changed files>`: no error on the new files. Run on an add-on it reports the
  add-on's own soundsets as unknown; compare those with the add-on's list.
- In the game, once per ship: trains from the Dock, turns, sails open and furl, guns smoke at the ports, fishes if it can,
  breaks up, name, voice, portrait, and the player colour in two colours. Files alone never prove this.

## What went wrong before

| Seen | Cause and rule |
| --- | --- |
| Sail cloth tore between bars | a vertex row shared by two bones. One bone per vertex; faces between two bones follow the moving one |
| "unproven donor vertex layout" | the donor's first mesh has another vertex layout. The writer now takes the first proven one |
| Test: bone not in the model | animfile in lower case, donor in mixed case. Installer copies the donor's spelling |
| Empty `.dmg` file | the donor has no impact bones. No bones, no file |
| Props black in Blender | their material names an old UV map. Give them the ship's material set-up with the library's page |

Used first for a large and a small ship of the Koreans add-on (25 December 2026): settings in its `tools/panokseon/` and
`tools/sahuseon/`, records in `tools/korean_navy/`, tests in `tests/test_korean_navy.py`. Tool gap audit: Blendify issue 3352.
