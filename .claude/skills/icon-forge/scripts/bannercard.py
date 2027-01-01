#!/usr/bin/env python3
"""A banner card: pale gold symbols on one coloured cloth, composed like the banner armies of the original game.

    python bannercard.py --list
    python bannercard.py <dir>/<name>.png --cloth "#881616" --army horse+arrow horse+flail
    python bannercard.py <dir>/<name>.png --cloth "#24508c" --army musket spear --kind unit
    python bannercard.py <dir>/<name>.png --cloth "#1b4c66" --fleet spear --kind unit
    python bannercard.py <dir>/<name>.png --badge maltese --on <portrait>.png
    python bannercard.py --check <icon.png> [<icon.png> ...]

      --army TROOP [TROOP]
                        the troops on the card: a weapon (arrow, musket, spear, axe, flail) for a troop on foot, "horse" for a
                        plain rider, "horse+WEAPON" for an armed one. Two troops at most. The order does not matter: the tool
                        gives each one its place (LAW below). There is no way to place a symbol by hand.
                        One symbol alone (rice, basket, a tool) stands in the middle.
      --fleet WEAPON    ships with troops or several kinds of ships: the anchor with two crossed weapons (FLEET below)
      --badge SIGN      the golden sign of a faith (jesuit, maltese, orthodox) of a hired soldier: always the upper left corner,
                        one drawing, one place, one size. Where a weapon or a head is in the way, move the figure
      --cloth COLOUR    the middle tone of the cloth; the folds are made darker and lighter from it
      --kind KIND       switch (default): the off/on pair of a tactic card, <name>_off.png and <name>_on.png;
                        unit, tech, team, building: one icon <name>.png in that frame
      --art             write only the picture without frame to <dir>/<name>.png
      --check           measure finished icons of two troops; exit 1 when one breaks the composition

The cloth and the symbols are in ../banner: our own paintings, pale gold on transparent, one light from the upper left.
Audit 2026-12-28: reuse_search found no cloth, symbol kit or composer. 2026-12-29: --army and --check replace --put; free
coordinates gave crossed, oversized symbols in the wrong corners.
"""
import argparse
import os
import sys
import tempfile

import numpy as np
from PIL import Image, ImageColor, ImageFilter

import iconforge

KIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'banner')
W, H = 1100, 1100                                            # ten times the opening of the 128 px card frame
TONES = (.32, .66, 1, 1.32, 1.6)                            # fold tones against the middle one, from six Chinese cards
IVORY = [(0, 0, 0), (52, 42, 24), (116, 100, 65), (165, 142, 94), (215, 194, 137), (245, 237, 189), (255, 253, 240)]  # the metal of our fleet icons, dark to light
WARM = np.array([.24, .11, .03])                             # what a full shadow leaves of red, green, blue


def cloth(colour):
    v = np.asarray(Image.open(os.path.join(KIT, 'cloth.png')).convert('L').resize((W, H), Image.BICUBIC)) / 255
    mid = ImageColor.getrgb(colour)
    return np.dstack([np.interp(v, np.linspace(0, 1, len(TONES)), [min(255, c * t) for t in TONES]) for c in mid])


def ivory(p):
    """The same symbol in the paler metal of the fleet icons."""
    a = np.asarray(p).astype(float)
    grey = [.3, .59, .11]
    a[..., :3] = np.dstack([np.interp(a[..., :3] @ grey, np.array(IVORY) @ grey, [c[i] for c in IVORY]) for i in range(3)])
    return Image.fromarray(a.round().astype(np.uint8))


def lay(pic, symbol, size, x, y, turn=0, mirrored=False, pale=False):
    """Lay one symbol with a soft warm shadow and a fine dark edge. Returns the picture and where the symbol is."""
    p = Image.open(os.path.join(KIT, symbol + '.png')).convert('RGBA')
    if pale:
        p = ivory(p)
    if mirrored:
        p = p.transpose(Image.FLIP_LEFT_RIGHT)
    p = p.rotate(turn, Image.BICUBIC, expand=True)
    p = p.crop(p.getbbox())
    k = size / max(p.size)
    p = iconforge.resize_keep_rgb(p, (round(p.width * k), round(p.height * k)))
    pad = 120
    full = Image.new('RGBA', (W + 2 * pad, H + 2 * pad))
    full.paste(p, (round(x - p.width / 2) + pad, round(y - p.height / 2) + pad))
    a = full.getchannel('A')
    for blur, strength, down in ((24, .8, 16), (7, .9, 4)):
        soft = np.asarray(a.filter(ImageFilter.GaussianBlur(blur)), dtype=float) / 255
        soft = np.clip(np.roll(soft, (down, down // 2), (0, 1)) * 1.3, 0, 1)[pad:-pad, pad:-pad, None] * strength
        pic = pic * WARM ** soft
    f = np.asarray(full, dtype=float)[pad:-pad, pad:-pad]
    al = f[..., 3:] / 255
    return pic * (1 - al) + f[..., :3] * al, al


def art(colour, symbols, pale=False):
    pic, bare = cloth(colour), 1
    for s in symbols:
        pic, al = lay(pic, *s, pale=pale)
        bare = bare * (1 - al)
    print(f'symbols cover {100 - 100 * np.mean(bare):.0f} % of the cloth (the Chinese banner armies: 16 to 29 %)')
    return Image.fromarray(pic.clip(0, 255).round().astype(np.uint8))


# THE LAW: where a symbol lies, measured on 9 Chinese banner armies, 3 home city armies and 5 Dojo armies of the original
# (2026-12-29). Left, top, right, bottom in shares of the opening; what lies outside is cut by the frame.
#   front = lower left: the troop that shoots, pointing to the upper right. back = upper right: hand weapon or rider, pointing
#   to the upper left. The upper left and the lower right corner stay bare cloth. The two never cross.
FOOT = {
    'front': {'arrow': (-.04, .55, .46, 1.04), 'musket': (-.02, .42, .67, .98)},
    'back': {'spear': (.29, -.03, 1.04, .72), 'axe': (.36, .00, 1.04, .60)},
    'one': {'arrow': (.00, .28, .72, 1.00), 'musket': (.05, .20, .94, .84), 'spear': (.14, .06, .98, .90), 'axe': (.14, .16, .88, .84),
            'flail': (.20, .16, .82, .86)},
}
SHOE = {'front': (.03, .42, .51, .97), 'back': (.50, .03, .98, .58), 'one': (.24, .20, .76, .80)}        # upright, never turned
ARMED = {'front': (.03, .43, .51, .98), 'back': (.50, .14, .98, .69), 'one': (.24, .22, .76, .82)}       # lower: the weapon rises above it
OVER = {'arrow': (.56, .03, -.09, 12), 'musket': (.62, .00, -.03, 8), 'spear': (.64, .02, -.09, 12), 'axe': (.54, .02, -.09, 12),
        'flail': (.55, .02, -.09, 6)}                       # on the horseshoe: longest side, shift right and up, degrees steeper
MIDDLE = (.15, .15, .85, .85)
# A fleet: the anchor, over it the weapon twice as an X. Measured on the four fleet icons of this mod (American, pirate, corsair,
# Maltese): anchor 84 x 94 of 110 px, the X on its shank between the bar and the arms, the weapon that falls to the right on top.
ANCHOR = (.115, .07, .885, .93)
CROSSED = {'spear': (.15, .20, .85, .84, 3), 'musket': (.14, .22, .86, .76, 0), 'cannon': (.15, .29, .75, .76, 0)}  # box, degrees flatter
SHOOTS = ('arrow', 'musket')
UP_LEFT = ('spear', 'axe', 'hoe')                           # these kit pictures point to the upper left, the others to the upper right


def places(troops):
    """Which troop stands in front and which behind: [(place, troop)], in the order they are laid."""
    for t in troops:
        horse, _, weapon = t.partition('+')
        if horse != 'horse' and (weapon or horse not in symbols()) or horse == 'horse' and '+' in t and weapon not in OVER:
            raise ValueError(f'{t!r}: use a weapon ({", ".join(sorted(OVER))}), horse, or horse+WEAPON')
    if len(troops) == 1:
        return [('one', troops[0])]
    if len(troops) != 2 or troops[0] == troops[1]:
        raise ValueError('an army shows one or two different troops, never more: the original has no banner with three')
    weapon = lambda t: t.split('+')[-1]
    front = [t for t in troops if weapon(t) in SHOOTS]
    if len(front) == 2:                                      # two that shoot: the one on foot stands in front, the rider behind
        front = [t for t in front if not t.startswith('horse')]
    if not front:                                            # nobody shoots: an armed rider stands in front
        front = [t for t in troops if '+' in t]
    front = front[0] if front else None
    back = next((t for t in troops if t != front), None)
    if front is None or not (front.startswith('horse') or front in FOOT['front']) or not (back.startswith('horse') or back in FOOT['back']):
        raise ValueError(f'{" and ".join(troops)}: the original has no banner with this pair, so there is no measured place for it')
    return [('front', front), ('back', back)]


def compose(troops):
    """The symbols of an army as (symbol, longest side, x, y, turn, mirrored) on the W x H picture."""
    def in_box(symbol, box, mirrored=False):
        x0, y0, x1, y1 = box
        w, h = Image.open(os.path.join(KIT, symbol + '.png')).size
        k = min((x1 - x0) * W / w, (y1 - y0) * H / h)
        return symbol, max(w, h) * k, (x0 + x1) / 2 * W, (y0 + y1) / 2 * H, 0, mirrored
    out = []
    for place, troop in places(troops):
        left = place == 'back'
        turned = lambda s: (s in UP_LEFT) != left if place != 'one' else False
        if not troop.startswith('horse'):
            out.append(in_box(troop, FOOT[place].get(troop, MIDDLE), turned(troop)))
            continue
        weapon = troop.partition('+')[2]
        shoe = (ARMED if weapon else SHOE)[place]
        out.append(in_box('horseshoe', shoe))
        if weapon:
            size, dx, dy, steep = OVER[weapon]
            points_left = left or (place == 'one' and weapon in UP_LEFT)
            out.append((weapon, size * W, ((shoe[0] + shoe[2]) / 2 + (-dx if points_left else dx)) * W, ((shoe[1] + shoe[3]) / 2 + dy) * H,
                        -steep if points_left else steep, turned(weapon)))
    return out


def fleet(weapon):
    """The symbols of a fleet, in the order they are laid."""
    if weapon not in CROSSED:
        raise ValueError(f'{weapon!r}: a fleet crosses two of {", ".join(sorted(CROSSED))}')
    x0, y0, x1, y1, flat = CROSSED[weapon]
    p = Image.open(os.path.join(KIT, weapon + '.png'))
    size, up_left = max(p.size) * min((x1 - x0) * W / p.width, (y1 - y0) * H / p.height), weapon in UP_LEFT
    x, y = (x0 + x1) / 2 * W, (y0 + y1) / 2 * H
    a = Image.open(os.path.join(KIT, 'anchor.png'))
    big = max(a.size) * min((ANCHOR[2] - ANCHOR[0]) * W / a.width, (ANCHOR[3] - ANCHOR[1]) * H / a.height)
    return [('anchor', big, W / 2, (ANCHOR[1] + ANCHOR[3]) / 2 * H, 0, False),
            (weapon, size, W - x, y, -flat, up_left), (weapon, size, x, y, flat, not up_left)]


def gold(im):
    """Where the pale gold of the symbols lies in the opening of a finished 128 px icon."""
    a = np.asarray(im.convert('RGB'), dtype=float)[13:115, 13:115]
    v, low = a.max(-1), a.min(-1)
    pale = (v > 150) & ((v - low) / np.maximum(v, 1) < .5) & (a[..., 0] >= a[..., 1] - 6) & (a[..., 1] >= a[..., 2] - 4)
    return pale & (v > 1.15 * np.median(v))                  # a brown or golden cloth has pale folds too


def faults(im):
    """What breaks the composition of a two-troop banner, in plain words."""
    g = gold(im)
    n = len(g)
    share = lambda x0, y0, x1, y1: g[round(y0 * n):round(y1 * n), round(x0 * n):round(x1 * n)].mean()
    out = []
    for name, box in (('upper left', (.05, .05, .24, .30)), ('lower right', (.72, .74, .95, .95))):
        if share(*box) > .06:
            out.append(f'a symbol lies in the {name} corner, which stays bare cloth')
    for name, box in (('lower left', (0, .45, .5, 1)), ('upper right', (.5, 0, 1, .55))):
        if share(*box) < .08:
            out.append(f'no symbol in the {name}')
    return out


BADGE = (.19, .195, .335)                                     # middle x, middle y, longer side: shares of the picture


def badge(picture, sign):
    """The golden sign in the upper left corner of a portrait or of the art of an icon: always the same place, size and shadow."""
    pic = picture.convert('RGBA')
    n = pic.width
    p = Image.open(os.path.join(KIT, sign + '.png')).convert('RGBA')
    k = BADGE[2] * n / max(p.size)
    p = iconforge.resize_keep_rgb(p, (round(p.width * k), round(p.height * k)))
    full = Image.new('RGBA', pic.size)
    full.paste(p, (round(BADGE[0] * n - p.width / 2), round(BADGE[1] * n - p.height / 2)))
    a, f = np.asarray(pic, dtype=float), np.asarray(full, dtype=float)
    soft = np.asarray(full.getchannel('A').filter(ImageFilter.GaussianBlur(n / 110)), dtype=float)[..., None] / 255
    al = f[..., 3:] / 255
    a[..., :3] = a[..., :3] * (1 - .6 * soft) * (1 - al) + f[..., :3] * al
    a[..., 3:] = np.maximum(a[..., 3:], f[..., 3:])
    return Image.fromarray(a.clip(0, 255).round().astype(np.uint8))


def symbols():
    return sorted(f[:-4] for f in os.listdir(KIT) if f.endswith('.png') and f != 'cloth.png')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('out', nargs='*')
    ap.add_argument('--cloth', default='#881616')
    ap.add_argument('--army', nargs='+', metavar='TROOP')
    ap.add_argument('--fleet', metavar='WEAPON')
    ap.add_argument('--badge', choices=('jesuit', 'maltese', 'orthodox'))
    ap.add_argument('--on', metavar='PORTRAIT')
    ap.add_argument('--kind', default='switch', choices=('switch', 'unit', 'tech', 'team', 'building'))
    ap.add_argument('--art', action='store_true')
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args(argv)
    if a.list:
        print('\n'.join(symbols()))
        return 0
    if a.check:
        bad = {p: f for p in a.out if (f := faults(Image.open(p)))}
        for p, f in bad.items():
            print(f'{p}: {"; ".join(f)}')
        print(f'{len(a.out)} banner(s), {len(bad)} broken')
        return 1 if bad or not a.out else 0
    if len(a.out) != 1 or sum(map(bool, (a.army, a.fleet, a.badge))) != 1:
        ap.error('give the output file and one of --army, --fleet, --badge')
    if a.badge:
        badge(Image.open(a.on), a.badge).save(a.out[0])
        return 0
    try:
        pic = art(a.cloth, fleet(a.fleet) if a.fleet else compose(a.army), pale=bool(a.fleet))
    except ValueError as e:
        ap.error(str(e))
    if a.art:
        pic.save(a.out[0])
        return 0
    with tempfile.TemporaryDirectory() as d:
        under = Image.new('RGB', (W + 180, H + 180))                                    # the rim lies on the outer 90
        under.paste(pic, (90, 90))
        under.save(os.path.join(d, 'art.png'))
        frame = ['--toggle', '--kind', 'card'] if a.kind == 'switch' else ['--kind', a.kind]
        return iconforge.main([os.path.join(d, 'art.png'), a.out[0], '--full', *frame])


if __name__ == '__main__':
    sys.exit(main())
