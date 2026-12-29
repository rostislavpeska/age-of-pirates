#!/usr/bin/env python3
"""Draw the symbols of the banner kit that are plain shapes: the anchor and the cannon of a fleet card.

    python bannerdraw.py [anchor] [cannon] [--out DIR]

Each part is a height map lit from the upper left; bannercut.gild gives it the metal of the other symbols. The shape of the
anchor is measured on the fleet icons of this mod (consulate_american_fleet, pirates_fleet_big), 84 x 94 of their pixels.
Audit 2026-12-29: bannercut needs a painted sheet, nothing here draws a symbol; two simple shapes need no painter.
"""
import argparse
import os

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

import bannercard
import bannercut

K = 14                                                        # drawn pixels for one pixel of the 128 px icon
LIGHT = np.array([-.42, -.62, .66])


def light(height, mask):
    """Grey picture of one part: shaded slopes and a soft highlight."""
    gy, gx = np.gradient(ndimage.gaussian_filter(height, K * .22))
    n = np.dstack([-gx, -gy, np.ones_like(gx)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    lit = np.clip(n @ LIGHT, 0, 1)
    half = LIGHT + [0, 0, 1]
    shine = np.clip(n @ (half / np.linalg.norm(half)), 0, 1) ** 26
    return np.where(mask, .10 + .66 * lit + .30 * shine, 0)


def stack(parts):
    """Lay the parts over each other; each one throws a small shadow on what lies under it."""
    grey, alpha = np.zeros(parts[0][1].shape), np.zeros(parts[0][1].shape)
    for height, mask in parts:
        soft = ndimage.gaussian_filter(np.roll(mask.astype(float), (int(K * .6), int(K * .4)), (0, 1)), K * .8)
        grey = np.where(mask, light(height, mask), grey * (1 - .75 * soft))
        alpha = np.maximum(alpha, mask)
    alpha = ndimage.gaussian_filter(alpha.astype(float), 1.2)
    return Image.fromarray(np.dstack([grey * 255] * 3 + [alpha * 255]).clip(0, 255).astype(np.uint8))


def rod(shape, path):
    """A round bar along (x, y, radius) points in icon pixels."""
    y, x = np.mgrid[0:shape[0], 0:shape[1]] / K
    h = np.zeros(shape)
    for (x0, y0, r0), (x1, y1, r1) in zip(path, path[1:]):
        dx, dy = x1 - x0, y1 - y0
        t = np.clip(((x - x0) * dx + (y - y0) * dy) / max(dx * dx + dy * dy, 1e-9), 0, 1)
        r = r0 + (r1 - r0) * t
        h = np.maximum(h, np.sqrt(np.clip(r * r - (x - x0 - t * dx) ** 2 - (y - y0 - t * dy) ** 2, 0, None)))
    return h * K, h > 0


def blade(shape, points, slope=.8):
    """A flat piece with a ridge in the middle, from its corner points."""
    im = Image.new('1', shape[::-1])
    ImageDraw.Draw(im).polygon([(x * K, y * K) for x, y in points], fill=1)
    m = np.asarray(im)
    return ndimage.distance_transform_edt(m) * slope, m


def curve(points, n=40):
    """Points on a smooth line through three (x, y, radius) points: start, bend, end."""
    a, b, c = (np.array(p, float) for p in points)
    return [tuple((1 - t) ** 2 * a + 2 * t * (1 - t) * b + t * t * c) for t in np.linspace(0, 1, n)]


def anchor():
    shape, m = (98 * K, 90 * K), 45                           # m = the middle of the anchor
    parts = []
    for side in (-1, 1):
        parts.append(rod(shape, curve([(m, 87.5, 6), (m + side * 26, 80, 4.6), (m + side * 36.5, 60, 3)])))
    for side in (-1, 1):                                      # the flukes: tip, outer edge, barb, foot, inner edge
        parts.append(blade(shape, [(m + side * x, y) for x, y in ((39.5, 41), (42, 52), (42.5, 66), (39, 63.5), (33, 65), (31.5, 60), (35, 50))]))
    parts.append(rod(shape, [(m, 8, 3.7), (m, 86, 5)]))
    foot, m_foot = blade(shape, [(m, 96), (m - 19, 85.5), (m - 13, 80.5), (m - 7, 79), (m - 4.6, 74), (m, 70), (m + 4.6, 74), (m + 7, 79), (m + 13, 80.5), (m + 19, 85.5)])
    parts.append((np.sqrt(np.clip(foot * (16 * K - foot), 0, None)) * .8, m_foot))
    parts.append(rod(shape, [(m - 24, 15.5, 3), (m + 24, 15.5, 3)]))
    parts += [rod(shape, [(m + side * 25, 15.5, 4.9), (m + side * 25.4, 15.5, 4.9)]) for side in (-1, 1)]
    parts.append(rod(shape, [(m, 6.6, 5.2), (m, 7.6, 5.2)]))
    return stack(parts)


def cannon(turn=36):
    """A short bronze gun with rings, muzzle to the upper right, the mouth open to the viewer."""
    long, shape = 72, (66 * K, 74 * K)
    y, x = np.mgrid[0:shape[0], 0:shape[1]] / K
    c, s = np.cos(np.radians(turn)), np.sin(np.radians(turn))
    dx, dy = x - 37, y - 33
    along, across = dx * c - dy * s + long / 2, dx * s + dy * c        # 0 = the knob at the back, long = the mouth
    r = np.interp(along, [0, 1.5, 3.2, 4.6, 5.4, 6, 9, 13, long - 7, long - 3.5, long - 2], [0, 2.4, 2.9, 1.9, 1.9, 5.5, 8.4, 9.2, 7.6, 8.8, 8.8], 0, 0)
    for ring in (15, 30, 45, 58):
        r = np.where((abs(along - ring) < 1.7) & (r > 0), r + 1.1, r)
    h = np.sqrt(np.clip(r * r - across ** 2, 0, None))
    body = (h * K, h > 0)
    end = (along - (long - 2)) / 3.4                           # the mouth: an ellipse seen from the front
    lip, hole = end ** 2 + (across / 8.8) ** 2, end ** 2 * 2.6 + (across / 5.6) ** 2
    ring = (np.sqrt(np.clip(1 - ((np.sqrt(lip) - .82) / .2) ** 2, 0, None)) * 2 * K, lip < 1)
    im = stack([body, ring])
    a = np.asarray(im).copy()
    a[hole < 1, :3] = 0
    return Image.fromarray(a)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('names', nargs='*', default=['anchor', 'cannon'])
    ap.add_argument('--out', default=bannercard.KIT)
    a = ap.parse_args(argv)
    for name in a.names:
        im = {'anchor': anchor, 'cannon': cannon}[name]()
        im = im.crop(im.getchannel('A').getbbox())
        k = bannercut.SIDE / max(im.size)
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        bannercut.gild(im).save(os.path.join(a.out, name + '.png'), optimize=True)
        print(name, *im.size)


if __name__ == '__main__':
    main()
