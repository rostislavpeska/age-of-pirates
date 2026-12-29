"""ttk_calc.py: the numbers come from the installed game, and a unit fights with the attack it uses by itself. A small invented game stands in.

    python -m pytest scripts/tools/tests/test_ttk_calc.py -q
"""
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SHEET = REPO / '.claude' / 'skills' / 'aoe3de-nation-sheet'
sys.path[:0] = [str(REPO / 'scripts' / 'tools'), str(SHEET / 'scripts'), str(SHEET / 'tests')]
import nation_data  # noqa: E402
import small_game  # noqa: E402
import ttk_calc  # noqa: E402


@pytest.fixture
def folders(tmp_path):
    mod, game = small_game.armed()
    return small_game.write(tmp_path / 'mod', mod), small_game.write(tmp_path / 'game', game)


def run(monkeypatch, *argv):
    monkeypatch.setattr(sys, 'argv', ['ttk_calc.py', *argv])
    ttk_calc.main()


def test_it_reads_the_installed_game_and_never_the_old_copy(monkeypatch, capsys):
    """fault 1: without --protoy it read scripts/source/protoy.xml, a copy of October 2025"""
    def no_game():
        raise nation_data.NoGame('no archives')
    monkeypatch.setattr(nation_data, 'Archive', no_game)
    monkeypatch.setattr(ttk_calc, 'load_units', lambda paths: pytest.fail('it reads %s' % paths))
    with pytest.raises(SystemExit) as stop:
        run(monkeypatch, 'Musketeer', 'Hussar')
    assert stop.value.code == 2 and 'not on this machine' in capsys.readouterr().err


def test_the_mod_counts_on_top_of_the_game(folders, monkeypatch, capsys):
    mod, game = folders
    Path(mod, 'data/protomods.xml').write_text('<protomods><unit name="Gunner"><maxhitpoints>140</maxhitpoints></unit></protomods>', encoding='utf-8')
    run(monkeypatch, 'gunner', 'Horseman', '--mod', mod, '--game', game)
    out = capsys.readouterr().out
    assert 'HP: 140.0' in out and 'HP: 300.0' in out and 'with 1 mod(s)' in out


def test_it_takes_the_normal_attack(folders, monkeypatch, capsys):
    """fault 2: DefendShot has the same range and damage and stands first in the record; a salvo reaches further, a blow at guardians is stronger"""
    mod, game = folders
    run(monkeypatch, 'Gunner', 'Horseman', '--mod', mod, '--game', game)
    assert 'Attack used: Shot (damage=20.0' in capsys.readouterr().out


def test_with_a_plain_file_the_names_of_other_stances_are_passed_over(tmp_path, monkeypatch, capsys):
    attack = '<protoaction><name>%s</name><damage>%d</damage><maxrange>%d</maxrange><rof>3</rof></protoaction>'
    unit = '<unit name="%s"><maxhitpoints>100</maxhitpoints><unittype>Military</unittype>%s</unit>'
    path = tmp_path / 'protoy.xml'
    path.write_text('<proto>' + unit % ('A', attack % ('DefendRangedAttack', 20, 12) + attack % ('VolleyRangedAttack', 20, 12))
                    + unit % ('B', attack % ('GuardianAttack', 30, 0) + attack % ('MeleeHandAttack', 25, 0)) + '</proto>', encoding='utf-8')
    run(monkeypatch, 'A', 'B', '--protoy', str(path))
    out = capsys.readouterr().out
    assert 'Attack used: VolleyRangedAttack' in out and 'Attack used: MeleeHandAttack' in out and str(path) in out
    with pytest.raises(SystemExit):
        run(monkeypatch, 'A', 'B', '--protoy', str(tmp_path / 'nothing.xml'))
