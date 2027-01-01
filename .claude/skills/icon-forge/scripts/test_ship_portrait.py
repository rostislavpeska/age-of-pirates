"""ship_portrait.py on a drawn stand-in ship: stock water kept, player colour cut out, a moved painting refused."""
import os
import subprocess
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, 'ship_portrait.py')


def run(*a):
    return subprocess.run([sys.executable, TOOL, *map(str, a)], capture_output=True, text=True)


def stand_in(d):
    rng = np.random.default_rng(1)
    s = np.zeros((1024, 1024, 4), np.uint8)
    s[300:700, 250:800, :3] = np.kron(rng.integers(40, 220, (40, 55, 3)), np.ones((10, 10, 1))).astype(np.uint8)
    s[300:700, 250:800, 3] = 255
    s[450:550, 400:600, :3] = 230
    m = np.zeros((1024, 1024, 3), np.uint8)
    m[450:550, 400:600] = 255
    Image.fromarray(s).save(d / 'ship_pc.png')
    Image.fromarray(np.zeros_like(s)).save(d / 'shadow.png')
    Image.fromarray(m).save(d / 'pc_mask.png')


def test_ship_portrait(tmp_path):
    stand_in(tmp_path)
    assert run('guide', tmp_path, tmp_path / 'g.png').returncode == 0
    r = run('finish', tmp_path, tmp_path / 'g.png', tmp_path / 'p.png', '--icon', tmp_path / 'i.png')
    assert r.returncode == 0, r.stderr
    p = np.asarray(Image.open(tmp_path / 'p.png')).astype(int)
    water = np.asarray(Image.open(os.path.join(HERE, '..', 'backdrops', 'water_ship_portrait.png')).convert('RGB')).astype(int)
    assert p.shape == (512, 512, 4) and Image.open(tmp_path / 'i.png').size == (128, 128)
    assert abs(p[:100, :, :3] - water[:100]).mean() < 4                        # the sea is the stock sea
    assert (p[230:270, 210:290, 3] < 10).all() and np.median(p[230:270, 210:290, :3]) > 130
    assert (p[:100, :, 3] == 255).all()


def test_a_moved_painting_is_refused(tmp_path):
    stand_in(tmp_path)
    run('guide', tmp_path, tmp_path / 'g.png')
    Image.fromarray(np.roll(np.asarray(Image.open(tmp_path / 'g.png')), 25, 1)).save(tmp_path / 'moved.png')
    r = run('finish', tmp_path, tmp_path / 'moved.png', tmp_path / 'p.png')
    assert r.returncode != 0 and 'does not sit on the render' in r.stderr
