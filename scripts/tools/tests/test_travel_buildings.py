"""Travel buildings: one shared room for soldiers, one power that sends them out, one unit type that the techs aim at.

Buildings with the flag SharedGarrison hold the same soldiers, and every one of them can send them out. Room and recharge
have to stay equal in all of them. Ours carry the unit type zpAbstractTravelBuilding; the vanilla Commandery does not,
because its vanilla card names it already. The numbers below are those of the lists by name that the type replaced.

    python -m pytest scripts/tools/tests/test_travel_buildings.py -q
"""
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
TAG, POWER = 'zpAbstractTravelBuilding', 'deCommanderyDeploy'
COMMANDERY, WAGON, PARKED = 'deCommandery', 'zpArmoredTrainBarracksBuilding', 'zpArmoredTrainBarracksStatic'
OURS = ['zpOrientalFerry', 'zpParisCitadel', 'zpParisCitadelPassage', 'zpTrainStationA', 'zpTrainStationB', 'zpKoreanMountainTemple',
        *('zpKoreanHaeinsa' + age for age in ('2', '3', '4', '5', 'Independence'))]
CARD, FAST, FERRIES = TECHS = ['DEHCAdvancedCommanderies', 'zpFastDeployBuildings', 'zpIstanbulFerrySystemShadow']
CASES = {'none': [], CARD: [CARD], FAST: [FAST], FERRIES: [FERRIES], 'all three': TECHS}
ROOM = {'none': 40, CARD: 95, FAST: 40, FERRIES: 40, 'all three': 95}
SECONDS = {'none': 90, CARD: 45, FAST: 63, FERRIES: 63, 'all three': 22.05}


def xml(path):
    return ET.fromstring((REPO / path).read_bytes().decode('utf-8-sig'))


def load(read=xml):
    """units, techs (a list: a vanilla tech and what this mod adds to it are both in force), seconds of the travel power by lower case unit name"""
    vanilla, mod = (read(p).iter('unit') for p in ('scripts/source/protoy.xml', 'data/protomods.xml'))
    units = {u.get('name'): u for u in [*vanilla, *mod] if u.find('dbid') is not None}
    techs = [t for p in ('scripts/source/techtreey.xml', 'data/techtreemods.xml') for t in read(p).iter('tech')]
    seconds = {e.tag: float(a.findtext('rof')) for e in read('data/abilities/abilitymods.xml') for a in e.findall('ability')
               if a.text.strip() == POWER}
    return units, techs, {COMMANDERY.lower(): 90., **seconds}


def kinds(unit):
    return {unit.get('name').lower()} | {t.text.strip().lower() for t in unit.findall('unittype')}


def lines(techs, name, subtype):
    return [e for t in techs if t.get('name') == name for e in t.iter('effect') if e.get('subtype') == subtype]


def measure(units, techs, power, name, on):
    """(room, seconds between two uses) of a building with these techs; seconds is None without a line for the power"""
    unit = units[name]
    reached = lambda t, subtype: [e for e in lines(techs, t, subtype) for g in e.findall('target') if (g.text or '').strip().lower() in kinds(unit)]
    room, seconds = float(unit.findtext('maxcontained') or 0), power.get(name.lower())
    for t in on:
        for e in reached(t, 'MaximumContained'):
            assert e.get('relativity') == 'Absolute'
            room += float(e.get('amount'))
        for e in reached(t, 'RechargeTime') + [e for e in lines(techs, t, 'PowerROF') if e.get('protopower') == POWER]:
            seconds = seconds and round(seconds * float(e.get('amount')), 4)
    return room, seconds


def table(read=xml):
    data = load(read)
    return {name: {case: measure(*data, name, on) for case, on in CASES.items()} for name in [COMMANDERY, *OURS, WAGON, PARKED]}


@pytest.fixture(scope='module')
def data():
    return load()


@pytest.mark.parametrize('name', [COMMANDERY, *OURS])
def test_room_and_recharge_are_what_the_lists_by_name_gave(data, name):
    assert {case: measure(*data, name, on) for case, on in CASES.items()} == {case: (ROOM[case], SECONDS[case]) for case in CASES}


def test_the_barracks_wagon_has_the_same_room_as_the_others(data):
    """The lists named the parked wagon instead, so this one stayed at 40 beside 95. Its button has no line in abilitymods.xml."""
    assert {case: measure(*data, WAGON, on) for case, on in CASES.items()} == {case: (ROOM[case], None) for case in CASES}


def test_the_parked_wagon_is_as_it_was(data):
    parked = data[0][PARKED]
    assert parked.find('contain') is None and parked.find('maxcontained') is None and TAG.lower() not in kinds(parked)
    assert [measure(*data, PARKED, on)[0] for on in CASES.values()] == [0, 55, 0, 0, 55]


def test_the_buildings_with_shared_soldiers_wear_the_type_and_nothing_else_does(data):
    units = data[0]
    shared = {n for n, u in units.items() if 'SharedGarrison' in [f.text for f in u.findall('flag')]}
    assert shared == {COMMANDERY, WAGON, *OURS}
    assert {n for n, u in units.items() if TAG.lower() in kinds(u)} == shared - {COMMANDERY}
    assert all([t.text for t in units[n].findall('unittype')].count(TAG) == 1 for n in shared - {COMMANDERY})


@pytest.mark.parametrize('tech,subtype', [(CARD, 'MaximumContained'), (FAST, 'RechargeTime'), (FERRIES, 'RechargeTime')])
def test_each_tech_aims_at_the_type_and_counts_every_building_once(data, tech, subtype):
    units, techs, _ = data
    aims = [g.text for e in lines(techs, tech, subtype) for g in e.findall('target')]
    assert sorted(aims) == sorted([COMMANDERY, TAG, PARKED])
    for name in (COMMANDERY, WAGON, *OURS):
        assert sum(a.lower() in kinds(units[name]) for a in aims) == 1, name
