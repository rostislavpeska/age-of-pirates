#!/usr/bin/env python3
"""Cut painted symbols off a flat blue sheet, gild them all in the same way and save them in the banner kit.

    python bannercut.py <sheet.png> <name> [<name> ...] [--widen 1.2] [--out DIR]

The sheet is a grid of two columns; names go in reading order, "-" skips a symbol. --widen makes diagonal handles that
run from the lower right to the upper left thicker (thin ones vanish at 128 px). Longest side in the kit: 440 px.
Audit 2026-12-28: keeps own paintings as a kit; no cutter for this existed. Needs numpy, scipy and Pillow.
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

import bannercard

GILT = [(44, 24, 4), (112, 74, 20), (178, 128, 46), (222, 182, 92), (246, 224, 150), (255, 248, 206), (255, 255, 240)]
SIDE = 440


def cut(sheet):
    """The symbols of a blue sheet as RGBA pictures in reading order."""
    a = np.asarray(Image.open(sheet).convert('RGB')).astype(float)
    alpha = np.clip(1 - (a[..., 2] - np.maximum(a[..., 0], a[..., 1]) - 20) / 170, 0, 1)
    lab, _ = ndimage.label(alpha > .5)
    found = []
    for k, box in enumerate(ndimage.find_objects(lab), 1):
        if (lab[box] == k).sum() < a.shape[0] * a.shape[1] / 260:
            continue
        box = tuple(slice(max(0, q.start - 4), q.stop + 4) for q in box)
        al = alpha[box] * ndimage.binary_dilation(lab[box] == k, iterations=4)
        rgb = a[box].copy()
        rgb[..., 2] = np.minimum(rgb[..., 2], np.minimum(rgb[..., 0], rgb[..., 1]))          # no blue left on the gold
        solid = al > .95
        near = ndimage.distance_transform_edt(~solid, return_distances=False, return_indices=True)
        rgb = rgb[near[0], near[1]]                                                          # edge pixels take the metal
        place = [int((q.start + q.stop) / 2 > n / 2) for q, n in zip(box, a.shape)]
        found.append((place, Image.fromarray(np.dstack([rgb, al * 255]).clip(0, 255).astype(np.uint8))))
    return [im for _, im in sorted(found, key=lambda f: f[0])]


def gild(im):
    """The same metal on every symbol: tones spread like polished gold, bright rim upper left, dark rim opposite."""
    a = np.asarray(im).astype(float)
    al = a[..., 3] / 255
    v = a[..., :3] @ [.3, .59, .11] / 255
    solid = np.sort(v[al > .95])
    rank = np.searchsorted(solid, ndimage.gaussian_filter(v, 1.2)) / len(solid)
    spread = np.interp(rank, [0, .05, .25, .5, .75, .95, 1], [.10, .24, .48, .65, .80, .95, 1])
    lo, hi = np.percentile(solid, [1, 99])
    plain = np.clip((v - lo) / max(hi - lo, 1e-6), 0, 1) ** 1.35
    t = .5 * spread + .5 * plain + .6 * (v - ndimage.gaussian_filter(v, 5))
    p = np.pad(al, 12)
    for blur, off, k in ((1.6, 3, .30), (4.5, 7, .22)):
        g = ndimage.gaussian_filter(p, blur)
        t = t + k * (np.roll(g, (-off, -off), (0, 1)) - np.roll(g, (off, off), (0, 1)))[12:-12, 12:-12]
    rgb = np.dstack([np.interp(t, np.linspace(0, 1, len(GILT)), [c[i] for c in GILT]) for i in range(3)])
    return Image.fromarray(np.dstack([rgb, a[..., 3]]).clip(0, 255).astype(np.uint8))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('sheet')
    ap.add_argument('names', nargs='+')
    ap.add_argument('--widen', type=float, default=1)
    ap.add_argument('--out', default=bannercard.KIT)
    a = ap.parse_args(argv)
    found = cut(a.sheet)
    if len(found) != len(a.names):
        sys.exit(f'{len(found)} symbols on the sheet, {len(a.names)} names given')
    for im, name in zip(found, a.names):
        if name == '-':
            continue
        if a.widen != 1:
            im = im.rotate(45, Image.BICUBIC, expand=True)
            im = im.resize((im.width, round(im.height * a.widen)), Image.LANCZOS).rotate(-45, Image.BICUBIC, expand=True)
            im = im.crop(im.getbbox())
        k = SIDE / max(im.size)
        size = (round(im.width * k), round(im.height * k))
        small = im.convert('RGB').resize(size, Image.LANCZOS)
        small.putalpha(im.getchannel('A').resize(size, Image.LANCZOS))
        gild(small).save(os.path.join(a.out, name + '.png'), optimize=True)
        print(name, *size)
    return 0


if __name__ == '__main__':
    sys.exit(main())
