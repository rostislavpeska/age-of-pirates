"""The switchable cards: the green check against the finished cards of the mod.

    python -m pytest .claude/skills/icon-forge/scripts/test_toggle.py -q
"""
import os

import numpy as np
import pytest
from PIL import Image

import bannercard
import bannerdraw
import bannercut
import iconforge

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.environ.get('AOP_ROOT') or os.path.join(HERE, '..', '..', '..', '..')
CARDS = os.path.join(REPO, 'data', 'wpfg', 'resources', 'images', 'icons', 'command')
NAMES = ['aztecaltar/' + n for n in ('settler', 'eagle', 'jaguar', 'canoe', 'priest', 'healer', 'skull')] + [
    'cossack_dragoons', 'cossack_outlaw', 'school/damage', 'cogtrade']


def rgb(path):
    return np.asarray(Image.open(path).convert('RGB'), dtype=float)


@pytest.mark.parametrize('name', NAMES)
def test_check_equals_the_finished_card(name):
    off = os.path.join(CARDS, name + '_off.png')
    if not os.path.exists(off):
        pytest.skip('the mod pictures are not in this checkout')
    check = iconforge.check_mark()
    made = iconforge.composite_keep_rgb(Image.open(off).convert('RGBA'), check).convert('RGB')
    assert abs(np.asarray(made, dtype=float) - rgb(os.path.join(CARDS, name + '_on.png'))).mean() < 0.02


def test_toggle_writes_both_cards(tmp_path):
    Image.new('RGB', (300, 300), (120, 30, 30)).save(tmp_path / 'art.png')
    assert iconforge.main([str(tmp_path / 'art.png'), str(tmp_path / 'card.png'), '--full', '--toggle']) == 0
    assert sorted(p.name for p in tmp_path.iterdir()) == ['art.png', 'card_off.png', 'card_on.png']
    off, on = rgb(tmp_path / 'card_off.png'), rgb(tmp_path / 'card_on.png')
    blue = off[3, 40]
    assert blue[2] > 2 * blue[0]                                   # the blue ability border
    ys, xs = np.where(abs(off - on).max(2) > 24)
    assert xs.min() >= 56 and ys.max() <= 72                       # the check stays in the upper right
    green = on[(abs(off - on).max(2) > 24)]
    assert (green[:, 1] > green[:, 0] + 40).mean() > 0.6


def test_toggle_refuses_a_portrait(tmp_path):
    Image.new('RGB', (64, 64)).save(tmp_path / 'art.png')
    with pytest.raises(SystemExit):
        iconforge.main([str(tmp_path / 'art.png'), str(tmp_path / 'c.png'), '--toggle', '--kind', 'portrait'])


def test_banner_card_from_the_kit(tmp_path):
    for symbol in bannercard.symbols():
        assert max(Image.open(os.path.join(bannercard.KIT, symbol + '.png')).size) == 440
    out = str(tmp_path / 'army.png')
    assert bannercard.main([out, '--cloth', '#841a1c', '--army', 'arrow', 'horse+flail']) == 0
    off, on = rgb(tmp_path / 'army_off.png'), rgb(tmp_path / 'army_on.png')
    assert off.shape == (128, 128, 3) and abs(off - on).max() > 60
    assert off[84:112, 84:113, 0].mean() > 2 * off[84:112, 84:113, 1].mean() - 40      # the cloth has the ordered colour


def test_banner_card_refuses_an_unknown_symbol(tmp_path):
    with pytest.raises(SystemExit):
        bannercard.main([str(tmp_path / 'x.png'), '--army', 'dragon'])


# the original banner armies: which troop stands lower left, which upper right (measured 2026-12-29)
ORIGINAL = [('horse+flail', 'spear'), ('arrow', 'spear'), ('arrow', 'horse'), ('horse+arrow', 'spear'), ('musket', 'horse+axe'), ('musket', 'spear'),
            ('horse+arrow', 'horse')]


@pytest.mark.parametrize('front,back', ORIGINAL + [('arrow', 'horse+spear'), ('horse+arrow', 'horse+flail')])
def test_an_army_has_the_composition_of_the_original(tmp_path, front, back):
    assert bannercard.places([front, back]) == bannercard.places([back, front]) == [('front', front), ('back', back)]
    out = str(tmp_path / 'army.png')
    assert bannercard.main([out, '--cloth', '#2f58a8', '--army', back, front, '--kind', 'unit']) == 0
    assert bannercard.main(['--check', out]) == 0
    first, last = bannercard.compose([front]), bannercard.compose([front, back])
    assert len(last) == sum(2 if '+' in t else 1 for t in (front, back)) and len(first) == (2 if '+' in front else 1)
    assert all(turn == 0 for name, _, _, _, turn, _ in last if name == 'horseshoe')


@pytest.mark.parametrize('weapon', ['spear', 'musket', 'cannon'])
def test_a_fleet_is_an_anchor_with_two_crossed_weapons(tmp_path, weapon):
    """as on the American, pirate, corsair and Maltese fleet: the anchor in the middle, the X on it, ivory metal"""
    (anchor, *_), left, right = bannercard.fleet(weapon)
    assert anchor == 'anchor' and left[0] == right[0] == weapon and left[5] != right[5] and left[4] == -right[4]
    assert left[2] + right[2] == pytest.approx(bannercard.W) and left[3] == right[3]
    assert bannercard.main([str(tmp_path / 'fleet.png'), '--cloth', '#1b4c66', '--fleet', weapon, '--kind', 'unit']) == 0
    a = rgb(tmp_path / 'fleet.png')[17:111, 20:107].astype(float)
    metal = a[(a[..., 0] > a[..., 2] + 8) & (a.max(-1) > 120)]
    assert .27 < ((metal.max(1) - metal.min(1)) / metal.max(1)).mean() < .40            # the four fleet icons: 0.34 to 0.39, the gold of the armies 0.5
    with pytest.raises(SystemExit):
        bannercard.main([str(tmp_path / 'x.png'), '--fleet', 'horseshoe'])
    with pytest.raises(SystemExit):
        bannercard.main([str(tmp_path / 'x.png'), '--fleet', weapon, '--army', 'arrow'])


def test_the_drawn_symbols_are_the_ones_of_the_kit(tmp_path):
    bannerdraw.main(['--out', str(tmp_path)])
    for name in ('anchor', 'cannon'):
        made, kept = (np.asarray(Image.open(os.path.join(d, name + '.png')).convert('RGBA')).astype(int) for d in (tmp_path, bannercard.KIT))
        assert made.shape == kept.shape and abs(made - kept).mean() < 1


def test_a_crossed_banner_is_found(tmp_path):
    wrong = bannercard.art('#2f58a8', [('spear', 940, 550, 550, 0, False), ('musket', 900, 530, 560, 0, False)])
    wrong.resize((110, 110)).save(tmp_path / 'art.png')
    icon = Image.new('RGB', (128, 128))
    icon.paste(Image.open(tmp_path / 'art.png'), (9, 9))
    icon.save(tmp_path / 'crossed.png')
    assert bannercard.main(['--check', str(tmp_path / 'crossed.png')]) == 1


@pytest.mark.parametrize('troops', [['arrow', 'musket', 'spear'], ['arrow', 'arrow'], ['arrow', 'musket'], ['spear', 'axe'], ['horse+rice'], ['arrow+spear']])
def test_an_army_the_original_never_shows_is_refused(tmp_path, troops):
    with pytest.raises(SystemExit):
        bannercard.main([str(tmp_path / 'x.png'), '--army', *troops])


def test_the_cloth_reaches_the_blue_rim(tmp_path):
    out = str(tmp_path / 'army.png')
    bannercard.main([out, '--cloth', '#c02020', '--army', 'arrow'])
    off = rgb(tmp_path / 'army_off.png')
    for line in (off[30:98, 12], off[30:98, 115], off[12, 30:98], off[115, 30:98]):
        assert (line[:, 0] > 1.5 * line[:, 2]).mean() > .9             # red cloth, not a dark or grey band


def test_cut_a_symbol_from_a_blue_sheet(tmp_path):
    sheet = np.zeros((600, 600, 3), np.uint8)
    sheet[..., 2] = 255
    ramp = np.linspace(90, 250, 200).astype(np.uint8)
    for x in (50, 350):
        sheet[50:250, x:x + 200] = np.stack([ramp, ramp * .85, ramp * .5], -1)
    Image.fromarray(sheet).save(tmp_path / 'sheet.png')
    assert bannercut.main([str(tmp_path / 'sheet.png'), '-', 'shield', '--out', str(tmp_path)]) == 0
    a = np.asarray(Image.open(tmp_path / 'shield.png')).astype(int)
    assert max(a.shape[:2]) == 440 and not (tmp_path / '-.png').exists()
    solid = a[a[..., 3] > 250]
    assert (solid[:, 2] <= solid[:, 0]).all()                          # gold, no blue left
    with pytest.raises(SystemExit):
        bannercut.main([str(tmp_path / 'sheet.png'), 'one', '--out', str(tmp_path)])
