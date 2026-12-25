"""Promo banners: logo on a flat page for the image model, cut the painting out, place it on a screenshot.

  guide   LOGO.png GUIDE.png [--size 1024x1536] [--top 130] [--width 880]
  cutout  PAINTED.png OUT.png [--rows Y0,Y1]        flat blue becomes transparent, soft edges and shadows stay
  compose SCREEN OUT.jpg|png --place LAYER.png,X,Y,W [--place ...] [--shadow .55]   X, Y, W in screenshot pixels

Reuse search 2026-12-24 (journal 2026-12-24-claude-10): no banner or logo compositor existed.
"""
import argparse
import sys

import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter

BLUE = (0, 60, 255)


def guide(a):
    size = tuple(int(v) for v in a.size.split('x'))
    logo = Image.open(a.logo).convert('RGBA')
    logo = logo.crop(logo.getchannel('A').getbbox())
    logo = logo.resize((a.width, round(a.width * logo.height / logo.width)), Image.LANCZOS)
    page = Image.new('RGBA', size, BLUE + (255,))
    page.alpha_composite(logo, ((size[0] - a.width) // 2, a.top))
    page.convert('RGB').save(a.out)


def cutout(a):
    v = np.asarray(Image.open(a.painted).convert('RGB'), np.float32) / 255
    corners = np.concatenate([v[:20, :20], v[:20, -20:], v[-20:, :20], v[-20:, -20:]]).reshape(-1, 3)
    bg = np.median(corners, 0)
    if bg[2] - bg[:2].max() < .5 or np.abs(corners - bg).max() > .15:
        sys.exit('the background is not one flat blue: generate again')
    alpha = 1 - (v[..., 2] - v[..., :2].max(-1)) / (bg[2] - bg[:2].max())
    alpha = np.clip((alpha - .06) / .94, 0, 1)
    rgb = np.clip((v - (1 - alpha[..., None]) * bg) / np.maximum(alpha, .02)[..., None], 0, 1)
    rgb[..., 2] = np.where(alpha < .98, np.minimum(rgb[..., 2], rgb[..., :2].max(-1)), rgb[..., 2])   # no blue rim
    out = Image.fromarray((np.dstack([rgb, alpha]) * 255 + .5).astype(np.uint8))
    if a.rows:
        y0, y1 = (int(x) for x in a.rows.split(','))
        out = out.crop((0, y0, out.width, y1))
    out.crop(out.getchannel('A').point(lambda p: 255 * (p > 12)).getbbox()).save(a.out)


def compose(a):
    screen = Image.open(a.screen).convert('RGB')
    for spec in a.place:
        path, x, y, w = spec.rsplit(',', 3)
        x, y, w = int(x), int(y), int(w)
        layer = Image.open(path).convert('RGBA')
        h = round(w * layer.height / layer.width)
        if x < 0 or y < 0 or x + w > screen.width or y + h > screen.height:
            sys.exit('%s leaves the picture: %d,%d %dx%d on %dx%d' % (path, x, y, w, h, *screen.size))
        if w > layer.width * 1.25:
            print('warning: %s is enlarged %.2f times and will look soft' % (path, w / layer.width))
        layer = layer.resize((w, h), Image.LANCZOS)
        full = Image.new('L', screen.size)
        full.paste(layer.getchannel('A'), (x, y))
        m = np.asarray(full, np.float32) / 255
        s = w / 100                                              # a tight edge shadow and a wide soft one
        dark = np.maximum(gaussian_filter(m, s * .5), .7 * gaussian_filter(m, s * 4)) * a.shadow
        screen = Image.fromarray((np.asarray(screen, np.float32) * (1 - dark[..., None]) + .5).astype(np.uint8))
        screen.paste(layer, (x, y), layer)
        print('%s: %d,%d %dx%d' % (path, x, y, w, h))
    screen.save(a.out, quality=95, subsampling=0) if a.out.lower().endswith(('jpg', 'jpeg')) else screen.save(a.out)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest='cmd', required=True)
    g = s.add_parser('guide')
    g.add_argument('logo')
    g.add_argument('out')
    g.add_argument('--size', default='1024x1536')
    g.add_argument('--top', type=int, default=130)
    g.add_argument('--width', type=int, default=880)
    c = s.add_parser('cutout')
    c.add_argument('painted')
    c.add_argument('out')
    c.add_argument('--rows')
    b = s.add_parser('compose')
    b.add_argument('screen')
    b.add_argument('out')
    b.add_argument('--place', action='append', required=True)
    b.add_argument('--shadow', type=float, default=.55)
    a = p.parse_args()
    {'guide': guide, 'cutout': cutout, 'compose': compose}[a.cmd](a)


if __name__ == '__main__':
    main()
