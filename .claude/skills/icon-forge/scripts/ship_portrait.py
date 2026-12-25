"""Ship portrait (512) and icon (128) in the vanilla look: stock water, fixed position, one generated image (owner 2026-12-24).

Input: the folder written by ship_render.py. Two steps, both free and repeatable; the paid image call sits between them.

    python .claude/skills/icon-forge/scripts/ship_portrait.py guide  RENDER_DIR GUIDE.jpg
        # stock water + shadow + ink outline + ship, player-colour parts white. Give this to the image model as the
        # picture to EDIT, with two vanilla ship portraits as style references.
    python .claude/skills/icon-forge/scripts/ship_portrait.py finish RENDER_DIR PAINTED.png OUT_portrait.png
        --icon OUT_icon.png [--icon-crop X,Y,W]
        # GUIDE.jpg itself may stand in for PAINTED: a complete portrait without any paid call.

finish lays the painted ship back on the exact stock water (backdrops/water_ship_portrait.png), so every ship shares one
background, and makes the player-colour parts transparent over light grey (the game multiplies the colour into them,
pccheck.py). It stops when the painting moved away from the render: then the player colour would land beside its parts.
"""
import argparse
import io
import os
import sys
import tempfile

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter, sobel

HERE = os.path.dirname(os.path.abspath(__file__))
WATER = os.path.join(HERE, '..', 'backdrops', 'water_ship_portrait.png')
N, OUT = 1024, 512
FRAME = os.path.join(tempfile.gettempdir(), 'aoe3_ship_icon_frame_v2.npz')
SHADOW, INK, INK_PX = .72, np.array([14, 12, 12], np.float32) / 255, 4.5
MAX_SHIFT, MIN_MATCH = 3.0, .45


def load(path, mode='RGBA'):
    return np.asarray(Image.open(path).convert(mode).resize((N, N), Image.LANCZOS), np.float32) / 255


def layers(d):
    ship = load(os.path.join(d, 'ship_pc.png' if os.path.isfile(os.path.join(d, 'ship_pc.png')) else 'ship.png'))
    solid = ship[..., 3] > .5
    ink = np.clip(INK_PX - distance_transform_edt(~solid), 0, 1)
    sh = gaussian_filter(load(os.path.join(d, 'shadow.png'))[..., 3], 5) * SHADOW
    sea = load(WATER, 'RGB') * (1 - sh[..., None] * np.array([1, .82, .74]))
    return ship, np.maximum(ink, ship[..., 3]), sea


def guide(d):
    ship, cover, sea = layers(d)
    rgb = ship[..., :3]
    rgb = np.clip((rgb - .5) * 1.14 + .56, 0, 1)                                       # the crisp, bright vanilla look
    rgb = np.clip(rgb + (rgb - gaussian_filter(rgb, (1.6, 1.6, 0))) * .8, 0, 1)
    out = sea * (1 - cover[..., None]) + INK * cover[..., None]
    return out * (1 - ship[..., 3:]) + rgb * ship[..., 3:]


def edges(rgb):
    g = gaussian_filter(rgb.mean(-1), 2)
    return np.hypot(sobel(g, 0), sobel(g, 1))


def registration(a, b, area):
    """(shift in px, correlation) of the edges of two pictures inside `area`."""
    w = gaussian_filter(area.astype(np.float32), 6)
    x, y = (edges(v) * w for v in (a, b))
    x, y = x - x.mean(), y - y.mean()
    c = np.fft.ifft2(np.fft.fft2(x) * np.conj(np.fft.fft2(y))).real
    i, j = np.unravel_index(c.argmax(), c.shape)
    return float(np.hypot((i + N // 2) % N - N // 2, (j + N // 2) % N - N // 2)), float(c.max() / np.sqrt((x * x).sum() * (y * y).sum()))


def finish(d, painted, force=False):
    ship, cover, sea = layers(d)
    art = load(painted, 'RGB')
    shift, match = registration(art, guide(d), cover > .5)
    print('painting against render: moved %.1f px, edge match %.2f' % (shift, match))
    if (shift > MAX_SHIFT or match < MIN_MATCH) and not force:
        sys.exit('the painting does not sit on the render (limits %.0f px, %.2f): generate again' % (MAX_SHIFT, MIN_MATCH))
    k = np.clip(gaussian_filter(cover, 1.2) * 1.25, 0, 1)[..., None]
    out = sea * (1 - k) + art * k
    alpha = np.ones((N, N), np.float32)
    pc = os.path.join(d, 'pc_mask.png')
    if os.path.isfile(pc):
        m = load(pc, 'RGB')[..., 0]
        lum = out.mean(-1)
        on = m > .5
        if on.any():
            grey = np.clip(.72 + (lum - np.median(lum[on])) * .8, .30, .96)[..., None]
            out = out * (1 - m[..., None]) + grey * m[..., None]
            alpha = 1 - m
    rgb = Image.fromarray((out * 255 + .5).clip(0, 255).astype(np.uint8)).resize((OUT, OUT), Image.LANCZOS)
    rgb.putalpha(Image.fromarray((alpha * 255).astype(np.uint8)).resize((OUT, OUT), Image.LANCZOS))
    return rgb


def icon_frame():
    """(frame colour, share of art, window) measured on the vanilla ship icons: there the art fades into the frame, while
    borders/unit_border.png has a hard black ring. Built once from the game archives, cached in the temp folder."""
    if os.path.isfile(FRAME):
        z = np.load(FRAME)
        return z['frame'], z['art'], tuple(z['window'])
    sys.path.insert(0, os.path.join(HERE, '..', '..', 'aoe3de-bar-archives', 'scripts'))
    import bartool
    idx = bartool.build_index(bartool.find_game_dir())
    stack = []
    for k in idx:
        name = k.rsplit('/', 1)[-1]
        if '/naval/' in k and name.endswith('_icon.png') and not name.startswith('hc_') and 'resources/art/units' in k:
            v = np.asarray(Image.open(io.BytesIO(bartool.read_entry(idx[k]))).convert('RGB'), np.float32) / 255
            if v.shape[:2] == (128, 128):
                stack.append(v)
    s = np.stack(stack)
    ref = np.median(s, 0)
    same = np.abs(s - ref).max(-1) < .06
    s = s[same[:, :6].mean((1, 2)) > .8]                                  # only icons that carry this very frame
    if len(s) < 5:
        sys.exit('only %d vanilla ship icons share a frame' % len(s))
    med = np.median(s, 0)
    blue = med[..., 2]                                                    # white stone, black ring, then the sea
    runs = (blue[40:88].mean(0), blue[40:88].mean(0)[::-1], blue[:, 40:88].mean(1), blue[:, 40:88].mean(1)[::-1])
    ring = [4 + int(np.argmin(r[4:24])) for r in runs]                    # darkest line of the ring on each side
    x0, x1, y0, y1 = ring[0] + 1, 128 - ring[1] - 1, ring[2] + 1, 128 - ring[3] - 1
    yy, xx = np.mgrid[:128, :128]
    depth = np.minimum.reduce([xx - x0, x1 - 1 - xx, yy - y0, y1 - 1 - yy])
    far = np.median(blue[(depth > 12) & (depth < 20)])
    art, level = np.zeros((128, 128), np.float32), 0.0
    for d in range(13):                                                   # how much of the art shows at each depth
        level = max(level, min(1.0, float(np.median(blue[depth == d])) / far))
        art[depth == d] = level
    art[depth > 12] = 1
    frame = np.where((depth < 0)[..., None], med, 0)
    np.savez(FRAME, frame=frame, art=art, window=np.array([x0, y0, x1, y1]))
    print('ship icon frame from %d vanilla icons, window %d,%d-%d,%d' % (len(s), x0, y0, x1, y1))
    return frame, art, (x0, y0, x1, y1)


def icon(im, crop=None):
    frame, art, (x0, y0, x1, y1) = icon_frame()
    x, y, w = crop or (0, 0, OUT)
    h = w * (y1 - y0) / (x1 - x0)
    y += (w - h) / 2
    box = (x, y, x + w, y + h)
    size = (x1 - x0, y1 - y0)
    rgb, a = im.convert('RGB').resize(size, Image.LANCZOS, box=box), im.getchannel('A').resize(size, Image.LANCZOS, box=box)
    v = np.asarray(rgb, np.float32) / 255
    v = np.clip(v + (v - gaussian_filter(v, (.8, .8, 0))) * .5, 0, 1)
    out, alpha = frame.copy(), np.ones((128, 128), np.float32)
    out[y0:y1, x0:x1] = v
    out = out * np.where(art > 0, art, 1)[..., None]
    alpha[y0:y1, x0:x1] = np.asarray(a, np.float32) / 255
    return Image.fromarray((np.dstack([out, alpha]) * 255 + .5).clip(0, 255).astype(np.uint8))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest='step', required=True)
    g = s.add_parser('guide')
    f = s.add_parser('finish')
    for q in (g, f):
        q.add_argument('render')
    g.add_argument('out')
    f.add_argument('painted')
    f.add_argument('out')
    f.add_argument('--icon')
    f.add_argument('--icon-crop', help='X,Y,W square of the 512 portrait shown on the icon; default the whole picture')
    f.add_argument('--force', action='store_true')
    a = p.parse_args()
    if a.step == 'guide':
        im = Image.fromarray((guide(a.render) * 255 + .5).astype(np.uint8))
        im.save(a.out, quality=95)
        return
    im = finish(a.render, a.painted, a.force)
    im.save(a.out)
    if a.icon:
        icon(im, tuple(map(int, a.icon_crop.split(','))) if a.icon_crop else None).save(a.icon)


if __name__ == '__main__':
    main()
