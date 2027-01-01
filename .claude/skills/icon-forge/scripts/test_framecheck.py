"""The inner edge of framed icons: no see-through line and no solid white bar (owner's correction, 2026-12-28).

    python -m pytest .claude/skills/icon-forge/scripts/test_framecheck.py -q
"""
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import framecheck  # noqa: E402
import iconforge  # noqa: E402

KINDS = ['tech', 'unit', 'ability', 'building', 'team', 'card']


def art(value=None):
    """A square picture: one grey, or colours with a gradient."""
    if value is not None:
        return Image.new('RGBA', (300, 300), (value,) * 3 + (255,))
    y, x = np.mgrid[0:300, 0:300]
    return Image.fromarray(np.stack([40 + x // 2, 60 + y // 3, 90 + 0 * x, 255 + 0 * x], -1).astype(np.uint8))


def old_way(picture, kind='building', full=False):
    """The icon as this skill made it until 2026-12-28: the drawn glass, and the picture only under its clear middle."""
    border = Image.open(framecheck.BORDERS / iconforge.NAMES[kind]).convert('RGBA')
    box = (0, 0, 128, 128) if full else (14, 18, 115, 114)
    canvas = Image.new('RGBA', (128, 128), (0, 0, 0, 0))
    canvas.paste(picture.resize((box[2] - box[0], box[3] - box[1])), box[:2])
    return iconforge.composite_keep_rgb(canvas, border)


@pytest.mark.parametrize('kind', KINDS)
@pytest.mark.parametrize('full', [False, True])
@pytest.mark.parametrize('value', [None, 12, 120, 190, 240])
def test_a_new_icon_has_a_clean_edge(tmp_path, kind, full, value):
    art(value).save(tmp_path / 'art.png')
    out = tmp_path / 'icon.png'
    assert iconforge.main([str(tmp_path / 'art.png'), str(out), '--kind', kind] + ['--full'] * full) == 0
    a = np.asarray(Image.open(out).convert('RGBA'))
    assert a[..., 3].min() >= 250                                          # nothing shows through anywhere
    assert framecheck.framed(a.astype(float)) and not framecheck.faults(Image.open(out))


def test_the_tall_card_has_no_see_through_line(tmp_path):
    art().save(tmp_path / 'art.png')
    out = tmp_path / 'big.png'
    assert iconforge.main([str(tmp_path / 'art.png'), str(out), '--kind', 'big']) == 0
    assert np.asarray(Image.open(out))[12:-12, 12:-12, 3].min() >= 250


@pytest.mark.parametrize('kind', ['building', 'tech', 'unit'])
def test_the_old_way_is_caught(kind):
    assert any('see-through' in f for f in framecheck.faults(old_way(art(), kind)))
    for value in (None, 12, 120, 190, 240):
        assert framecheck.faults(old_way(art(value), kind, full=True)) == ['solid white bar inside the top of the frame']


def test_a_player_colour_area_at_the_frame_is_no_fault(tmp_path):
    a = np.array(art())
    a[60:, 90:200] = (200, 200, 200, 0)                                    # a coat down to the lower rim
    Image.fromarray(a).save(tmp_path / 'art.png')
    assert iconforge.main([str(tmp_path / 'art.png'), str(tmp_path / 'icon.png'), '--kind', 'unit', '--full']) == 0


def coat(tmp_path, turn=0):
    """A picture with a light grey coat in player colour that runs to one side of the frame."""
    a = np.array(art())
    a[100:, 60:240] = (200, 200, 200, 0)
    Image.fromarray(np.rot90(a, turn).copy()).save(tmp_path / 'coat.png')
    return str(tmp_path / 'coat.png')


@pytest.mark.parametrize('turn', range(4))
def test_the_player_colour_shines_through_the_glass(tmp_path, turn):
    out = tmp_path / 'icon.png'
    assert iconforge.main([coat(tmp_path, turn), str(out), '--kind', 'unit', '--full']) == 0
    a = np.asarray(Image.open(out), dtype=float)
    glass = np.asarray(iconforge.load_border('unit'), dtype=float)
    side = {0: (112, 64), 1: (64, 112), 2: (15, 64), 3: (64, 15)}[turn]     # a pixel of the coat under the glass
    for player in ((255, 0, 0), (40, 70, 230), (255, 255, 255)):
        seen = a[side][:3] * (a[side][3] + (255 - a[side][3]) * np.array(player) / 255) / 255
        cover = glass[side][3] / 255
        assert np.abs(seen - (200 * np.array(player) / 255 * (1 - cover) + glass[side][:3] * cover)).max() < 2.5


def test_a_black_strip_in_the_player_colour_is_caught(tmp_path):
    """the way it was stored before: ordinary compositing puts the dark glass colour under the coat"""
    picture = iconforge.resize_keep_rgb(Image.open(coat(tmp_path)), (128, 128))      # Pillow's own resize writes black there
    canvas = Image.new('RGBA', (128, 128))
    canvas.paste(picture)
    canvas.alpha_composite(iconforge.load_border('unit'))
    a = np.array(canvas)
    clear = np.asarray(iconforge.load_border('unit'))[..., 3] == 0
    a[clear] = np.asarray(picture)[clear]
    assert framecheck.faults(Image.fromarray(a)) == ['the player colour turns black at the bottom of the frame']


def test_a_letterboxed_icon_is_refused(tmp_path):
    art().crop((0, 0, 300, 100)).save(tmp_path / 'wide.png')
    assert iconforge.main([str(tmp_path / 'wide.png'), str(tmp_path / 'icon.png'), '--fit', 'contain']) == 1


def test_reframe_repairs_a_finished_icon_and_keeps_its_picture(tmp_path):
    old = old_way(art(), 'tech', full=True)
    old.save(tmp_path / 'old.png')
    assert iconforge.main([str(tmp_path / 'old.png'), str(tmp_path / 'new.png'), '--kind', 'tech', '--reframe']) == 0
    middle = np.s_[34:94, 34:94]
    before, after = (np.asarray(im.convert('RGB'), dtype=float)[middle] for im in (old, Image.open(tmp_path / 'new.png')))
    assert np.abs(before - after).max() <= 2


def test_the_command_names_the_faulty_file(tmp_path, capsys):
    old_way(art()).save(tmp_path / 'bad.png')
    Image.new('RGB', (128, 128)).save(tmp_path / 'no_frame.png')
    assert framecheck.main([str(tmp_path)]) == 1
    text = capsys.readouterr().out
    assert 'bad.png' in text and '1 framed icons looked at, 1 with a fault (1 other pictures skipped)' in text
    with pytest.raises(SystemExit):
        framecheck.main([str(tmp_path / 'empty')]) if (tmp_path / 'empty').mkdir() is None else None


def test_the_mod_has_no_icon_with_a_see_through_line():
    icons = HERE.parents[3] / 'data' / 'wpfg' / 'resources'
    if not icons.is_dir():
        pytest.skip('the mod pictures are not in this checkout')
    bad = [p.name for p in icons.rglob('*_icon.png') if framecheck.faults(Image.open(p), gap_only=True)]
    bad += [p.name for p in (icons / 'images' / 'icons').rglob('*.png') if framecheck.faults(Image.open(p), gap_only=True)]
    assert not bad, bad
