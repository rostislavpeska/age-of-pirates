"""The script against a small invented game (small_game.py), and against known facts of the real one where it is installed."""
import json
import re
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'scripts')]
import nation_sheet  # noqa: E402
import small_game  # noqa: E402
from nation_data import Data, NoGame, merge_tech, parse  # noqa: E402
from nation_state import Start  # noqa: E402
from nation_words import slash  # noqa: E402

HUNT = '<effect type="Data" amount="%s" subtype="WorkRate" action="Gather" unittype="Huntable" relativity="%s"><target type="ProtoUnit">AbstractVillager</target></effect>'


@pytest.fixture
def folders(tmp_path):
    """(mod, game) of the small game"""
    return small_game.write(tmp_path / 'mod', small_game.MOD), small_game.write(tmp_path / 'game', small_game.GAME)


def change(folder, name, old, new):
    path = Path(folder) / name
    text = path.read_text(encoding='utf-8')
    assert text.count(old) == 1, (name, text.count(old), old)
    path.write_text(text.replace(old, new), encoding='utf-8')


def start(folders, civ='River'):
    mod, game = folders
    return Start(Data([mod], game), civ)


def sheet(folders, civ='River'):
    mod, game = folders
    return nation_sheet.make(civ, [mod], game)


def section(text, title):
    return re.search(r'^#+ %s\n(.*?)(?=^#|\Z)' % re.escape(title), text, re.S | re.M).group(1)


# ---- the start ----------------------------------------------------------------------------------------------------------
def test_a_nation_inherits_the_bans_of_the_nation_it_is_built_on(folders):
    peasant = start(folders).unit('Peasant', 0)
    assert peasant.now('rate', 'Gather', 'Huntable') == 0 and peasant.before('rate', 'Gather', 'Huntable') == 0
    assert peasant.now('rate', 'Gather', 'Tree') == 0.5
    assert 'They do not hunt' in sheet(folders)


@pytest.mark.parametrize('amount, how, rate', [('1.50', 'BasePercent', 0), ('1.50', 'Percent', 0), ('0.70', 'Assign', 0.7), ('0.70', 'Override', 0.7)])
def test_override_changes_the_base_so_only_a_new_value_lifts_a_ban(folders, amount, how, rate):
    """a percentage of a base that an Override set to 0 stays 0"""
    change(folders[0], 'data/techtreemods.xml', 'Age0Hill</effect>', 'Age0Hill</effect>' + HUNT % (amount, how))
    assert start(folders).unit('Peasant', 0).now('rate', 'Gather', 'Huntable') == pytest.approx(rate)
    assert ('They hunt' in sheet(folders)) == bool(rate)


def test_a_technology_that_a_later_age_closes_takes_its_effects_back(folders):
    """only with its flag; and a unit without a bonus does full damage, so half of it less is half the damage"""
    rule = ('<tech name="FirstAgeOnly" type="Normal"><status>OBTAINABLE</status><researchpoints>0</researchpoints><flag>Shadow</flag>%s<effects><effect type="Data" amount="-0.50" '
            'subtype="DamageBonus" unittype="Huntable" allactions="1" relativity="Absolute"><target type="ProtoUnit">Barn</target></effect></effects></tech>')
    change(folders[1], 'data/techtreey.xml', '<tech name="ThirdAge"', rule % '<flag>DEForceUnapplyIfActive</flag>' + '<tech name="ThirdAge"')
    change(folders[1], 'data/techtreey.xml', '<effect type="TechStatus" status="obtainable">BetterGuards</effect>',
           '<effect type="TechStatus" status="obtainable">BetterGuards</effect><effect type="TechStatus" status="unobtainable">FirstAgeOnly</effect>')
    bonus = lambda age: start(folders).unit('Barn', age).now('bonus', 'RangedAttack', 'Huntable')
    assert (bonus(0), bonus(1)) == (0.5, None)
    change(folders[1], 'data/techtreey.xml', '<flag>DEForceUnapplyIfActive</flag>', '')
    assert (bonus(0), bonus(1)) == (0.5, 0.5)


def test_a_charged_attack_has_a_line_of_its_own(tmp_path):
    """the sweep of 18 has the higher priority, but the hand attack is the blow of 9; the limit of 54 grows with the damage, so it stays three times the damage"""
    mod, game = small_game.armed()
    text = section(sheet((small_game.write(tmp_path / 'mod', mod), small_game.write(tmp_path / 'game', game))), 'Sweeper')
    assert '- Hand attack: 9 / 13.5 damage, every 1.5 s (Age II / III).' in text
    assert ('- Charged attack (Wide Sweep): 18 / 27 damage, ready again after 30 s, hits an area of 2, at most 3 times its damage in all '
            '(bonuses not counted) (Age II / III).') in text


def test_the_order_counts(folders):
    """the same line before the inherited start is overwritten by it"""
    change(folders[0], 'data/techtreemods.xml', '<effect type="TechStatus" status="active">Age0Hill', HUNT % ('0.70', 'Assign') + '<effect type="TechStatus" status="active">Age0Hill')
    assert start(folders).unit('Peasant', 0).now('rate', 'Gather', 'Huntable') == 0


def test_values_grow_with_the_ages(folders):
    s = start(folders)
    assert [s.unit('Guard', a).now('hitpoints') for a in (-1, 1, 2)] == [200, 200, 250]
    assert s.unit('Barn', 0).now('limit') == 10 and s.unit('Barn', -1).now('limit') == 20


def test_a_hidden_technology_fires_only_when_it_was_armed(folders):
    river, hill = start(folders), start(folders, 'Hill')
    assert not river.unit('Barn', 0).on('RangedAttack') and river.unit('Barn', 1).on('RangedAttack')
    assert not hill.unit('Barn', 4).on('RangedAttack')


def test_a_mod_adds_its_condition_to_those_of_the_game(folders):
    assert start(folders).unit('TownCenter', 4).now('limit') == 1
    change(folders[0], 'data/techtreemods.xml', '</techtreemods>',
           '<tech name="EitherWay"><prereqs><techstatus status="Active">ThirdAge</techstatus></prereqs></tech></techtreemods>')
    s = start(folders)
    assert [s.unit('TownCenter', a).now('limit') for a in (1, 2)] == [1, 3]


def test_merge_of_one_technology():
    base = parse(b'<tech name="A"><status>OBTAINABLE</status><flag>One</flag><effects><effect type="X">b</effect></effects></tech>')
    added = merge_tech(base, parse(b'<tech name="A"><status>UNOBTAINABLE</status><effects><effect type="Y">c</effect></effects></tech>'))
    assert [e.get('type') for e in added.iter('effect')] == ['X', 'Y'] and added.findtext('status') == 'UNOBTAINABLE'
    taken = merge_tech(added, parse(b'<tech name="A"><effects><effect mergeMode="remove" type="X">B</effect></effects></tech>'))
    assert [e.get('type') for e in taken.iter('effect')] == ['Y']
    assert merge_tech(base, parse(b'<tech name="A" mergeMode="remove"/>')) is None


# ---- the sentences ------------------------------------------------------------------------------------------------------
def test_an_ability_is_told_with_its_conditions(folders):
    barn = section(sheet(folders), 'Barn')
    line = next(x for x in barn.splitlines() if 'shoots' in x.lower())
    assert 'From Age II' in line and 'only while units are inside' in line and '5 damage' in line and 'at most 3 times' in line
    assert 'hoots' not in section(sheet(folders, 'Hill'), 'Barn')


def test_what_the_sheet_tells(folders):
    text = sheet(folders)
    assert text.startswith('# River People:')
    assert '100 wood' in section(text, 'Barn') and 'limit 10' in section(text, 'Barn')
    guard = section(text, 'Guard')
    assert 'From Age II at Camp: 80 food, 30 s, 200 hitpoints' in guard and '200 / 250' in guard and 'Better Guards' in guard
    assert '| Barn | 10 | card More Barns (+5) |' in text
    assert re.search(r'\*\*4 Guards\*\* \(twice\): Sends 4 Guard', text)
    assert re.search(r'\*\*Better Guards\*\*, Age II, 150 wood, 30 s: Guard: hitpoints \+20%', text)


def test_slash_joins_only_texts_that_differ_in_numbers():
    assert slash(['8 damage, range 16', '12 damage, range 16']) == '8 / 12 damage, range 16'
    assert slash(['8 damage', '12 hitpoints']) is None


# ---- the same facts as data ---------------------------------------------------------------------------------------------
def part(doc, key, title):
    return next(x for s in doc['sections'] if s['id'] == key for x in s['content'] if x.get('title') == title)


def test_the_readable_sheet_is_made_from_the_data_alone(folders):
    """through a JSON file and back: nothing of the page comes from anywhere else"""
    found = nation_sheet.collect('River', [folders[0]], folders[1])
    assert nation_sheet.page(json.loads(nation_sheet.dump(found.data()))) == found.text() == sheet(folders)


def test_the_data_has_plain_numbers_for_each_age(folders):
    doc = nation_sheet.collect('River', [folders[0]], folders[1]).data()
    barn, guard = part(doc, 'buildings', 'Barn'), part(doc, 'units', 'Guard')
    assert (doc['format'], doc['nation'], barn['records'], guard['records']) == (1, 'River', ['Barn'], ['Guard'])
    assert barn['values'][0]['cost'] == {'wood': 100} and barn['values'][0]['limit'] == 10
    first, later = guard['values']
    assert (first['age'], first['hitpoints'], first['seconds'], first['cost']) == (2, 200, 30, {'food': 80}) and later == {'age': 3, 'hitpoints': 250}
    card = next(x for x in part(doc, 'cards', 'Age II')['content'] if x['name'] == '4 Guards')
    assert card['values']['times'] == 2 and card['text'] == 'Sends 4 Guard'


def test_an_army_has_no_hitpoints_of_its_own(folders):
    found = nation_sheet.collect('River', [folders[0]], folders[1])
    found.w.armies['guard'] = [(3, 'peasant')]
    first = found.values('guard', 1)[0]
    assert list(first['brings'].values()) == [3] and first['cost'] == {'food': 80} and not {'hitpoints', 'speed', 'armour'} & set(first)


# ---- the check ----------------------------------------------------------------------------------------------------------
def test_the_check_fails_when_the_sheet_is_older_than_the_data(folders, tmp_path, capsys):
    mod, game = folders
    out = tmp_path / 'sheet.md'
    args = ['River', '--mod', mod, '--game', game]
    assert nation_sheet.main(args + ['--check', str(out)]) == 1                     # no sheet yet
    assert nation_sheet.main(args + ['--out', str(out)]) == 0
    assert nation_sheet.main(args + ['--check', str(out)]) == 0
    change(mod, 'data/techtreemods.xml', 'amount="-10"', 'amount="-8"')
    capsys.readouterr()
    assert nation_sheet.main(args + ['--check', str(out)]) == 1
    told = capsys.readouterr().out
    assert 'older than the data' in told and '+| Barn | 12 |' in told


def test_a_json_file_is_written_and_checked_the_same_way(folders, tmp_path, capsys):
    mod, game = folders
    out, args = tmp_path / 'sheet.json', ['River', '--mod', mod, '--game', game]
    assert nation_sheet.main(args + ['--out', str(out)]) == 0 and json.loads(out.read_text(encoding='utf-8'))['title'] == 'River People'
    assert nation_sheet.main(args + ['--check', str(out)]) == 0
    change(mod, 'data/techtreemods.xml', 'amount="-10"', 'amount="-8"')
    assert nation_sheet.main(args + ['--check', str(out)]) == 1 and 'older than the data' in capsys.readouterr().out


def test_the_sheet_holds_no_path_and_no_carriage_return(folders, tmp_path):
    out = tmp_path / 'sheet.md'
    nation_sheet.main(['River', '--mod', folders[0], '--game', folders[1], '--out', str(out)])
    raw = out.read_bytes()
    assert b'\r' not in raw and tmp_path.name.encode() not in raw and raw.decode('utf-8') == sheet(folders)


def test_without_the_game_it_says_so(folders, monkeypatch, capsys):
    def absent():
        raise NoGame('no archives')
    monkeypatch.setattr(sys.modules['nation_data'], 'Archive', absent)
    assert nation_sheet.main(['River', '--mod', folders[0]]) == 2
    assert 'not on this machine' in capsys.readouterr().err


def test_trace_names_the_technology_behind_a_value(folders):
    mod, game = folders
    told = nation_sheet.trace('River', [mod], 'Barn', game)
    assert re.search(r'Age I +Age0River .*BuildLimit', told) and 'limit = 10 (record 20)' in told and 'Age II  BarnArrows' in told


# ---- the real game ------------------------------------------------------------------------------------------------------
@pytest.fixture(scope='module')
def original():
    try:
        return Data([])
    except NoGame as e:
        pytest.skip('local (steam): %s' % e)


@pytest.mark.local('steam')
def test_known_facts_of_the_original_game(original):
    """three nations whose villagers are known to differ: a script that read single records would get all of them wrong"""
    dutch, ottoman, japanese = (s.unit(s.civ.findtext('settlerprotoname'), 0) for s in (Start(original, c) for c in ('Dutch', 'Ottomans', 'Japanese')))
    assert (dutch.now('limit'), dutch.now('cost', 'Gold'), ottoman.now('limit')) == (50, 100, 25)
    assert [nation_sheet.Sheet.hunts(u) for u in (dutch, ottoman, japanese)] == [True, True, False]
    assert [nation_sheet.Sheet.herds(u) for u in (dutch, ottoman, japanese)] == [True, True, False]
