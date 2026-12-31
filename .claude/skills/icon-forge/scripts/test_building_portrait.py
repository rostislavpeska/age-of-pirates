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
