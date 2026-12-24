---
name: promo-banner
description: Make an Age of Pirates promo banner from a game screenshot - the mod logo or a seasonal version of it (Christmas and others), a greeting or release line, placed on the free side of the picture. Use for Discord, mod portal or social pictures, holiday greetings and release announcements.
---

# Promo banners

Owner, 2026-12-24: "add the logo to the repo and create a skill for promo banners".

| File in `assets/` | What |
|---|---|
| `aop_logo.png` | The official logo (his `aop_logo_condensed.png`), transparent. Never repaint it for an ordinary banner |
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
