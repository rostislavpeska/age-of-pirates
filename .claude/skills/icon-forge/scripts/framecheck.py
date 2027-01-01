#!/usr/bin/env python3
"""Look at the inner edge of framed icons: exit 1 when a line of nothing, a solid white bar or a black strip runs along the frame.

    python framecheck.py FILE_OR_DIR...          # directories are searched for .png
    python framecheck.py --gap-only DIR          # an old set whose frames already carry the white bar

Audit record: 2026-12-28-icon-inner-line. Both faults came from iconforge.py and are easy to miss on a white page:
the owner saw a white inner border on a new icon (2026-12-28), and 34 delivered icons turned out to have it.

- gap: see-through pixels next to the rim although the picture beside them is solid. In game whatever lies behind the
  icon shows there. A player-colour area that runs up to the rim is no gap: it goes on inside the picture.
- bar: the top of the glass covers the picture (rows 11-14 keep under 20 % of it). On the game's own icons 65 to 77 %
  of the picture stays visible there, under a faint light line.
- strip: a player-colour area turns black under the glass. The game multiplies the player colour into the stored RGB, so
  that must stay light there: the game's own icons keep 84 and 73 % of it in the two innermost rows of the glass.

Only 128 x 128 pictures with one of the rims in ../borders are judged for the bar, and 270 x 410 ones for the gap too;
everything else is skipped and counted.
"""
import argparse
import os
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image

BORDERS = Path(__file__).resolve().parent.parent / 'borders'
RIM, GLASS = 9, 7                                   # width of the solid rim and of the glass inside it, 128 px icons
OLD_BAR = {11: (245, 136), 12: (232, 189), 13: (205, 90), 14: (158, 64)}      # row: (alpha, grey) of the solid bar
GAP_SHARE = .8          # of one side; on 837 of the game's icons a player-colour area at the rim reaches .64 at most


@lru_cache(None)
def rims():
    return [np.asarray(Image.open(p).convert('RGB'), dtype=float) for p in sorted(BORDERS.glob('*.png'))
            if 'border' in p.name or p.name == 'team_tech.png']


def framed(a):
    """Is this one of our framed kinds? The solid rim must look like the rim of a border file."""
    h, w = a.shape[:2]
    d = 5 if (h, w) == (128, 128) else 12
    band = np.ones((h, w), bool)
    band[d:h - d, d:w - d] = False
    return any(r.shape[:2] == (h, w) and np.abs(a[..., :3] - r)[band].mean() < 14 for r in rims())


def gap(a):
    """The side with the longest see-through line between the rim and a solid picture, as a share of that side.
    Two opposite sides that are clear from end to end count as well: that is a letterboxed picture. (One such side can be
    a coat in player colour.)"""
    h, w = a.shape[:2]
    rim, glass = (RIM, GLASS) if (h, w) == (128, 128) else (20, 22)
    alpha = a[..., 3]
    shares, clear = {}, {}
    for side, m in {'top': alpha, 'bottom': alpha[::-1], 'left': alpha.T, 'right': alpha.T[::-1]}.items():
        along = slice(rim + glass, m.shape[1] - rim - glass)
        inside = m[rim + glass + 2, along] >= 200
        line = m[rim:rim + glass, along].min(0) < 200
        shares[side], clear[side] = float((inside & line).mean()), line.all()
    for one, other in (('top', 'bottom'), ('left', 'right')):
        if clear[one] and clear[other]:
            return one, 1.
    side = max(shares, key=shares.get)
    return side, shares[side]


def bar(a):
    """True when rows 11-14 look like the solid bar over this picture and not like clear glass over it."""
    from iconforge import GLASS as SIDES
    x = slice(24, 104)
    light = a[..., :3].mean(-1)
    solid = a[17:20, x, 3].min(0) > 200                 # the picture is there: no player colour under the glass
    if solid.sum() < 20:
        return False
    art = light[17:20, x].mean(0)[solid]
    off = {'bar': [], 'glass': []}
    for row, (alpha, grey) in OLD_BAR.items():
        now = light[row, x][solid]
        ga, gg = SIDES['top'][row - RIM]
        off['bar'].append(np.abs(now - (art * (1 - alpha / 255) + grey * alpha / 255)))
        off['glass'].append(np.abs(now - (art * (1 - ga / 255) + gg * ga / 255)))
    b, g = np.mean(off['bar']), np.mean(off['glass'])
    return bool(b < 22 and b < 0.6 * g)


def strip(a):
    """The side along which a player-colour area turns black under the glass, or None."""
    for side, m in {'top': a, 'bottom': a[::-1], 'left': a.swapaxes(0, 1), 'right': a.swapaxes(0, 1)[::-1]}.items():
        m = m[RIM:RIM + GLASS + 6, RIM + GLASS:-RIM - GLASS]
        light, alpha = m[..., :3].mean(-1), m[..., 3]
        coat = np.median(light[GLASS + 1:], 0)
        on = (alpha[GLASS + 1:].max(0) < 60) & (coat >= 90)
        if on.sum() >= 6 and (light[GLASS - 2:GLASS].mean(0) < .3 * coat)[on].mean() > .6:
            return side
    return None


def faults(im, gap_only=False):
    """The faults of one picture in plain words; [] when it is fine or not a framed icon."""
    a = np.asarray(im.convert('RGBA'), dtype=float)
    if a.shape[:2] not in ((128, 128), (410, 270)) or not framed(a):
        return []
    out = []
    side, share = gap(a)
    if share > GAP_SHARE:
        out.append(f'see-through line between the frame and the picture ({share:.0%} of the {side} side)')
    if not gap_only and a.shape[:2] == (128, 128) and bar(a):
        out.append('solid white bar inside the top of the frame')
    side = strip(a) if not gap_only and a.shape[:2] == (128, 128) else None
    if side:
        out.append(f'the player colour turns black at the {side} of the frame')
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('paths', nargs='+')
    ap.add_argument('--gap-only', action='store_true')
    a = ap.parse_args(argv)
    files = [f for p in map(Path, a.paths) for f in (sorted(p.rglob('*.png')) if p.is_dir() else [p])]
    if not files:
        sys.exit('no .png found: nothing was checked')
    judged = bad = 0
    for f in files:
        im = Image.open(f)
        if im.size not in ((128, 128), (270, 410)) or not framed(np.asarray(im.convert('RGBA'), dtype=float)):
            continue
        judged += 1
        found = faults(im, a.gap_only)
        bad += bool(found)
        for fault in found:
            print(f'FAULT {os.fspath(f)}: {fault}')
    print(f'{judged} framed icons looked at, {bad} with a fault ({len(files) - judged} other pictures skipped)')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
