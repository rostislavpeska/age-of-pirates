"""A portrait with a soft glow keeps it: no rings, no dots in the ground."""
import io
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts/tools"))
import shrink_pictures as shrink  # noqa: E402


def portrait(size=256):
    y, x = np.mgrid[0:size, 0:size]
    far = np.hypot(x - size/2, y - size/2)
    a = (np.array([30., 30., 25.]) + (40*np.exp(-np.maximum(far-60, 0)/40))[..., None]).round()
    noise = np.random.default_rng(3).integers(60, 220, (size, size, 3))
    a = np.where((far < 60)[..., None], noise, a)
    return np.dstack([a, np.full((size, size), 255)]).astype(np.uint8)


def test_a_glow_is_recognised_and_a_flat_or_busy_picture_is_not():
    a = portrait()
    assert shrink.glowing(a, "icons")
    assert not shrink.glowing(a[:128, :128], "icons")                  # small icons keep the 256 colours
    assert not shrink.glowing(a, "maps")
    flat = a.copy()
    flat[..., :3] = 40
    assert not shrink.glowing(flat, "icons")


def test_rings_and_dots_in_the_ground_are_refused():
    a = portrait()
    rings = a.copy()
    rings[..., :3] = shrink.smooth(a[..., :3], 8)
    assert shrink.metrics(a, rings, "glow")["failure"] == "rings in the ground"
    dots = a.copy()
    dots[::3, ::3, :3] += 2
    assert shrink.metrics(a, dots, "glow")["failure"] == "rings in the ground"


def test_every_way_of_saving_a_glow_leaves_the_ground_alone():
    a = portrait()
    still = shrink.quiet(a[..., :3])
    names = []
    for name, png in shrink.candidates(a, "glow", None):
        b = np.asarray(Image.open(io.BytesIO(png)).convert("RGB"))
        assert np.array_equal(b[still], a[..., :3][still]), name
        names.append(name)
    assert names == ["lossless", "ground-4", "ground-6"]
