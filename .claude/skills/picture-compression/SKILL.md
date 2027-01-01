---
name: picture-compression
description: "Shrink new or changed PNG pictures of the mod (icons, unit portraits, politician cards, map pictures, loading screens) with the mod's own compression, and keep the website on the compressed files. Use after adding or replacing any picture under data/wpfg, before it is committed or goes to the website."
---

# Picture compression

Every picture the mod ships goes through `scripts/tools/shrink_pictures.py`. Name the files you added or replaced; the
size in pixels stays, the bytes roughly halve.

## Once per machine: sharp

The encoder is the `sharp` npm package (libimagequant). Install it into a folder of its own, outside the repository:

```powershell
npm install --prefix "$env:TEMP\aop-sharp" sharp
```

Never run `npm install sharp` without `--prefix`: in a folder with no `package.json`, npm installs into a parent folder
(30 December 2026: into the user's home folder).

## Run

From the repository root, `--check` first, then the same line with `--write`:

```powershell
python scripts/tools/shrink_pictures.py --check --sharp "$env:TEMP\aop-sharp\node_modules\sharp" data/wpfg/resources/art/units/natives/wyatt.png
```

One JSON line per file: `before`, `after`, `method`, `psnr`, or `reason` when the file is left alone.

| Picture | What happens |
|---|---|
| Opaque icon, portrait, card | 256 colours (`palette-256`) when it passes, else colours rounded with ordered noise (`round-8`, `round-5`) or lossless |
| Ship portrait (`units/naval`, 200 px or larger) | colours in steps of 4 without dots (`smooth-4`): the water is so smooth that the noise of `round-8` shows as grain |
| Portrait with a soft glow or a soft ground (opaque, 200 px or larger; recognised by itself) | the ground stays exact, only the drawing goes to steps of 6 or 4 (`ground-6`, `ground-4`): 256 colours and ordered dots draw rings into a glow |
| `random_map` pictures | split palette, or rounding |
| See-through pixel outside `random_map` (`player colour`) | left alone: the game stores team-colour shading under it |
| Texture, normal map, mask, already a palette PNG | left alone |

A result is taken only when it saves 10 % and passes: likeness 34 dB (icons), 36 (maps), 38 (loading screens), 44
(ship portraits), 38 (glow); no 16 x 16 block off by more than 3 of 255 (icons, ships, glow) or 6. A glow may be off by
1 of 255 at most, at any point of its ground.

## Rules

- Compress from the original once. Keep full-size drawings and uncompressed originals outside the mod.
- Leave the pictures the icon tools measure as they are (`CHOSEN` in `icon-forge/scripts/iconforge.py`).
- Look at the result at 1:1, and run `scripts/tools/tests/test_shrink_pictures.py`.
- The website gets compressed pictures only: take them from the mod after this step, never the drawings.

## The whole-mod pass

`--original stock.json --final-list groups.json` without file names goes through every tracked picture under `data/wpfg`.
It was run on 29 December 2026 (commit 2a3ef0b3).
