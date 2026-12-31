"""Finish a painted emblem (a badge, a tool, an animal) as a 512 portrait of a building; free, nothing leaves this PC.

    python .claude/skills/icon-forge/scripts/emblem_portrait.py PAINTING.png OUT.png --key green|magenta|alpha|dark
        [--scale .94] [--sat .86] [--ground water] [--shift X Y]

green, magenta: painted on that one flat colour; the colour is cut away and none of it stays on the edges.
alpha: the painting has its own transparency. dark: painted on a dark ground (glass, fur), which melts into ours.
The ground and the glow are those of building_portrait.py, so every building of the mod stands in the same light.
water: the slightly blue ground of everything that lies under water.
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage as nd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import building_portrait as bp  # noqa: E402

WATER = np.array((.68, 1.06, 1.62))
KEYS = {'green': lambda a: a[..., 1] - np.maximum(a[..., 0], a[..., 2]),
        'magenta': lambda a: np.minimum(a[..., 0], a[..., 2]) - a[..., 1]}


def cut(a, key):
    """(colour, opacity) of a painting on one flat colour"""
    k = KEYS[key](a)
    border = np.concatenate([k[:6].ravel(), k[-6:].ravel(), k[:, :6].ravel(), k[:, -6:].ravel()])
    full = float(np.percentile(border, 60))
    if full < .5:
        raise ValueError('the painting does not stand on flat %s' % key)
    al = 1 - np.clip((k - .10) / (full * .72 - .10), 0, 1)
    al[k > full * .75] = 0
    solid = nd.binary_erosion(al > .97, iterations=1)
    near = nd.distance_transform_edt(~solid, return_distances=False, return_indices=True)
    rgb = np.where(solid[..., None], a, a[near[0], near[1]])            # the edge takes its colour from inside
    spill = np.clip(KEYS[key](rgb) - .01, 0, 1) * (nd.distance_transform_edt(al > .5) < 9)
    if key == 'green':
        rgb[..., 1] -= spill
    else:
        rgb[..., 0] -= spill
        rgb[..., 2] -= spill
    return rgb.clip(0, 1), al


def place(rgb, al, scale=.94, shift=(0, 0)):
    """(512, 512, 4) with the emblem in the middle, its longer side `scale` of the picture; colour multiplied by opacity"""
    ys, xs = np.where(al > .5)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    m = 4
    q = np.dstack([rgb * al[..., None], al])
    q = np.pad(q, ((m, m), (m, m), (0, 0)))[y0:y1 + 2 * m, x0:x1 + 2 * m]
    f = 512 * scale / max(y1 - y0, x1 - x0)
    w, h = round(q.shape[1] * f), round(q.shape[0] * f)
    q = bp.shrink(q, w, h, 1)
    c = np.zeros((512 + 2 * h, 512 + 2 * w, 4))
    y, x = h + (512 - h) // 2 + shift[1], w + (512 - w) // 2 + shift[0]
    c[y:y + h, x:x + w] = q
    return c[h:h + 512, w:w + 512]


def tone(rgb, sat):
    g = (rgb @ bp.LUMA)[..., None]
    return ((g + (rgb - g) * sat) * (.95 + .10 * np.clip((g - .35) / .3, -1, 1))).clip(0, 1)


def still(dark=True):
    """the stock backdrop without its brush stains"""
    g = nd.gaussian_filter(bp.pc.backdrop(), (36, 36, 0), mode='nearest')
    return g if dark else g * WATER


def melt(a, scale=1., sat=.86):
    """a painting on its own dark ground (glass, fur): what is darker than our ground around it melts away, the glow comes behind"""
    a = tone(a, sat)
    n = a.shape[0]
    if scale < 1:
        big = np.empty((round(n / scale),) * 2 + (3,))
        big[:] = np.median(np.concatenate([a[:4].reshape(-1, 3), a[:, :4].reshape(-1, 3), a[:, -4:].reshape(-1, 3)]), 0)
        o = (big.shape[0] - n) // 2
        big[o:o + n, o:o + n] = a
        a = big
    elif scale > 1:
        o = round(n * (1 - 1 / scale) / 2)
        a = a[o:n - o, o:n - o]
    a = bp.shrink(a, 512, 512, 1) * 255
    body = nd.binary_closing(np.pad(nd.maximum_filter(a.max(-1), 3) > 50, 30), iterations=9)[30:-30, 30:-30]
    lab, k = nd.label(nd.binary_fill_holes(body))
    size = np.bincount(lab.ravel())
    size[0] = 0
    body = np.pad(size[lab] > .01 * lab.size, 30, mode='edge')
    halo = bp.pc.soft_halo(nd.gaussian_filter(body.astype(float), 6)[30:-30, 30:-30])
    al = nd.gaussian_filter(nd.binary_erosion(body, iterations=7).astype(float), 5)[30:-30, 30:-30, None]
    out = np.maximum(a, still()) * al + np.maximum(a, still() + .55 * halo) * (1 - al)      # no cut line in fur or glass
    return Image.fromarray(out.clip(0, 255).round().astype('uint8'))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('painting')
    ap.add_argument('out')
    ap.add_argument('--key', required=True, choices=('green', 'magenta', 'alpha', 'dark'))
    ap.add_argument('--scale', type=float, default=.94, help='longer side of the emblem, as a part of the picture')
    ap.add_argument('--sat', type=float, default=.86)
    ap.add_argument('--ground', default='stock', choices=('stock', 'water'))
    ap.add_argument('--shift', type=int, nargs=2, default=(0, 0))
    o = ap.parse_args()
    im = Image.open(o.painting)
    a = np.asarray(im.convert('RGBA'), float) / 255
    if o.key == 'dark':
        melt(a[..., :3], o.scale, o.sat).save(o.out)
        return
    try:
        rgb, al = (a[..., :3], a[..., 3]) if o.key == 'alpha' else cut(a[..., :3], o.key)
    except ValueError as e:
        sys.exit(str(e))
    bp.compose(place(tone(rgb, o.sat), al, o.scale, o.shift), still(o.ground == 'stock')).save(o.out)


if __name__ == '__main__':
    main()
