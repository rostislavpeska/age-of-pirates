#!/usr/bin/env python3
"""A banner card: pale gold symbols on one coloured cloth, in the style of the Chinese banner armies, as off/on pair.

    python bannercard.py --list
    python bannercard.py <dir>/<name>.png --cloth "#881616" --put horseshoe:700,560,400 --put flail:620,560,420,-10

      --cloth COLOUR    the middle tone of the cloth; the folds are made darker and lighter from it
      --put SYMBOL:SIZE,X,Y[,TURN][,m]
                        one symbol: its longest side, its centre, degrees to the left, "m" = mirrored. The picture is
                        1100 x 1100, the whole opening of the frame; what goes over the edge is cut. Symbols are laid in the given order.
      --art             write only the picture without frame and check to <dir>/<name>.png

Writes <name>_off.png and <name>_on.png (iconforge.py --toggle). The cloth and the symbols are in ../banner: our own
paintings, pale gold on transparent, one light from the upper left. A new symbol: SKILL.md, "Switchable cards".
Audit 2026-12-28: reuse_search found no cloth, symbol kit or composer.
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
WARM = np.array([.24, .11, .03])                             # what a full shadow leaves of red, green, blue


def cloth(colour):
    v = np.asarray(Image.open(os.path.join(KIT, 'cloth.png')).convert('L').resize((W, H), Image.BICUBIC)) / 255
    mid = ImageColor.getrgb(colour)
    return np.dstack([np.interp(v, np.linspace(0, 1, len(TONES)), [min(255, c * t) for t in TONES]) for c in mid])


def lay(pic, symbol, size, x, y, turn=0, mirrored=False):
    """Lay one symbol with a soft warm shadow and a fine dark edge. Returns the picture and where the symbol is."""
    p = Image.open(os.path.join(KIT, symbol + '.png')).convert('RGBA')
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


def art(colour, symbols):
    pic, bare = cloth(colour), 1
    for s in symbols:
        pic, al = lay(pic, *s)
        bare = bare * (1 - al)
    print(f'symbols cover {100 - 100 * np.mean(bare):.0f} % of the cloth (the Chinese banner armies: 16 to 29 %)')
    return Image.fromarray(pic.clip(0, 255).round().astype(np.uint8))


def put(text):
    name, _, rest = text.partition(':')
    v = [q.strip() for q in rest.split(',')]
    mirrored = v[-1] == 'm'
    v = [float(q) for q in (v[:-1] if mirrored else v)]
    if name not in symbols() or len(v) not in (3, 4):
        raise argparse.ArgumentTypeError(f'{text!r}: SYMBOL:SIZE,X,Y[,TURN][,m] with one of {", ".join(symbols())}')
    return (name, *v[:3], v[3] if len(v) == 4 else 0, mirrored)


def symbols():
    return sorted(f[:-4] for f in os.listdir(KIT) if f.endswith('.png') and f != 'cloth.png')


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('out', nargs='?')
    ap.add_argument('--cloth', default='#881616')
    ap.add_argument('--put', type=put, action='append', default=[])
    ap.add_argument('--art', action='store_true')
    ap.add_argument('--list', action='store_true')
    a = ap.parse_args(argv)
    if a.list:
        print('\n'.join(symbols()))
        return 0
    if not a.out or not a.put:
        ap.error('give the output file and at least one --put')
    pic = art(a.cloth, a.put)
    if a.art:
        pic.save(a.out)
        return 0
    with tempfile.TemporaryDirectory() as d:
        under = Image.new('RGB', (W + 180, H + 180))                                    # the rim lies on the outer 90
        under.paste(pic, (90, 90))
        under.save(os.path.join(d, 'art.png'))
        return iconforge.main([os.path.join(d, 'art.png'), a.out, '--toggle', '--full', '--kind', 'card'])


if __name__ == '__main__':
    sys.exit(main())
