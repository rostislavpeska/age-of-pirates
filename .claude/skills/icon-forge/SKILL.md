---
name: icon-forge
description: "Prepare and composite AoE3 DE icons and portraits using the appropriate visual recipe and frame. Includes ship portraits: fixed camera position on the stock water background. Also makes banner army and fleet (anchor) pictures by a fixed composition law, and switchable on/off cards with the green check (tactic buttons). Use before generating icon art, unit or ship portraits, banner armies, or adding borders, disabled variants or on/off pairs."
---

# Icons: art direction, border, set review

**Before any icon art is generated or painted, read [references/visual-language.md](references/visual-language.md):**
the form follows what the tech does (object, hands, unit, scene, documents; unit-class upgrades reuse the vanilla
medallions), colour is judged across the set, AoE icons are rendered props, not paintings. It holds the prompt
template for any generator (image harness, GPT, Codex) and the set workflow. After bordering, review the set with
its in-game neighbours:

```bash
python .claude/skills/icon-forge/scripts/iconsheet.py <scratchpad>/sheet.png <new icons> <neighbour icons>
```

It lays the set out at 128 and 64 px, names each icon's dominant colour and exits 1 when one colour covers more than
80% of the set. The sheet goes to the scratchpad and into the report, never into the repo.

## Putting the game border on an icon

```bash
python .claude/skills/icon-forge/scripts/iconforge.py <art.png> <out.png> [options]
```

| option | effect |
|---|---|
| `--kind` | `tech` `unit` `ability` `building` `team` `card` `big` `nature` `mine` `portrait` `politician` (default `tech`); `nature` = the light green rim of wild animals and treasure, `mine` = the copper rim of mines |
| `--full` | art fills the canvas, its outer 9 px lie hidden under the rim |
| `--inset 0.06` | trim a fraction off each edge of the source first |
| `--fit` | `cover` (crop to fill, default) or `contain` (letterbox) |
| `--reframe` | the source is a finished 128 px icon with the old frame and its art is lost: new frame, same picture |
| `--size N` | output size; portraits default to 512 |
| `--disabled` | also write `<out>_disabled.png` |
| `--toggle` | a switchable card: writes `<out>_off.png` and `<out>_on.png` (green check), blue ability border |
| `--cut X,Y[,W]` | politician only: cut a W x 2W window (default 512 = native scale) at X,Y and scale it to the card; W < 512 zooms in. Use it to give every portrait of a set the same head size (measure the face height on a grid render; the card's head should sit in the upper fifth) |

Borders ship in `borders/` next to the script, so this works from a clone with
no dependency on any local art folder. Needs Pillow.

## The inner edge: no white line (owner 2026-12-28)

The owner saw a white line inside the frame of a new icon. 34 delivered icons had it. Two faults of this tool, both
repaired, both easy to miss on a white page:

1. The picture was laid only into the clear middle of the border (101 x 96). The glass around it is see-through well
   outside that middle, so a line of nothing stayed all round the picture.
2. The glass drawn into our border files has a solid white bar at the top. On the game's own icons 65 to 77 % of the
   picture stays visible there, under a faint light line.

Now the picture lies under the whole opening, and the glass comes from numbers measured on the game's own icons (`GLASS`
in `iconforge.py`). `iconforge.py` checks every icon it writes and exits 1 with the fault. For icons made any other way:

```bash
python .claude/skills/icon-forge/scripts/framecheck.py <icon.png or folder> [...]
```

- **Never deliver an icon with a FAULT line, and look at it enlarged on a loud colour** (magenta), not on white.
- `--gap-only` is for older sets: many icons of this mod from before December 2026 carry the white bar in their frames.
- **Player colour at the frame:** a coat that runs under the glass must stay light in the stored RGB, because the game
  multiplies the player colour into it. Ordinary compositing stores the dark glass there: a black strip (2026-12-28, six
  unit icons). `iconforge.py` keeps it right and `framecheck.py` finds it. Look at unit icons in two player colours.
- An icon whose source art is lost: `iconforge.py old.png new.png --kind tech --reframe`.
- Never lay art and border on each other by hand or in another script. Call `iconforge.py`.

## Geometry

```
tech / unit / ability / building / team / card   128x128   opening (9,9)-(119,119)  110x110, square
big                                              270x410   opening measured from the border's alpha
portrait                                         512x512   no border
politician                                       512x1024  no border, RGB - the card portrait of politicianmods.xml
```

The glass covers the outer 7 px of the opening: light line at the top and left, shadow at the right and bottom. Keep the
main shape inside (16,18)-(112,112); a background may run to the rim.

## `--full` versus `--inset`

- Plain art: neither. The whole square shows in the opening.
- A frame is already painted into the art: `--full` hides its outer 9 px under the rim, or `--inset 0.06` trims it off
  first (more of it when the painted frame is wider).

## Switchable cards: off and on

A building where the player picks one of several modes (Dojo, Summer Palace, Aztec altar) shows one card per mode. Each
card is two pictures: the plain one, and the same one with the green check for the chosen mode. Never paint the check.

```bash
python .claude/skills/icon-forge/scripts/iconforge.py <art.png> <dir>/<name>.png --toggle
```

- Files: `data/wpfg/resources/images/icons/command/<building>/<name>_off.png` and `_on.png`. In
  `protounitcommandmods.xml` the off picture is `<icon>` and `<disabledicon>`, the on picture is `<activeicon>`. How the
  modes themselves work: `docs/workflows/creating-spawning-building.md`.
- The check covers the upper right. On an army card it may cover the second troop: the original does it on all its army
  cards, and both pictures keep the same composition. On any other card keep the main shape out of there. No green cloth.
- An army card is a banner: see "Banner armies" below. A card of tools or goods shows one symbol in the middle, on the
  same cloth.

## Banner armies: the composition is a law, not a choice

An army of two troops is drawn in one way only. The numbers were measured on 15 original banners and live in one place,
`bannercard.py` (THE LAW). You name the troops, the tool places them. **Never place a symbol by hand, never paint a banner.**

```bash
python .claude/skills/icon-forge/scripts/bannercard.py --list
python .claude/skills/icon-forge/scripts/bannercard.py <dir>/<name>.png --cloth "#a81a1a" --army horse+arrow horse+flail
python .claude/skills/icon-forge/scripts/bannercard.py <dir>/<name>.png --cloth "#a81a1a" --army horse+arrow horse+flail --kind unit
python .claude/skills/icon-forge/scripts/bannercard.py --check <finished banners>
```

| | Rule | Never |
|---|---|---|
| 1. Troops | one symbol for each troop type, two at most, whatever their number | three symbols; a symbol for a ship, a bonus or an idea |
| 2. Symbol | archer = arrow, gunner = musket, spearman = spear; plain rider = horseshoe; armed rider = horseshoe with his weapon on it | bow for an archer; a weapon without horseshoe for a rider |
| 3. Front, lower left | the troop that shoots, pointing to the upper right; it may leave the picture at the lower left corner | |
| 4. Back, upper right | the hand weapon or the second rider, pointing to the upper left; the shaft leaves at the right edge | |
| 5. Bare cloth | the upper left and the lower right corner | a symbol in either |
| 6. Apart | front and back touch at most with a tip or a barrel end | an X, a stack in the middle |
| 7. Horseshoe | upright, open end down, half the height of the picture; the weapon rises above it | tilted, smaller than its weapon |
| 8. One troop | the same symbol, alone in the middle | two copies of it |
| 9. Colour | one cloth colour for each army, the same on its card, its unit icon and its shipment | two armies of one nation in one colour |

- **When a banner at all:** the picture shows an army (two troop types, or one type that comes as an army). A shipment of
  one unit shows that unit's icon, an improvement shows its own object.
- **Who stands in front** when both shoot: the one on foot. When nobody shoots: the armed rider. A pair the original never
  shows is refused; measure an original and add a row to the law, do not bend it.
- **Frame:** `--kind switch` (default) makes the off/on pair in the blue rim, `--kind unit` the silver icon of the army
  in training and of its shipment. One army = the same `--army` and `--cloth` for all of them.
- **Keep the recipe:** the mod that uses the banners keeps one list of name, troops, cloth and kind, and a test that
  rebuilds them. A finished picture without its recipe cannot be repaired.
- `--check` finds hand-made banners: 11 of 12 originals pass (the Wokou army puts its knife in the lower right corner),
  eight of our own from 28 December 2026 fail.
- **A new symbol for the kit:** let the image generator paint it alone on flat blue #0000FF: "cast and polished pale
  gold, like gilded ivory, smooth rounded forms, creamy white highlights, olive-gold shadows, light from the upper left,
  large simple solid form, thick handle, no outline, no engraving, no hand". Then
  `python .claude/skills/icon-forge/scripts/bannercut.py <sheet.png> <name> [<name> ...]` cuts the blue away, gives it
  the same metal and light as the others and saves it in `banner/` (names in reading order, `-` skips one).
- **The check** is no file here: `iconforge.py` solves it from the finished off/on cards of this mod, so it needs a full
  checkout (in a sparse one set `AOP_ROOT` to a full one).
- **An army only from a higher age:** the tactic carries `<agerequirement>` in the building's `.tactics` file (0 =
  Exploration, 1 = Colonial, 2 = Fortress, 3 = Industrial). The original Summer Palace locks its Territorial, Imperial and
  Forbidden Armies with 2; no tech is needed. The disabled picture there is simply the off picture.
- Guard: `scripts/test_toggle.py` compares the check with 11 finished cards of the mod.

## Fleets: an anchor with two crossed weapons

A shipment of ships **with troops**, or of **several kinds of ships**, is a fleet. It shows the anchor and over it one weapon
twice, as an X, like the American, pirate, corsair and Maltese fleets of this mod. One kind of ship alone keeps the
portrait of that ship. An improvement of ships is no fleet: it shows its own object.

```bash
python .claude/skills/icon-forge/scripts/bannercard.py <dir>/<name>.png --cloth "#1b4c66" --fleet spear --kind unit
```

- **Weapon:** `cannon` for a fleet of warships; `spear` or `musket` when it carries such troops.
- **Place, size and metal** are fixed in `bannercard.py` (FLEET, IVORY): anchor 84 x 94 px, the X on its shank, the paler
  ivory of the four fleet icons instead of the gold of the banner armies. Never by hand.
- **Cloth:** one colour for each fleet of a nation. **Frame:** silver, as for every shipment of units.
- `bannerdraw.py` draws the anchor, the cannon and the three signs of faith; a change of their shape is made there.
- Compare the result with `consulate_american_fleet.png` at 128 and 64 px before you hand it over.

## Hired soldiers: the sign of their faith

A soldier hired through an alliance shows the normal portrait of the unit plus one golden sign: `maltese`, `orthodox` or
`jesuit`. One drawing, one place, one size on every picture, so a player learns it once.

```bash
python .claude/skills/icon-forge/scripts/bannercard.py <dir>/<unit>_merc_portrait.png --badge maltese --on <portrait>.png
```

- **Always the upper left corner.** Where a weapon or a head is in the way, move the figure to the right, never the sign.
- **Icon:** cut the art first, put the sign on it (`--on <art>.png`), then the frame. Never shrink a portrait that already
  has its sign: the sign would get another size and place.
- **Never let an image generator draw a sign.** The three are drawn in `bannerdraw.py`; change a shape only there, make
  all pictures again and compare them in one row. Signs on sails, shields and clothes are copied from the model.

## Where the output goes

Match the convention already in the mod rather than inventing a path:

```
data/wpfg/resources/images/icons/techs/<set>/<name>.png     tech icons
data/wpfg/resources/art/units/natives/<name>.png            unit portraits
data/wpfg/resources/images/icons/politicians/<name>.png      politician card portraits (politicianmods.xml portraitfilenamewpf, forward slashes)
```

Then reference it from `protomods.xml` / `techtreemods.xml` with a
**backslash** path relative to `data/wpfg`:

```xml
<icon>resources\images\icons\techs\historical_maps\rochambeau_expedition.png</icon>
```

> Build that string with `chr(92)` or a raw string when scripting it. A heredoc
> collapsing `\\t` into `\t` once wrote a literal tab into an icon path, which
> shows as a missing icon in game with no error and is invisible on inspection.

## Player colour: the game multiplies, it does not show through

Outside `random_map`, keep the original PNG if even one pixel has alpha below 255 because palette conversion can destroy the stored player-colour shading.
Use `scripts/tools/shrink_pictures.py --check` before `--write` and review the results at native size, including map edges (how: the `picture-compression` skill).
Keep the originals of the pictures the icon tools measure (`CHOSEN` in `scripts/iconforge.py`): every new frame and green check is taken from them.

A transparent area in a unit/building icon or portrait takes the player colour, but the game does **not** show the
colour through the hole: it multiplies the player colour into the RGB stored under the transparent pixels
(`colour = RGB x lerp(player colour, 1, alpha)`, drawn opaque). Vanilla stores a light grey shading there (the folds of
the sash; median luminance 131 over 1492 vanilla images). Black stored there shows a black sash in every colour
(owner's game test 2026-10-09, Korean monk portraits: (21,1,21) and (0,0,0) under the kasaya). Many tools write black
under alpha 0 - Pillow's RGBA `resize` and `alpha_composite` premultiply - which is why the same art "sometimes works".
On 2026-10-09 half of AoP's unit art with a player-colour area (30 of 103) had it dark; all repaired.

| Tool | Does |
|---|---|
| `scripts/pccheck.py FILE_OR_DIR...` | exit 1 when a player-colour area stores dark RGB (median luminance < 60; 8% of vanilla is below too). Background transparency (it holds an image corner), the art-to-frame gap strips and specks are skipped |
| `scripts/pcfix.py IN.png... [--out-dir D]` | rewrites only that RGB as light grey (folds kept when still stored, else flat 205); alpha untouched |
| `scripts/pcpreview.py OUT.png IN.png...` | sheet in blue, red, yellow, green with the game's multiply - look at it before installing |

`iconforge.py` resizes and composites without premultiplying (`resize_keep_rgb`, `composite_keep_rgb`), so the grey
survives the frame. Any other editor: run `pccheck.py` on the saved file. Guard:
`scripts/test_player_colour.py` scans `data/wpfg/resources/art/units` and `buildings`.

## Unit portraits: the repeatable recipe (owner 2026-10-09: "cheap repeatable path")

One paid call per portrait, everything after it free and scripted:

1. **Generate** with the Gemini route of the image harness, two vanilla portraits of the same culture as style
   references (extract them with `bar-extract`; fill their transparent sash with a natural cloth colour first):

   ```bash
   python .claude/skills/image-harness/scripts/generate.py "Paint a new Age of Empires III unit portrait in exactly the
   painting style of the reference images (official Age of Empires III unit portraits): close-up of head and shoulders,
   the head large in the upper half, three-quarter view, smooth airbrushed painterly skin, simplified stylised forms and
   folds, soft warm key light, hand-painted video-game look, NOT a photograph. Subject: <who, age, face, clothing,
   weapon>. The <sash / band / emblem> is one flat pure magenta colour (#FF00FF) with no shading. Background: flat pure
   green (#00FF00), nothing else. No text, no border." --provider gemini --ref REF1.png --ref REF2.png --aspect 1:1
   --image-size 1K --out <scratchpad> --name <unit>
   ```

   Name the age and the face ("a young man of about 22 with masculine features"; the first try read as a woman).
   Leave "crisp rim light" out: it leaves a light line round the figure that vanilla does not have.
2. **Compose**: `python .claude/skills/icon-forge/scripts/portrait_compose.py <unit>_1.jpg OUT_portrait.png --icon
   OUT_icon.png` - green and magenta keyed, light grey under the player-colour area, the stock vanilla backdrop (median
   of the vanilla portraits, cached in the temp folder) and the halo measured on the vanilla Asian portraits.
3. **Check** with `pcpreview.py`, install under `data/wpfg/resources/art/units/...`, keep the harness JSON as provenance.

Tried and dropped the same day: gpt-image-1 from a prompt (cartoon-like, the magenta drifted to purple and missed the
key), restyling an existing picture with Gemini (good, but two calls per portrait), a semi-transparent background that
lets the player colour glow (owner: "background must be consistent" - vanilla shares one backdrop).

## Ship portraits: fixed position on the stock water (owner 2026-12-24)

Every vanilla ship portrait shows the same water, the bow to the lower right, a high camera, a thin ink outline and a
shadow to the left. Only the hull throws it: a soft patch that starts at the water line and
runs left and a little down, about a tenth of the picture wide. Masts, sails, ropes and oars throw none (a smeared outline
of the whole ship looks like a second ship behind it). A low hull (submarine, canoe) gets a shadow half as wide, a darker
wet edge, and everything below the water line shows through the water; else it seems to float in the air.
The owner's `backdrops/water_ship_portrait.png` is that water: use it for every ship, never paint a new sea.

1. **Position** (free, about 3 minutes): render the model's own .blend. `--bow` is the axis the bow points along.

   ```bash
   blender -b SHIP.blend --python .claude/skills/icon-forge/scripts/ship_render.py -- <scratchpad>/ship --bow=-y
   ```

   The defaults are the vanilla position (`--az 38 --el 42`). Only `--fill` and `--shift` change per ship: the bow and its
   figurehead stay inside the picture, tall masts may leave it. Try framings with `--size 512`.
   Objects named `FLAG` are hidden. A node group named `PLAYER COLOUR` with an RGB node gives the player-colour mask.
   An RGB node named `PLAYER COLOUR` directly in a material works too. `--action walk` plays that clip (first frame), so a
   rigged ship shows its open sails.
   **Without a paid picture:** give `guide.png` from step 2 to `finish` as the painting. The clean render on the stock water was
   used for two ships on 2026-12-25; the owner has not judged it yet.
2. **Guide** (free): `python .claude/skills/icon-forge/scripts/ship_portrait.py guide <scratchpad>/ship guide.jpg`.
3. **Paint** (one paid call, 8 Studio credits on 2026-12-24): GPT image (`gpt-image-2`, edit, medium, 1024x1024) through the
   blendif.ai image tool. References in this order: the guide, then two vanilla ship portraits of the same culture.

   > Edit the FIRST image: repaint this <ship> as an official Age of Empires III Definitive Edition ship portrait, in exactly
   > the rendering style of the second and third images (style references only, copy nothing from them): crisp game render,
   > thin black ink outline around the ship and its parts, bright rim highlights on wood and metal edges, strong contrast,
   > clean readable shapes at small size. Keep the FIRST image's layout pixel for pixel: same camera, same position, size and
   > outline of the hull, <count the masts, sails, oars, guns>, same water and shadow. Do not move, add, remove or resize
   > anything. Improve only the surface: <materials>. The light grey-white <player-colour parts> stay plain light grey-white.
   > No text, no border, no people, no flags.

4. **Finish** (free): puts the painted ship back on the exact water, cuts the player-colour parts and frames the icon.

   ```bash
   python .claude/skills/icon-forge/scripts/ship_portrait.py finish <scratchpad>/ship painted.png OUT_portrait.png --icon OUT_icon.png --icon-crop X,Y,W
   ```

   It stops when the painting moved off the render (more than 3 px, or edge match under 0.45): generate again, do not
   force it. The guide itself may stand in for the painting: a complete portrait without a paid call.
   Crop the icon so that the bow fills it: a whole long ship turns to texture at 64 px.

First use: the Korean Turtle Ship (shift 0 px, edge match 0.92; record in age-of-pirates-koreans
`tools/provenance/portraits_2026-12-24/`).

## Building portraits: from the real model (2026-12-31)

A building the mod has as a model gets its portrait from that model, not from a painter: the picture then shows exactly what
stands in the game. The original's building portraits show the whole building on the stock backdrop with a pale glow.

1. **Model**: `python .claude/skills/icon-forge/scripts/building_obj.py MODEL.gr2 MODEL.material <scratchpad>/obj`. Read its list: a
   part "left out" is missing in the picture.
2. **Render** (background Blender, under a minute): `building_render.py`, view from the front corner, 9 to 11 degrees above the
   ground, sun from the left. `CUT=0` when walls look full of holes.
3. **Finish**: `building_portrait.py RENDER.png OUT.png --width 446 --top 12 --foot 40`. A wonder fills the picture: about 88 % of
   the width, or 10 rows of air above the highest tower. Towers, domes and both sides are complete; only the foot may run out.
   A long church with one tall tower is rendered from higher up (36 degrees) and zoomed: `--width 400 --centre 214 --side 10 --foot 170`;
   the tower leads and the whole roof still shows.
4. **Icon**: `iconforge.py OUT.png ICON.png --kind building` (the brown-gold rim of buildings).

First use: Notre Dame, the coronation cathedral and St Paul's. A building without its own model (or an emblem such as a command
post) is painted on a flat key colour; flags and signs are then drawn in exactly, never by the painter.

### Which buildings get their model, which an emblem

A wonder or a cathedral is shown as it stands on the map: its own model, rendered. A workshop, a station, an office or
a farm gets an **emblem**: the one thing that says what it is (a saw, a badge, grapes, a winged wheel). Two
buildings with different jobs do not share an emblem. The same job in two cultures shows the real
device of each: read a museum page first, then order the painting (the Ottoman market has hanging brass scales, the Aztec one
a divided measuring box, because the Aztecs used no scales).

### Emblems

Order the painting on one flat colour (green `#00FF00`, or magenta `#FF00FF` when something green is in it), one closed
shape, everything inside the picture, no ground, no shadow, no glow. Glass and fur: on a dark olive ground (`#22221D`).
Letters and signs on it are read letter by letter against the old picture. Then:

```bash
python .claude/skills/icon-forge/scripts/emblem_portrait.py PAINTING.png OUT.png --key green|magenta|alpha|dark --scale .94
```

`--ground water` gives the slightly blue ground of things under water (sea mines, pearls). A chain or a rope that goes on
leaves the picture: `--scale .97 --shift 0 10`.

### The glow (2026-12-31)

- One glow for every building picture: `soft_halo()` in `portrait_compose.py`, called by `compose()` in
  `building_portrait.py`. Never measure a glow by the distance to the outline: it draws hard lines between two towers
  and rings around every spike. Never sharpen the finished picture; only the building is sharpened.
- The backdrop is used without its brush stains.
- Look at every picture once at 2.6 times its brightness: `im.point(lambda v: min(255, int(v * 2.6)))`. Rings, seams,
  dots and cut lines show there first.
- Save with `scripts/tools/shrink_pictures.py`: it recognises a glow and leaves the ground exact (`ground-6`); 256
  colours or ordered dots bring rings back (skill `picture-compression`).
- Held by `test_emblem_portrait.py`, `test_building_portrait.py` and `scripts/tools/tests/test_shrink_glow.py`.
- Unit portraits keep the glow measured on the originals (`compose()` in `portrait_compose.py`).

## Checking a result

Look at the 128px output, not the source. Art that reads well at 1254px often
turns to texture at icon size — the test is whether one shape carries it. If
nothing does, the fix is simpler source art, not different compositing.

A charge on a field (a weapon on a flag, a tool on a cloth) is whole. The stone
frame never slices it. After compositing, check the icon against the field:

```bash
python .claude/skills/icon-forge/scripts/cutcheck.py <icon.png> --field <field.png>
```

Exit 1 means added pixels sit in the frame or in the margin inside the content
window: the charge is cut. Shrink it and place it again. Do not ship the file.
