"""banner.py: a guide page cuts back to the same logo, layers land where asked, bad input is refused."""
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).parent
ASSETS = HERE.parent / 'assets'


def run(*a):
    return subprocess.run([sys.executable, str(HERE / 'banner.py'), *map(str, a)], capture_output=True, text=True)


def test_guide_and_cutout_give_the_logo_back(tmp_path):
    assert run('guide', ASSETS / 'aop_logo.png', tmp_path / 'g.png').returncode == 0
    assert run('cutout', tmp_path / 'g.png', tmp_path / 'c.png').returncode == 0
    a = np.asarray(Image.open(tmp_path / 'c.png')).astype(int)
    logo = Image.open(ASSETS / 'aop_logo.png').convert('RGBA')
    logo = logo.crop(logo.getchannel('A').getbbox())
    assert abs(a.shape[1] - 880) < 25 and abs(a.shape[1] / a.shape[0] - logo.width / logo.height) < .05
    rim = (a[..., 3] > 30) & (a[..., 3] < 240)
    assert (a[rim][:, 2] <= a[rim][:, :2].max(1) + 1).all()                      # no blue left on soft edges


def test_cutout_refuses_a_scene(tmp_path):
    Image.effect_noise((200, 200), 80).convert('RGB').save(tmp_path / 'n.png')
    assert run('cutout', tmp_path / 'n.png', tmp_path / 'c.png').returncode != 0


def test_compose_places_the_layer_and_keeps_the_rest(tmp_path):
    Image.new('RGB', (1600, 900), (40, 90, 140)).save(tmp_path / 's.png')
    r = run('compose', tmp_path / 's.png', tmp_path / 'o.png', '--place', '%s,1000,50,500' % (ASSETS / 'aop_logo_christmas.png'))
    assert r.returncode == 0, r.stderr
    o = np.asarray(Image.open(tmp_path / 'o.png')).astype(int)
    assert o.shape == (900, 1600, 3) and abs(o[:, :800] - (40, 90, 140)).max() <= 1
    assert abs(o[100:400, 1050:1450] - (40, 90, 140)).mean() > 25
    assert run('compose', tmp_path / 's.png', tmp_path / 'o.png', '--place', '%s,1300,50,500' % (ASSETS / 'aop_logo.png')).returncode != 0


def test_assets_are_transparent():
    for n in ('aop_logo', 'aop_logo_christmas', 'merry_christmas'):
        im = Image.open(ASSETS / (n + '.png'))
        assert im.mode == 'RGBA' and im.getchannel('A').getextrema() == (0, 255)
