---
name: promo-banner
description: Make an Age of Pirates promo banner from a game screenshot - the mod logo or a seasonal version of it (Christmas and others), a greeting or release line, placed on the free side of the picture. Use for Discord, mod portal or social pictures, holiday greetings and release announcements.
---

# Promo banners

Owner, 2026-12-24: "add the logo to the repo and create a skill for promo banners".

| File in `assets/` | What |
|---|---|
| `aop_logo.png` | The official logo (his `aop_logo_condensed.png`), transparent. Never repaint it for an ordinary banner |
| `aop_logo_characters.png` | The big logo, for posters and the first view of a website: diver, pirate and cowboy in the three columns, the words above and over them, transparent. It is tall (1833 x 2371) and needs about 400 px of width to be read; use `aop_logo.png` where there is less room |
| `aop_logo_template.png` | The same big logo with three empty columns, for other characters |
| `aop_logo_christmas.png` | Christmas logo: snow, fir, holly, Santa hat |
| `merry_christmas.png` | "Merry Christmas" in the logo's gold letters |

## An ordinary banner (free)

Look at the screenshot, find the side without ships or buildings, and place the logo there at its own size.

```bash
python .claude/skills/promo-banner/scripts/banner.py compose SCREEN.jpg OUT.jpg \
  --place .claude/skills/promo-banner/assets/aop_logo.png,X,Y,WIDTH
```

X, Y and WIDTH are screenshot pixels; repeat `--place` for each layer. The logo takes about 30% of the width, the text sits
under it on the same middle line. Nothing covers a unit, a flag or a building.

## Other characters in the big logo (free)

`columns` puts three pictures behind the frames of the template: left, middle, right. The words and frames stay in front.

```bash
python .claude/skills/promo-banner/scripts/banner.py columns OUT.png LEFT.png MIDDLE.png RIGHT.png,60,30,1.4
```

- The numbers are optional: the point of the picture (percent from the left and from the top) that stands in the middle of the
  column, and a zoom. Without them it is 50,35,1.
- A column is about 260 x 885 pixels, the middle one 310 x 1010: use pictures at least 900 pixels tall. The tool warns when it has to
  enlarge one.
- The words "the AGE OF PIRATES" lie over the lower half. Keep faces in the upper half, in all three columns at about the same height.
- One style for all three: painted, warm light, no blue player colour. Only pictures that the mod may use.
- Look at the result on a dark and on a light ground.

## A new season or a new line of text (one paid call)

1. `banner.py guide assets/aop_logo.png GUIDE.png` puts the logo on a tall flat blue page, with room for text below.
2. GPT image (`gpt-image-2`, edit, medium, 1024x1536) through the blendif.ai image tool: 12 Studio credits on 2026-12-24.
   Do not ask for a transparent background: this route refuses it (error 502, not charged). The prompt that worked:

   > Edit this game logo into its <season> edition. Keep the logo itself exactly as it is: same position, same size, same three
   > gold-framed dark wooden columns forming the numeral III, same lettering, same fonts and exactly the same words: "AGE of
   > EMPIRES", "the AGE OF PIRATES", "DEFINITIVE EDITION". Every letter stays fully readable. Add <decoration> in the same
   > realistic, richly rendered painted-metal style. Decoration must not cover any letters. In the empty lower part of the
   > picture, clearly separated from the logo by empty space, add "<text>" on <n> centred lines in elegant classic engraved gold
   > capitals-and-small-capitals lettering matching the golden "AGE of EMPIRES" letters. The background stays one perfectly
   > flat pure blue colour (#003CFF) everywhere, also between the letters and columns: no scene, no gradient, no shadow on it,
   > no glow, no box, no other text. Nothing in the logo or decoration is blue.

3. Read every word in the result letter by letter. A wrong letter means a new picture.
4. `banner.py cutout PAINTED.png LOGO.png --rows 0,885` and again with `--rows 885,1536` for the text. Pick the row in the
   empty gap. Keep a good seasonal logo in `assets/`.
5. `compose` as above, then look at the whole banner and at the logo at full size: no blue rim, nothing important covered.

The painted logo is a redrawing, about 900 pixels wide: do not enlarge it, and do not use it as the official logo.
Publishing a banner is the owner's step.
