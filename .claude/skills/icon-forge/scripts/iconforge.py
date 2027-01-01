#!/usr/bin/env python3
"""Composite artwork into an Age of Empires III icon border, or crop a portrait.

    python iconforge.py <art.png> <out.png> [options]

      --kind tech|unit|ability|building|team|card|big|portrait|politician   (default tech)
                        (card = the same blue rim as ability, kept for bannercard.py)
      --full            art fills the canvas, so its outer 9 px lie hidden under the
                        rim: use it when a frame is already painted into the art
      --inset 0.06      trim a fraction off each edge of the source first
      --fit cover|contain                                   (default cover)
      --reframe         the source is a finished 128 px icon with the old frame and its
                        own art is lost: takes the old glass off, stretches the outer
                        12 px over the few that were never visible, frames it anew
      --size N          output size; portraits default to 512
                        (politician = 512x1024 card portrait, no border)
      --cut X,Y[,W]     politician only: cut a W x 2W window (default 512x1024, i.e.
                        native scale) with its top-left at X,Y and scale it to the
                        card; W < 512 zooms in - use it to match head sizes across a set
      --disabled        also write <out>_disabled.png
      --toggle          a switchable card (tactic button): writes <out>_off.png and
                        <out>_on.png, the second with the green check. Blue
                        ability border unless --kind says otherwise

Borders ship alongside this script in ../borders, so nothing depends on a local
OneDrive path. portrait uses no border at all, and politician is the 512x1024
(1:2) card portrait every entry in data/politicianmods.xml uses - no border,
RGB, the source is cover-cropped to 1:2 (a 2:3 generation loses its outer sides).

    128x128 borders    opening (9,9)-(119,119)     ->  110x110
    big_border 270x410 opening measured from its alpha

The art always lies under the WHOLE opening, up to the solid rim. Inside the rim
there is glass: a thin light line at the top, a fainter one on the left, a shadow
at the right and at the bottom (GLASS, measured on the game's own icons). The
glass drawn into the 128 px border files is not used: its light line is a solid
white bar, and it is see-through well outside its clear middle, so art laid only
into that middle showed a white line all round it (owner, 2026-12-28).
framecheck.py looks at every icon this script writes; exit 1 names the fault.
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image

import framecheck

HERE = os.path.dirname(os.path.abspath(__file__))
BORDERS = os.path.join(HERE, '..', 'borders')
NAMES = {'tech': 'tech_border.png', 'unit': 'unit_border.png',
         'ability': 'ability_border.png', 'building': 'building_border.png',
         'team': 'team_tech.png', 'big': 'big_border.png', 'card': 'ability_border.png',
         'nature': 'nature_border.png', 'mine': 'mine_border.png'}
PORTRAIT_DEFAULT = 512
POLITICIAN_SIZE = (512, 1024)


def opening(border):
    """The box inside the solid rim: everything a border does not cover completely."""
    a = border.split()[3]
    box = a.point(lambda v: 255 if v < 250 else 0).getbbox()
    if box is None:
        sys.exit('border has no opening')
    return box


def resize_keep_rgb(im, size):
    """Resize RGBA without premultiplying: Pillow's RGBA resize writes RGB (0,0,0) under every alpha-0 pixel, and the
    game multiplies the player colour into that RGB, so a transparent player-colour area turns black in game
    (pccheck.py; Korean monk portraits 2026-10-09). RGB and alpha are resized separately."""
    if im.size == tuple(size):
        return im.copy()
    rgb = im.convert('RGB').resize(size, Image.LANCZOS)
    rgb.putalpha(im.getchannel('A').resize(size, Image.LANCZOS))
    return rgb


def composite_keep_rgb(base, over):
    """Lays over on base and keeps a player-colour area (see-through, light RGB) in player colour under half-clear glass.

    The game shows RGB * (alpha + (1 - alpha) * player colour). Of a pixel under glass one part therefore looks the same
    for every player (the glass and the solid part of the art) and one part takes his colour. Ordinary compositing would
    store the dark glass colour for both: a black strip along the frame (2026-12-28, five unit icons)."""
    b = np.asarray(base, dtype=np.float32) / 255
    o = np.asarray(over, dtype=np.float32) / 255
    ba, oa = b[..., 3:], o[..., 3:]
    out_a = oa + ba * (1 - oa)
    blend = (o[..., :3] * oa + b[..., :3] * ba * (1 - oa)) / np.maximum(out_a, 1e-6)
    rgb = np.where(out_a > 1e-6, blend, b[..., :3])
    rgb = np.where(oa > 1e-6, rgb, b[..., :3])           # nothing on top: the art's own colour, unchanged
    same = o[..., :3] * oa + b[..., :3] * ba * (1 - oa)
    coloured = b[..., :3] * (1 - ba) * (1 - oa)
    coat = (oa > 1e-6) & (coloured.mean(-1, keepdims=True) > .02)
    rgb = np.where(coat, same + coloured, rgb)
    out_a = np.where(coat, same.sum(-1, keepdims=True) / np.maximum((same + coloured).sum(-1, keepdims=True), 1e-6), out_a)
    return Image.fromarray((np.concatenate([rgb, out_a], -1) * 255 + 0.5).clip(0, 255).astype(np.uint8))


def fit(art, size, mode):
    tw, th = size
    if mode == 'contain':
        out = Image.new('RGBA', size, (0, 0, 0, 0))
        s = min(tw / art.width, th / art.height, 1)
        c = resize_keep_rgb(art, (max(1, round(art.width * s)), max(1, round(art.height * s))))
        out.paste(c, ((tw - c.width) // 2, (th - c.height) // 2))
        return out
    # cover: scale so the shorter axis fills, then centre-crop the overflow
    s = max(tw / art.width, th / art.height)
    r = resize_keep_rgb(art, (max(1, round(art.width * s)), max(1, round(art.height * s))))
    return r.crop(((r.width - tw) // 2, (r.height - th) // 2,
                   (r.width - tw) // 2 + tw, (r.height - th) // 2 + th))


# The glass edge inside the rim: (alpha, grey) for the seven pixels next to it, measured per side on the game's own icons.
RIM = 9
GLASS = {
    'left': [(238, 5), (169, 15), (91, 30), (34, 102), (21, 233), (24, 255), (14, 255)],
    'right': [(234, 5), (193, 15), (165, 20), (133, 20), (123, 17), (83, 16), (16, 22)],
    'top': [(221, 4), (137, 47), (89, 119), (64, 218), (60, 255), (58, 255), (26, 255)],
    'bottom': [(212, 2), (154, 5), (123, 7), (107, 9), (110, 8), (93, 8), (30, 12)],
}
ICONS = ('data', 'wpfg', 'resources', 'images', 'icons', 'command')
CHOSEN = ('aztecaltar/settler', 'aztecaltar/eagle', 'aztecaltar/jaguar', 'aztecaltar/canoe', 'aztecaltar/priest', 'aztecaltar/healer',
          'aztecaltar/skull', 'cossack_dragoons', 'cossack_outlaw', 'school/damage', 'cogtrade')


def load_border(kind):
    """The border of a kind. For the 128 px ones: the rim of the file, and inside it GLASS instead of the drawn glass."""
    b = np.array(Image.open(os.path.join(BORDERS, NAMES[kind])).convert('RGBA'))
    if b.shape[:2] != (128, 128):
        return Image.fromarray(b)
    b[..., 3] = 255
    last = 127 - RIM
    for y in range(RIM, last + 1):
        for x in range(RIM, last + 1):
            depth = {'right': last - x, 'bottom': last - y, 'left': x - RIM, 'top': y - RIM}
            side = min(depth, key=depth.get)
            alpha, grey = GLASS[side][depth[side]] if depth[side] < 7 else (0, 0)
            if side in ('left', 'top') and max(x, y) < RIM + 7:            # there the light line runs round the corner
                la, lg = GLASS['left'][depth['left']]
                ta, tg = GLASS['top'][depth['top']]
                alpha = la + ta * (1 - la / 255)
                grey = (lg * la + tg * ta * (1 - la / 255)) / alpha
            b[y, x] = round(grey), round(grey), round(grey), round(alpha)
    return Image.fromarray(b)


def unglass(icon, kind):
    """The art of a finished icon whose source is lost, 110x110. Where the old drawn glass let more than half of the
    picture through it is computed back; the outer 12 px of that are stretched over the few px that were never visible
    (mirrored ones showed kinks at the frame)."""
    a = np.asarray(icon, dtype=float)
    old = np.asarray(Image.open(os.path.join(BORDERS, NAMES[kind])).convert('RGBA'), dtype=float)
    if a.shape != (128, 128, 4) or old.shape != a.shape:
        sys.exit('--reframe needs a finished 128x128 icon')
    cover = old[..., 3:] / 255
    art = a.copy()
    art[..., :3] = ((a[..., :3] - old[..., :3] * cover) / np.maximum(1 - cover, .5)).clip(0, 255)
    good = (cover[..., 0] < .5) & (a[..., 3] > 250)

    def source(line):
        """For each of the 110 px of the opening the place in the old icon it is read from."""
        first = next(i for i in range(RIM, 40) if line[i:i + 6].min() > .5)
        last = next(i for i in range(127 - RIM, 87, -1) if line[i - 5:i + 1].min() > .5)
        i = np.arange(RIM, 128 - RIM, dtype=float)
        for end, edge, way in ((RIM, first, 1), (127 - RIM, last, -1)):
            band = 12 + abs(edge - end)
            t = np.clip(1 - (i - end) * way / band, 0, 1)                  # 1 at the rim, 0 where the picture stays as it was
            i = i + way * abs(edge - end) * t ** 2
        return i

    def read(m, at):
        lo = np.floor(at).astype(int)
        k = (at - lo).reshape(-1, *[1] * (m.ndim - 1))
        return m[lo] * (1 - k) + m[np.minimum(lo + 1, len(m) - 1)] * k
    rows, cols = source(good[:, 24:104].mean(1)), source(good[24:104].mean(0))
    art = read(read(art, rows).swapaxes(0, 1), cols).swapaxes(0, 1)
    return Image.fromarray(art.round().astype(np.uint8))


def check_mark():
    """The green check, solved from finished off/on cards of this mod: on = off * (1 - alpha) + alpha * check."""
    root = os.environ.get('AOP_ROOT') or os.path.join(os.path.dirname(os.path.abspath(__file__)), *['..'] * 4)
    pairs = [[os.path.join(root, *ICONS, f'{n}_{state}.png') for state in ('off', 'on')] for n in CHOSEN]
    pairs = [p for p in pairs if all(map(os.path.exists, p))]
    if len(pairs) < 6:
        raise SystemExit('--toggle needs the finished cards of the mod (icons/command/aztecaltar ...). '
                         'In a sparse checkout set AOP_ROOT to a full one.')
    off, on = (np.stack([np.asarray(Image.open(p[i]).convert('RGB'), dtype=float) for p in pairs]) for i in (0, 1))
    x, y = off - off.mean(0), on - on.mean(0)
    spread = (x ** 2).sum((0, 3))
    keep = np.where(spread > 200, np.clip((x * y).sum((0, 3)) / np.maximum(spread, 1), 0, 1), 1)[..., None]
    keep[(spread <= 200) & (abs(on - off).mean((0, 3)) > 16)] = 0         # every card has the same rim there: the check covers it
    alpha = np.where(1 - keep < .02, 0, 1 - keep)
    colour = (on.mean(0) - keep * off.mean(0)) / np.maximum(alpha, .02)
    return Image.fromarray(np.concatenate([colour, alpha * 255], -1).round().clip(0, 255).astype(np.uint8))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('art')
    ap.add_argument('out')
    ap.add_argument('--kind', default=None,
                    choices=sorted(NAMES) + ['portrait', 'politician'])
    ap.add_argument('--inset', type=float, default=0.0)
    ap.add_argument('--fit', default='cover', choices=('cover', 'contain'))
    ap.add_argument('--full', action='store_true')
    ap.add_argument('--reframe', action='store_true')
    ap.add_argument('--size', type=int, default=0,
                    help='output size; portraits default to 512, bordered kinds '
                         'default to the border resolution')
    ap.add_argument('--disabled', action='store_true')
    ap.add_argument('--toggle', action='store_true')
    ap.add_argument('--cut', default='', help='politician: X,Y of a native-scale 512x1024 window')
    a = ap.parse_args(argv)
    a.kind = a.kind or ('ability' if a.toggle else 'tech')
    if a.toggle and a.kind in ('big', 'portrait', 'politician'):
        sys.exit('--toggle is for the 128x128 bordered kinds')

    art = Image.open(a.art).convert('RGBA')
    if a.reframe:
        if a.full or a.inset or a.kind in ('big', 'portrait', 'politician'):
            sys.exit('--reframe is for the 128x128 bordered kinds, without --full and --inset')
        art = unglass(art, a.kind)
    if a.inset:
        w, h = art.size
        dx, dy = round(w * a.inset), round(h * a.inset)
        art = art.crop((dx, dy, w - dx, h - dy))

    if a.kind == 'politician':
        w, h = POLITICIAN_SIZE
        if a.size:
            w, h = a.size, a.size * 2
        if a.cut:
            parts = [int(v) for v in a.cut.split(',')]
            x, y = parts[0], parts[1]
            cw = parts[2] if len(parts) > 2 else w          # window width; height is always 2x (the card is 1:2)
            ch = cw * 2
            if x < 0 or y < 0 or x + cw > art.width or y + ch > art.height:
                sys.exit(f'--cut window {cw}x{ch} at ({x},{y}) leaves the {art.width}x{art.height} source')
            canvas = art.crop((x, y, x + cw, y + ch)).convert('RGB')
            if (cw, ch) != (w, h):
                canvas = canvas.resize((w, h), Image.LANCZOS)
            canvas.save(a.out)
            print(f'{a.out}  {w}x{h}  politician card portrait (no border, RGB)  cut {cw}x{ch} at ({x},{y}) -> scale x{w / cw:.2f}')
            return 0
        canvas = fit(art, (w, h), a.fit).convert('RGB')
        canvas.save(a.out)
        print(f'{a.out}  {w}x{h}  politician card portrait (no border, RGB)  fit={a.fit} inset={a.inset}')
        return 0

    if a.kind == 'portrait':
        n = a.size or PORTRAIT_DEFAULT
        canvas = fit(art, (n, n), a.fit)
        canvas.save(a.out)
        print(f'{a.out}  {n}x{n}  portrait (no border)  fit={a.fit} inset={a.inset}')
        return 0

    border = load_border(a.kind)
    l, t, r, b = opening(border)
    canvas = Image.new('RGBA', border.size, (0, 0, 0, 0))
    if a.full:
        canvas.paste(fit(art, border.size, a.fit), (0, 0))
    else:
        canvas.paste(fit(art, (r - l, b - t), a.fit), (l, t))
    canvas = composite_keep_rgb(canvas, border)
    faults = framecheck.faults(canvas)

    if a.size and a.size != canvas.width:
        # scale the finished composite so the border stays proportional
        canvas = resize_keep_rgb(canvas, (a.size, round(canvas.height * a.size / canvas.width)))
    if a.toggle:
        stem = os.path.splitext(a.out)[0]
        a.out = stem + '_off.png'
        check = check_mark()
        if check.size != canvas.size:
            check = check.resize(canvas.size, Image.LANCZOS)
        composite_keep_rgb(canvas, check).save(stem + '_on.png')
        print(f'{stem}_on.png  (chosen: green check)')
    canvas.save(a.out)
    print(f'{a.out}  {canvas.size[0]}x{canvas.size[1]}  border={NAMES[a.kind]}  '
          f'opening={r - l}x{b - t} at ({l},{t})  fit={a.fit} '
          f'inset={a.inset} full={a.full}')

    if a.disabled:
        ov = Image.open(os.path.join(BORDERS, 'disabled_overlay.png')).convert('RGBA')
        d = canvas.copy()
        if ov.size != d.size:
            ov = ov.resize(d.size, Image.LANCZOS)
        d.alpha_composite(ov)
        p = os.path.splitext(a.out)[0] + '_disabled.png'
        d.save(p)
        print(f'{p}  (disabled variant)')
    for fault in faults:
        print(f'FAULT {a.out}: {fault}', file=sys.stderr)
    return 1 if faults else 0


if __name__ == '__main__':
    sys.exit(main())
