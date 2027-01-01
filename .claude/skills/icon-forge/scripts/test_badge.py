"""The sign of a hired soldier has one place and one size, whatever picture it lies on, and leaves the player colour alone."""
import os
import sys

import numpy as np
import pytest
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bannercard  # noqa: E402

SIGNS = ('jesuit', 'maltese', 'orthodox')


def box(ground, sign, size=512):
    """the rectangle that the sign changes, as shares of the picture"""
    pic = Image.new('RGBA', (size, size), ground)
    a, b = np.asarray(pic, int), np.asarray(bannercard.badge(pic, sign), int)
    y, x = np.where(np.abs(a - b).max(-1) > 60)
    return np.array([x.min(), y.min(), x.max(), y.max()]) / size


@pytest.mark.parametrize('sign', SIGNS)
def test_one_place_on_every_ground(sign):
    dark, blue = box((20, 20, 18, 255), sign), box((40, 60, 90, 255), sign)
    assert np.abs(dark - blue).max() < .02
    assert dark[2] < .38 and dark[3] < .38, 'the sign stays in the upper left corner'


@pytest.mark.parametrize('sign', SIGNS)
def test_portrait_and_icon_agree(sign):
    assert np.abs(box((20, 20, 18, 255), sign) - box((20, 20, 18, 255), sign, 110)).max() < .03


def test_player_colour_survives_beside_the_sign():
    out = np.asarray(bannercard.badge(Image.new('RGBA', (512, 512), (200, 200, 200, 8)), 'maltese'))
    assert (out[300:, 300:, 3] == 8).all()
    assert out[100, 97, 3] == 255
