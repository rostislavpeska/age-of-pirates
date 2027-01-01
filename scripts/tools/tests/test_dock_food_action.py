"""The food action of the Docks is off for everybody (data/tactics/dock.tactics, AutoGatherHaenyeoFood).

Every Dock of the game reads this one file. The action has the form of the vanilla AutoGatherKontorsFood of the Trading
Post (DEHCREVKontors): switched off and without a rate, so it gives nothing until a tech does both, ActionEnable and
WorkRate, for its own player. No tech of the game or of this mod does; a civilization add-on can.

    python -m pytest scripts/tools/tests/test_dock_food_action.py -q
"""
import xml.etree.ElementTree as ET
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
FOOD = 'AutoGatherHaenyeoFood'


def test_the_food_action_is_off_and_has_no_rate():
    dock = ET.parse(REPO / 'data/tactics/dock.tactics').getroot()
    ours = [a for a in dock.findall('action') if a.findtext('name') == FOOD]
    assert [[(c.tag, c.text) for c in a] for a in ours] == [
        [('name', FOOD), ('type', 'AutoGather'), ('active', '0'), ('persistent', '1')]]
    assert [a.text for a in dock.find('tactic').findall('action')].count(FOOD) == 1


def test_no_tech_and_no_unit_here_uses_it():
    for rel in ('scripts/source/techtreey.xml', 'scripts/source/protoy.xml', 'data/techtreemods.xml', 'data/protomods.xml'):
        assert FOOD.lower() not in (REPO / rel).read_text(encoding='utf-8-sig', errors='replace').lower(), rel
