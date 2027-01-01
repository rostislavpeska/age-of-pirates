"""building_portrait.py on a drawn stand-in house: light stone is not burnt out, the halo is there, a cut building is refused."""
import os
import sys

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import building_portrait as bp  # noqa: E402


def house(w=600, h=600):
    a = np.zeros((h + 80, w + 80, 4), np.uint8)
    a[40:40 + h, 40:40 + w] = (235, 225, 200, 255)
    a[200:400, 100:200, :3] = (60, 50, 45)
    return Image.fromarray(a)


def test_house_keeps_its_stone_and_gets_the_halo():
    q = bp.paint(house(), 400, 40)
    im = np.asarray(bp.compose(q, np.full((512, 512, 3), 30.)), float)
    assert im.shape == (512, 512, 3)
    assert 150 < im[300, 380].mean() < 245                  # light stone: bright, but not white
    assert im[180, 130].mean() < 90                         # the dark door stays dark
    assert im[240, 460].mean() > im[240, 505].mean() > 30   # the glow fades away from the wall
    assert im[2, 2].mean() < 45


def test_a_building_that_leaves_the_picture_is_refused():
    with pytest.raises(ValueError):
        bp.paint(house(300, 900), 400, 20)
    with pytest.raises(ValueError):
        bp.paint(house(), 480, 80, foot=20)


def test_the_foot_may_run_out_without_a_dark_line_at_the_edge():
    q = bp.paint(house(), 480, 40, foot=20)
    im = np.asarray(bp.compose(q), float)
    assert q[-1, 256, 3] > .99
    assert abs(im[-1, 256].mean() - im[-12, 256].mean()) < 8


def test_a_close_up_may_lose_its_side_but_only_as_much_as_named():
    with pytest.raises(ValueError):
        bp.paint(house(), 480, 40, centre=200, foot=20)
    q = bp.paint(house(), 480, 40, centre=200, side=40, foot=20)
    assert q[300, 0, 3] > .99 and q[300, 439, 3] > .9 and q[300, 445, 3] < .1
    with pytest.raises(ValueError):
        bp.paint(house(), 480, -4, centre=200, side=40, foot=60)
