"""The native Hongyipao cannon (zpKoreanBombard) and its upgrade steps.

It comes with its Veteran step (+20%), as the Cuirassier of the original game: a hidden technology that every player gets for free in the
Fortress Age. Its Guard step is Notorious Wokou (+40%). Then it has the numbers of the Hongyipao which the Koreans add-on trains in Age IV,
and those are the numbers of the Great Bombard. Every step counts from the first value of the unit and the shares add up: 1 + 0.2 + 0.4 = 1.6
in Age IV, and 2.1 with the +50% of Legendary Natives in Age V. The add-on checks that its own cannon takes the same steps.

    python -m pytest scripts/tools/tests/test_hongyipao_steps.py -q
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
CANNON = "zpKoreanBombard"
VETERAN, GUARD = "zpVeteranKoreanBombardShadow", "zpNatHonoredWokou"  # free in Age III, Notorious Wokou in Age IV
STEPS = (VETERAN, GUARD)
AGE_IV = {"hitpoints": 475, "damage": 500, "damagecap": 1000}
SHOT = {"rof": 8, "maxrange": 28, "damagearea": 5}
AGAINST = {"AbstractArtillery": 0.5, "AbstractCavalry": 0.5, "AbstractLightInfantry": 0.5, "xpArrowKnight": 0.5, "Ship": 1.5, "deMalteseGun": 2.5}

UNIT = next(u for u in ET.parse(REPO / "data/protomods.xml").getroot().findall("unit") if u.get("name") == CANNON)
TECHS = {t.get("name"): t for t in ET.parse(REPO / "data/techtreemods.xml").getroot().findall("tech")}


def steps(name, unit=CANNON):
    """{what: share} which one upgrade gives one unit; every line of it counts from the first value"""
    lines = [e for e in TECHS[name].iter("effect") if e.get("type") == "Data" and e.findtext("target").strip() == unit]
    assert {e.get("relativity") for e in lines} == {"BasePercent"} and len(lines) == 2
    assert [e.get("allactions") for e in lines if e.get("subtype") == "Damage"] == ["1"]
    return {e.get("subtype"): float(e.get("amount")) for e in lines}


def test_only_the_guard_upgrade_of_the_wokou_raises_the_cannon():
    assert steps(GUARD) == {"Hitpoints": 1.4, "Damage": 1.4} == steps(GUARD, "zpNatWokouPirate")
    raised_by = [n for n, t in TECHS.items() if any((e.findtext("target") or "").strip() == CANNON and e.get("subtype") in ("Hitpoints", "Damage") for e in t.iter("effect"))]
    assert sorted(raised_by) == sorted(STEPS)


def test_the_veteran_step_is_free_and_comes_by_itself_once():
    """the form of VeteranCuirassierShadow: ready from the start, waits for the Fortress Age only, and nothing else switches it"""
    tech = TECHS[VETERAN]
    assert steps(VETERAN) == {"Hitpoints": 1.2, "Damage": 1.2}
    assert tech.findtext("status") == "OBTAINABLE" and [f.text for f in tech.findall("flag")] == ["Shadow"]
    assert [(p.get("status"), p.text) for p in tech.iter("techstatus")] == [("Active", "Fortressize")]
    assert not [n for n, t in TECHS.items() if any((e.text or "").strip() == VETERAN for e in t.iter("effect"))]
    assert float(UNIT.findtext("allowedage")) == 2  # no cannon before the Fortress Age
    assert list(TECHS).index(VETERAN) < 10  # technologies near the end of the file may silently do nothing


def test_after_both_upgrades_it_has_the_numbers_of_age_iv():
    shot, = UNIT.findall("protoaction")
    share = lambda what: 1 + sum(steps(s)[what] - 1 for s in STEPS)
    assert UNIT.findtext("initialhitpoints") == UNIT.findtext("maxhitpoints")
    assert float(UNIT.findtext("maxhitpoints")) * share("Hitpoints") == pytest.approx(AGE_IV["hitpoints"])
    for what in ("damage", "damagecap"):  # the limit of one shot grows with its damage
        assert float(shot.findtext(what)) * share("Damage") == pytest.approx(AGE_IV[what])


def test_it_shoots_as_the_great_bombard_and_sees_what_it_can_hit():
    shot, = UNIT.findall("protoaction")
    assert {k: float(shot.findtext(k)) for k in SHOT} == SHOT
    assert {b.get("type"): float(b.text) for b in shot.findall("damagebonus")} == AGAINST
    assert float(UNIT.findtext("los")) >= SHOT["maxrange"]


def test_legendary_natives_reach_it():
    """the step of Age V is given to every native warrior of the game, so the unit has to stay one"""
    assert "AbstractNativeWarrior" in [t.text.strip() for t in UNIT.findall("unittype")]
