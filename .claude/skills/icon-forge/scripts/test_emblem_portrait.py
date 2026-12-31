"""emblem_portrait.py and the soft glow, on drawn stand-ins."""
import os
import sys

import numpy as np
import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import building_portrait as bp  # noqa: E402
import emblem_portrait as ep  # noqa: E402

FLAT = {'green': (0, 255, 0), 'magenta': (255, 0, 255)}


def badge(key):
    im = Image.new('RGB', (800, 800), FLAT[key])
    d = ImageDraw.Draw(im)
    d.ellipse((200, 100, 600, 500), fill=(150, 120, 60))
    d.line((400, 480, 400, 700), fill=(150, 120, 60), width=6)
    d.ellipse((340, 240, 460, 360), fill=FLAT[key])
    return np.asarray(im.resize((400, 400), 1), float) / 255


@pytest.mark.parametrize('key', ['green', 'magenta'])
def test_the_flat_colour_is_gone_also_from_edges_holes_and_thin_lines(key):
    rgb, al = ep.cut(badge(key), key)
    assert ep.KEYS[key](rgb)[al > .02].max() < .03
    assert al[150, 200] < .02 and al[3, 3] == 0 and al[330, 200] > .9
    im = np.asarray(bp.compose(ep.place(rgb, al)), float) / 255
    assert ep.KEYS[key](im).max() < .06


def test_a_painting_on_another_ground_is_refused():
    with pytest.raises(ValueError):
        ep.cut(np.full((60, 60, 3), .3), 'green')


def test_the_emblem_stands_in_the_middle_and_may_run_out_at_the_bottom():
    rgb, al = ep.cut(badge('green'), 'green')
    ys, xs = np.where(ep.place(rgb, al, .9)[..., 3] > .5)
    assert abs((ys.min() + ys.max()) / 2 - 256) < 3 and abs((xs.min() + xs.max()) / 2 - 256) < 3
    assert abs((ys.max() - ys.min()) - 512 * .9) < 5
    assert ep.place(rgb, al, .97, (0, 12))[-1, :, 3].max() > .5


def test_the_glow_has_no_seam_and_the_ground_no_stains():
    """Between two towers the old glow, measured by distance, had a bright line; a change of slope is what the eye sees as a line."""
    al = np.zeros((512, 512))
    al[120:420, 100:200] = al[120:420, 300:400] = al[380:420, 100:400] = 1
    halo = bp.pc.soft_halo(al)[..., 0]
    out = al < .5
    bend = np.abs(np.diff(halo, 2, axis=1))[:, :] * (out[:, 1:-1] & out[:, 2:] & out[:, :-2])
    assert bend.max() < .5
    assert halo[250, 205] > halo[250, 250] < halo[250, 295]
    assert halo[250, 405] > halo[250, 440] > halo[250, 500]
    clear = np.asarray(bp.compose(np.zeros((512, 512, 4))), float)
    assert np.abs(np.diff(clear, axis=0)).max() <= 1 and np.abs(np.diff(clear, axis=1)).max() <= 1


def test_fur_on_a_dark_ground_gets_no_cut_line():
    y, x = np.mgrid[0:400, 0:400]
    far = np.hypot(x - 200, y - 200)
    a = np.repeat((.09 + .5 * np.clip(1 - far / 150, 0, 1))[..., None], 3, -1)
    im = np.asarray(ep.melt(a), float).mean(-1)
    assert np.abs(np.diff(im[256])).max() < 4
    assert im[256, 256] > 110 and im[4, 4] < 45
