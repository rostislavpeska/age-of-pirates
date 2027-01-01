"""The balance table on the small invented game: nation River trains Repeaters, nation Hill of the "original" trains Gunners; both train Horsemen and Sweepers."""
import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'scripts')]
import nation_balance  # noqa: E402
import small_game  # noqa: E402
from nation_balance import Balance, Fighter, fight  # noqa: E402
from nation_data import Data, NoGame  # noqa: E402
from nation_state import NoNation, Unit  # noqa: E402
from nation_words import Words  # noqa: E402


@pytest.fixture
def folders(tmp_path):
    """(mod, game) of the small game with soldiers"""
    mod, game = small_game.armed()
    return small_game.write(tmp_path / 'mod', mod), small_game.write(tmp_path / 'game', game)


@pytest.fixture
def balance(folders):
    return Balance(Data([folders[0]], folders[1]), 'River')


def hill(balance, unit, age):
    return Fighter(balance.others[0], unit, age)


def look(balance, unit='repeater', age=1):
    return balance.look(unit, age), {r['key']: r for r in balance.look(unit, age)['rows']}


def test_the_normal_attacks_are_those_of_the_first_stance(folders, balance):
    """not the attack of a stance that a player has to choose, not the one against treasure guardians, not the salvo of a power"""
    assert hill(balance, 'gunner', 1).own == {'ranged': 'shot', 'hand': 'blow'}
    alone = Unit(NoNation(balance.data), 'gunner', 1)
    assert Words.own_attacks(alone) == {'ranged': 'shot', 'hand': 'blow'} and Words.charged_attacks(alone) == []


def test_an_attack_that_has_to_charge_is_no_normal_attack(folders, balance):
    """the sweep of 18 stands first in the stance and is ready every 30 seconds; the soldier fights with the blow of 9. The mark may also stand in the
    record of the unit alone"""
    sweeper = hill(balance, 'sweeper', 1)
    assert sweeper.own == {'hand': 'blow'} and sweeper.values()['damage'] == 9 and Words.charged_attacks(sweeper.x) == ['sweep']
    units, tactics = Path(folders[1], 'data/protoy.xml'), Path(folders[1], 'data/tactics/sweeper.tactics')
    tactics.write_text(tactics.read_text(encoding='utf-8').replace('<chargeaction>1</chargeaction>', ''), encoding='utf-8')
    units.write_text(units.read_text(encoding='utf-8').replace('<damagecap>54</damagecap>', '<damagecap>54</damagecap><chargeaction>1</chargeaction>'), encoding='utf-8')
    assert Words.own_attacks(Unit(NoNation(Data([folders[0]], folders[1])), 'sweeper', 1)) == {'hand': 'blow'}


def test_the_values_of_a_unit(balance):
    v = hill(balance, 'gunner', 1).values(hill(balance, 'horseman', 1))
    assert (v['cost'], v['population'], v['train'], v['hitpoints'], v['hand armour'], v['speed']) == (100, 1, 30, 100, 20, 4)
    assert (v['damage'], v['every'], v['range'], v['dps']) == (20, 3, 12, 6.67)
    assert v['against'] == 20                    # the blow, 10 x 3 every 1.5 s, is better than the shot, 20 x 0.5 every 3 s
    assert (v['hitpoints for 100'], v['dps for 100'], v['against for 100']) == (100, 6.67, 20)


def test_every_shot_of_an_attack_counts(balance):
    river = Fighter(balance.nation, 'repeater', 1)
    assert river.values()['damage'] == 60 and river.values()['shots'] == 3 and river.values()['dps'] == 20
    assert river.hit('shot', hill(balance, 'horseman', 1)) == 30


def test_a_unit_stands_beside_the_original_units_with_its_job(balance):
    seen, rows = look(balance)
    assert seen['units'] == ['Gunner']           # no hero, no horseman, not the unit of the mod itself
    assert (rows['damage']['value'], rows['damage']['low'], rows['damage']['mark']) == (60, 20, 'above all')
    assert rows['hitpoints']['mark'] == '' and 'aimed' not in rows and 'siege armour' not in rows
    assert seen['closest']['name'] == 'Gunner' and seen['closest']['differs'] == {'damage': [60, 20], 'shots': [3, 1]}


def test_a_later_age_has_the_levels_of_that_age(balance):
    assert hill(balance, 'gunner', 1).hitpoints == 100 and hill(balance, 'gunner', 2).hitpoints == 150
    seen, rows = look(balance, age=2)
    assert (rows['hitpoints']['value'], rows['hitpoints']['low'], rows['hitpoints']['mark']) == (100, 150, 'below all')


def test_a_copy_is_called_a_copy(folders):
    Path(folders[0], 'data/tactics/repeater.tactics').write_text('<x/>'.replace('<x/>', small_game.gunner_tactics()), encoding='utf-8')
    b = Balance(Data([folders[0]], folders[1]), 'River')
    assert b.look('repeater', 1)['closest']['differs'] == {}
    assert 'with the same numbers' in nation_balance.page(b.table())


def test_a_fight(balance):
    """the horseman takes one shot of 20 x 0.5 on his way (10 metres at speed 8), then blows of 30 every 1.5 s from the third second, when the
    gunner has loaded again; his own blows of 25 x 0.8 need 5 hits, one a second. So he is there after 1.25 s, wins after 5.25 s and took 10 + 30 + 30"""
    gunner, horseman = hill(balance, 'gunner', 1), hill(balance, 'horseman', 1)
    winner, left = fight(gunner, horseman)
    assert winner == -1 and left == pytest.approx(230 / 300)
    assert fight(horseman, gunner) == (1, pytest.approx(230 / 300))
    assert fight(gunner, gunner) == (0, 0.0)


def test_armies_of_equal_cost(balance):
    """two gunners for each horseman: the same fight, but twice the blows, and a hit never kills more than one"""
    gunner, horseman = hill(balance, 'gunner', 1), hill(balance, 'horseman', 1)
    assert fight(gunner, horseman, 200)[0] == -1
    assert fight(gunner, horseman, 200)[1] < fight(gunner, horseman)[1]
    assert fight(Fighter(balance.nation, 'repeater', 1), gunner, 200)[0] == 1


def test_the_table_as_a_page_and_as_data(folders, tmp_path, capsys):
    mod, game = folders
    page, data = tmp_path / 'table.md', tmp_path / 'table.json'
    for out in (page, data):
        assert nation_balance.main(['River', '--mod', mod, '--game', game, '--out', str(out)]) == 0
    text, doc = page.read_bytes(), json.loads(data.read_text(encoding='utf-8'))
    assert b'\r' not in text and str(tmp_path).encode() not in text
    text = text.decode('utf-8')
    assert '## Repeater' in text and '| Damage of one attack, all shots | **60** | 20 (Gunner) | 20 | 20 (Gunner) | above all |' in text
    assert [u['name'] for u in doc['units']] == ['Horseman', 'Sweeper', 'Repeater'] and doc['nation'] == 'River' and doc['left_out'] == ['Champion']
    assert [f['against'] for f in doc['fights'][2]['fights']] == ['Gunner', 'Sweeper', 'Horseman']
    assert [(f['name'], f['original']) for f in doc['fights']] == [
        ('Horseman', False), ('Sweeper', False), ('Repeater', False), ('Gunner', True), ('Sweeper', True), ('Horseman', True)]
    assert '| Repeater | wins, ' in text and '| Gunner (original) | draw | ' in text


def test_one_unit_only(folders, capsys):
    mod, game = folders
    assert nation_balance.main(['River', '--mod', mod, '--game', game, '--unit', 'Horseman']) == 0
    text = capsys.readouterr().out
    assert '## Horseman' in text and '## Repeater' not in text
    with pytest.raises(SystemExit, match='Horseman, Sweeper, Repeater'):
        nation_balance.main(['River', '--mod', mod, '--game', game, '--unit', 'Champion'])


def test_without_the_game_it_says_so(folders, monkeypatch, capsys):
    def no(*_):
        raise NoGame('no archives')
    monkeypatch.setattr(nation_balance, 'Data', no)
    assert nation_balance.main(['River', '--mod', folders[0]]) == 2
    assert 'not on this machine' in capsys.readouterr().err


@pytest.mark.local('steam')
def test_the_original_nations():
    """no numbers here: every playable nation is found, every job has units, and nobody attacks with a power"""
    b = Balance(Data([]), 'British')
    assert len(b.others) >= 20
    pool = b.pool(3)
    assert {j for j, *_ in pool} == set(nation_balance.JOBS)
    assert all(f.every(f.main) >= 0.5 and f.price and f.hitpoints for _, f, _ in pool)
