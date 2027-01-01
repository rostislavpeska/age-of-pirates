#!/usr/bin/env python3
"""Draw the symbols of the banner kit that are plain shapes: the anchor and the cannon of a fleet card, and the three signs
of faith (maltese, orthodox, jesuit). A sign is drawn here once; bannercard --badge puts it into a picture.

    python bannerdraw.py [anchor] [cannon] [maltese] [orthodox] [jesuit] [--out DIR]

Each part is a height map lit from the upper left; bannercut.gild gives it the metal of the other symbols. The shape of the
anchor is measured on the fleet icons of this mod (consulate_american_fleet, pirates_fleet_big), 84 x 94 of their pixels.
Audit 2026-12-29: bannercut needs a painted sheet, nothing here draws a symbol; two simple shapes need no painter.
"""
import argparse
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy import ndimage

import bannercard
import bannercut

K = 14                                                        # drawn pixels for one pixel of the 128 px icon
LIGHT = np.array([-.42, -.62, .66])
SERIF = 'timesbd.ttf'                                         # only to draw the letters of the sign again, never at run time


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


def plate(m, cap, slope=.9):
    """A flat piece of metal with a bevelled edge, cap = width of the bevel in icon pixels."""
    d = np.minimum(ndimage.distance_transform_edt(m) / (cap * K), 1)
    return (1 - (1 - d) ** 2) * cap * K * slope, m


def shape_of(polygons, size=100):
    im = Image.new('1', (size * K, size * K))
    for q in polygons:
        ImageDraw.Draw(im).polygon([(x * K, y * K) for x, y in q], fill=1)
    return np.asarray(im)


def maltese():
    """Four arrow heads that meet in the middle, eight points."""
    arm = [(50, 50), (29.5, 2), (50, 14.7), (70.5, 2)]
    turned = [[(50 + (x - 50) * c - (y - 50) * s, 50 + (x - 50) * s + (y - 50) * c) for x, y in arm] for c, s in ((1, 0), (0, 1), (-1, 0), (0, -1))]
    m = shape_of(turned + [[(50, 45.5), (54.5, 50), (50, 54.5), (45.5, 50)]])
    return stack([(ndimage.distance_transform_edt(m) * .75, m)])


def orthodox():
    """Three bars, the lowest one slanted down to the right; every end is a small lily, a groove runs along each bar."""
    w, lines = 3.5, []
    for (x0, y0), (x1, y1) in (((50, 6), (50, 94)), ((35.5, 16.5), (64.5, 16.5)), ((22, 33.5), (78, 33.5)), ((36, 53), (64, 68))):
        n = np.hypot(x1 - x0, y1 - y0)
        lines.append((np.array([x0, y0]), np.array([x1, y1]), np.array([x1 - x0, y1 - y0]) / n))
    parts, groove = [], Image.new('1', (100 * K, 100 * K))
    for a, b, u in lines:
        v = np.array([-u[1], u[0]])
        parts.append([a + v * w, b + v * w, b - v * w, a - v * w])
        for end, o in ((a, -u), (b, u)):
            parts.append([end + o * s + v * q for s, q in ((-3.4, w), (-1.6, 4.6), (-1.4, 7.4), (1.2, 6.6), (1.9, 3.2), (3, 3), (6, 0), (3, -3), (1.9, -3.2), (1.2, -6.6), (-1.4, -7.4), (-1.6, -4.6), (-3.4, -w))])
        ImageDraw.Draw(groove).line([tuple((a + u) * K), tuple((b - u) * K)], fill=1, width=round(1.1 * K))
    h, m = plate(shape_of(parts), 1.3)
    cut = ndimage.gaussian_filter(np.asarray(groove).astype(float), K * .15)
    im = np.asarray(stack([(h - cut * K * .8, m)])).copy()
    im[..., :3] = im[..., :3] * (1 - .6 * cut[..., None])
    return Image.fromarray(im)


def jesuit():
    """The sun of the Society of Jesus: 16 straight and 16 waved rays, in the ring IHS with a cross on the H, three nails."""
    parts = []
    for i in range(32):
        a, long = np.radians(i * 11.25), 48.5 if i % 2 == 0 else 46.5
        along = np.linspace(26.5, long, 40)
        t = (along - along[0]) / (along[-1] - along[0])
        side = np.sin(t * np.pi * 2.6) * 1.35 * t ** .3 if i % 2 else 0 * t
        half = (2.05 if i % 2 == 0 else 1.75) * (1 - t) ** .8
        edge = [(r, s + h) for r, s, h in zip(along, side, half)] + [(r, s - h) for r, s, h in zip(along[::-1], side[::-1], half[::-1])]
        m = shape_of([[(50 + r * np.sin(a) + s * np.cos(a), 50 - r * np.cos(a) + s * np.sin(a)) for r, s in edge]])
        parts.append((ndimage.distance_transform_edt(m) * .8, m))
    y, x = np.mgrid[0:100 * K, 0:100 * K] / K
    d = np.hypot(x - 50, y - 50)
    ring = np.sqrt(np.clip(1.7 ** 2 - (d - 26.2) ** 2, 0, None)) * K
    letters = Image.new('L', (100 * K, 100 * K))
    font = ImageFont.truetype(SERIF, 19 * K)
    for sign, cx in (('I', 34.5), ('H', 49.6), ('S', 65.2)):
        box = font.getbbox(sign)
        ImageDraw.Draw(letters).text((cx * K - (box[0] + box[2]) / 2, 57 * K - box[3]), sign, font=font, fill=255)
    cross = [[(48.7, 27.5), (51.3, 27.5), (51.3, 50.5), (48.7, 50.5)], [(43.8, 32.2), (56.2, 32.2), (56.2, 34.8), (43.8, 34.8)]]
    nails = [[(50 + q * np.cos(b) + s * np.sin(b) + o, 71.5 - s * np.cos(b) + q * np.sin(b)) for q, s in ((0, 0), (.95, 8), (2, 8.4), (1.3, 10), (-1.3, 10), (-2, 8.4), (-.95, 8))] for b, o in ((-.62, -1.6), (0, 0), (.62, 1.6))]
    ihs = ndimage.binary_dilation(np.asarray(letters) > 127, iterations=round(.45 * K)) | shape_of(cross) | shape_of(nails)
    im = np.asarray(stack(parts)).astype(float)
    im[..., 3] *= 1 - np.clip((26.2 - d) * K, 0, 1)            # the middle stays open: the dark ground of the picture
    for h, m in ((ring, ring > 0), plate(ihs, .8)):
        im[m] = np.dstack([light(h, m) * 255] * 3 + [m * 255.])[m]
    return Image.fromarray(im.clip(0, 255).astype(np.uint8))


DRAW = {'anchor': anchor, 'cannon': cannon, 'maltese': maltese, 'orthodox': orthodox, 'jesuit': jesuit}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('names', nargs='*', default=list(DRAW))
    ap.add_argument('--out', default=bannercard.KIT)
    a = ap.parse_args(argv)
    for name in a.names:
        im = DRAW[name]()
        im = im.crop(im.getchannel('A').getbbox())
        k = bannercut.SIDE / max(im.size)
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        bannercut.gild(im).save(os.path.join(a.out, name + '.png'), optimize=True)
        print(name, *im.size)


if __name__ == '__main__':
    main()
