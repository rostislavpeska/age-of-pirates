"""Finish a building render (transparent background) as a 512 portrait in the house style; free, nothing leaves this PC.

    python .claude/skills/icon-forge/scripts/building_portrait.py RENDER.png OUT.png --width 446 --top 12 --foot 40 [--centre 256 --side 0 --sun 1 --sat 1.45 --con 1.12]

Calm brush-like planes with the sharp detail back on top, light stone kept below white, warm light and cool shade, a thin dark
contour, then the stock backdrop and the soft halo of portrait_compose.py. Towers, domes and both
sides stay inside the picture; the foot may run out at the bottom, by --foot rows at most. A close-up of a tower:
large --width, --centre moves it, --side and --foot say how much of the rest may leave the picture; the top never does.
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image, ImageFilter
from scipy import ndimage as nd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import portrait_compose as pc  # noqa: E402

SIZE, LUMA = 512, np.array([.3, .59, .11])


def planes(a, r=5):
    """every point takes the calmest of its four neighbour squares (Kuwahara filter): flat planes, sharp edges"""
    a = np.pad(a, ((16, 16), (16, 16), (0, 0)), mode='edge')
    g, k, h = a @ LUMA, r + 1, r // 2
    mean = [nd.uniform_filter(a[..., c], k, mode='nearest') for c in range(3)]
    var = nd.uniform_filter(g * g, k, mode='nearest') - nd.uniform_filter(g, k, mode='nearest') ** 2
    corners = [(-h, -h), (-h, h), (h, -h), (h, h)]
    best = np.stack([np.roll(var, (-y, -x), (0, 1)) for y, x in corners]).argmin(0)[None]
    out = [np.take_along_axis(np.stack([np.roll(m, (-y, -x), (0, 1)) for y, x in corners]), best, 0)[0] for m in mean]
    return np.stack(out, -1)[16:-16, 16:-16]


def shrink(a, w, h, how):
    return np.stack([np.asarray(Image.fromarray(a[..., c].astype('f4')).resize((w, h), how))
                     for c in range(a.shape[-1])], -1).clip(0, 1)


def paint(render, width, top, centre=256, sun=1., sat=1.45, con=1.12, warm=(1.07, 1., .90), cool=(.90, .93, 1.06), foot=0,
          side=0):
    """(512, 512, 4) float, colour already multiplied by the fourth channel"""
    im = render.convert('RGBA')
    im = im.crop(im.getbbox())
    w, h = width * 2, round(width * 2 * im.height / im.width)
    x0, y0, big = centre * 2 - width, top * 2, SIZE * 2
    if x0 < -2 * side or x0 + w > big + 2 * side or y0 < 0 or y0 + h > big + 2 * foot:
        raise ValueError('the building leaves the picture: %d x %d at %d,%d of 512' % (width, h // 2, x0 // 2, top))
    a = np.asarray(im, float) / 255
    a[..., :3] *= a[..., 3:]
    c = np.zeros((big, big, 4))
    left = max(x0, 0)
    s = shrink(a, w, h, 3)[:big - y0, left - x0:big - x0]
    c[y0:y0 + s.shape[0], left:left + s.shape[1]] = s
    al = c[..., 3]
    rgb = c[..., :3] / np.maximum(al, .02)[..., None]
    near = nd.distance_transform_edt(~nd.binary_erosion(al > .6), return_distances=False, return_indices=True)
    rgb = rgb[near[0], near[1]].clip(0, 1)                              # clean colour under the soft edge
    rgb = (planes(rgb) + .55 * (rgb - nd.gaussian_filter(rgb, (2.2, 2.2, 0)))).clip(0, 1)
    g = rgb @ LUMA
    v = g * sun
    v = np.where(v > .62, .62 + .30 * np.tanh((v - .62) / .36), v).clip(0, 1)      # light stone keeps its drawing
    v = np.clip(.5 + (v - .46) * con, 0, 1)
    v = .45 * v * v * (3 - 2 * v) + .55 * v
    t = np.clip((v - .25) / .45, 0, 1)[..., None]
    col = (g[..., None] + (rgb - g[..., None]) * sat) * (v / np.maximum(g, .02))[..., None]
    col *= np.array(cool) * (1 - t) + np.array(warm) * t
    around = nd.gaussian_filter(v * al, 14) / np.maximum(nd.gaussian_filter(al, 14), .02)
    col *= (1 + .30 * (v - around))[..., None]
    rim = (al > .5) & ~nd.binary_erosion(np.pad(al > .5, 3, mode='edge'), iterations=3)[3:-3, 3:-3]
    col *= (1 - .45 * nd.gaussian_filter(rim, .8, output=float).clip(0, 1))[..., None]
    return shrink(np.dstack([col.clip(0, 1) * al[..., None], al]), SIZE, SIZE, 1)


def compose(q, ground=None):
    """on the stock backdrop without its brush stains, with the soft halo; only the building is sharpened, never its outline"""
    al = q[..., 3:]
    ground = nd.gaussian_filter(pc.backdrop(), (36, 36, 0), mode='nearest') if ground is None else ground
    body = q[..., :3] / np.maximum(al, .02)
    near = nd.distance_transform_edt(al[..., 0] < .9, return_distances=False, return_indices=True)
    body = np.where(al > .9, body, body[near[0], near[1]])
    body = Image.fromarray((body.clip(0, 1) * 255).round().astype('uint8')).filter(ImageFilter.UnsharpMask(.8, 55, 1))
    out = (ground + pc.soft_halo(al[..., 0])) * (1 - al) + np.asarray(body, float) * al
    return Image.fromarray(out.clip(0, 255).round().astype('uint8'))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('render')
    ap.add_argument('out')
    ap.add_argument('--width', type=int, default=390, help='width of the building in the 512 picture')
    ap.add_argument('--top', type=int, default=16, help='first row of the building')
    ap.add_argument('--foot', type=int, default=0, help='rows of the foot that may run out at the bottom')
    ap.add_argument('--centre', type=int, default=256, help='column of the middle of the building')
    ap.add_argument('--side', type=int, default=0, help='columns that may leave the picture on the left or right')
    for n, v in (('sun', 1.), ('sat', 1.45), ('con', 1.12)):
        ap.add_argument('--' + n, type=float, default=v)
    o = ap.parse_args()
    try:
        q = paint(Image.open(o.render), o.width, o.top, sun=o.sun, sat=o.sat, con=o.con, foot=o.foot, side=o.side, centre=o.centre)
    except ValueError as e:
        sys.exit(str(e))
    compose(q).save(o.out)


if __name__ == '__main__':
    main()
