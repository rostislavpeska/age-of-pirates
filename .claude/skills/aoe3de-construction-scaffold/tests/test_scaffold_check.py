"""Chain reader and size rule of the building-site scaffold, on small invented animfiles (no game file needed).

Audit record 2026-12-27-claude-opus-5.6-scaffold-01.
Run: python -B -m pytest .claude/skills/aoe3de-construction-scaffold/tests -q -p no:cacheprovider
"""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import scaffold_check as sc  # noqa: E402

SHARED = 'buildings\\asian_civs\\construction\\asi_'
GROUND = '<decal><texture>shadows\\2x2_construction_decal</texture><width>10</width><height>10</height></decal>'


def stage(name, model, attached=None, ground=GROUND, attach=True):
    a = f'<attachment>s<component>s<assetreference type="GrannyModel"><file>{attached}</file></assetreference></component></attachment>' if attached else ''
    b = '<attach a="s" frombone="ATTACHPOINT" tobone="ATTACHPOINT" syncanims="0" />' if attached and attach else ''
    return f'<submodel>{name}{a}<component>c<assetreference type="GrannyModel"><file>{model}</file></assetreference>{ground}{b}</component></submodel>'


def chain(p0='4x4', p33='4x4', p66='4x4', last=None, refs=('one', 'two', 'three')):
    last = last or stage('three', 'buildings\\korean_x\\korean_x_con', f'{SHARED}{p66}_stage2')
    steps = ''.join(f'<{k}><submodelref ref="{r}" /></{k}>' for k, r in zip(('p0', 'p33', 'p66'), refs))
    root = ET.fromstring(f'<animfile>{stage("one", f"{SHARED}{p0}_stage1")}{stage("two", f"{SHARED}{p33}_stage2", f"{SHARED}{p33}_frame")}{last}'
                         f'<component>m<logic type="BuildingCompletion">{steps}<p100><assetreference type="GrannyModel"><file>buildings\\korean_x\\korean_x</file></assetreference></p100></logic></component></animfile>')
    (place, steps), = sc.chains(root)
    return steps


def notes(steps, level, **kw):
    return [t for k, t in sc.judge_chain(steps, **kw) if k == level]


def test_the_usual_chain_is_read_and_has_no_remark():
    steps = chain()
    assert [s for s, _ in steps] == ['p0', 'p33', 'p66', 'p100']
    assert steps[2][1]['body'] == ['buildings\\korean_x\\korean_x_con']
    assert steps[2][1]['attached'] == [SHARED + '4x4_stage2']
    assert sc.judge_chain(steps) == []


def test_a_wonder_may_attach_its_own_model_to_the_scaffold():
    steps = chain('5x5', '5x5', last=stage('three', SHARED + '5x5_stage2', 'buildings\\korean_x\\korean_x_con'))
    assert sc.own_models(steps[2][1]) == ['buildings\\korean_x\\korean_x_con']
    assert sc.judge_chain(steps) == []


def test_a_step_without_ground_is_named():
    steps = chain(last=stage('three', 'buildings\\korean_x\\korean_x_con', SHARED + '4x4_stage2', ground=''))
    assert any('no ground picture at p66' in t for t in notes(steps, 'LOOK'))


def test_a_fence_that_changes_size_and_a_frame_in_our_building_are_named():
    assert any('changes its size' in t for t in notes(chain(p66='3x3'), 'LOOK'))
    steps = chain(last=stage('three', 'buildings\\korean_x\\korean_x_con', SHARED + '4x4_frame'))
    assert any('timber frame' in t for t in notes(steps, 'LOOK'))


def test_broken_names_fail():
    assert any('does not exist' in t for t in notes(chain(refs=('one', 'two', 'gone')), 'FAIL'))
    steps = chain(last=stage('three', 'buildings\\korean_x\\korean_x_con', SHARED + '4x4_stage2', attach=False))
    assert any('never attached' in t for t in notes(steps, 'FAIL'))
    assert any('no model' in t for t in notes(chain(), 'FAIL', exists=lambda m: 'korean' not in m))


@pytest.mark.parametrize('walls, wonder, size', [
    ((4.4, 4.8), False, '2x2'), ((5.8, 5.8), False, '3x3'), ((7.3, 7.4), False, '4x4'), ((8.6, 7.7), False, '4x4'),
    ((11.4, 10.0), False, '4x4'), ((10.9, 8.5), True, '5x5'), ((12.6, 10.4), True, '5x7'), ((15.0, 14.0), True, '7x7')])
def test_the_size_follows_the_walls(walls, wonder, size):
    assert sc.fitting_size(walls, wonder) == size


def test_a_tight_fence_and_a_wide_one_are_named():
    tight, = sc.judge_size('3x3', dict(walls=(7.3, 7.4), free=(.5, .4, .4, .5)), False)
    wide, = sc.judge_size('5x5', dict(walls=(9.0, 8.7), free=(1.9, 1.6, 1.2, 2.3)), True)
    assert 'need 4x4' in tight[1] and '4x4 would be enough' in wide[1]
    assert sc.judge_size('4x4', dict(walls=(7.3, 7.4), free=(1.6, 1.5, 1.6, 1.2)), False) == []
