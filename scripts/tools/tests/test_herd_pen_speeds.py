"""Herd animals fatten at every pen of the original game at the original speed.

The mod repeats the Gather action of each herd animal only to add its own buildings. Goat and Cow were written with the
values of the Sheep (0.5; found and corrected 2026-12-29). A deliberate change of a speed needs its line in DELIBERATE.

The captured town mill (zpSPCTownMill) gives every animal half its pen speed, before and after every livestock improvement.

    python -m pytest scripts/tools/tests/test_herd_pen_speeds.py -q
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
DELIBERATE: dict[tuple[str, str], float] = {}  # (animal, place): speed


def speeds(path):
    """{animal: {place: speed}} of the Gather action of every unit that can fatten at a Livestock Pen"""
    out = {}
    for u in ET.parse(path).getroot().iter("unit"):
        for a in u.findall("protoaction"):
            if a.findtext("name") == "Gather":
                rates = {r.get("type"): float(r.text) for r in a.findall("rate")}
                if "LivestockPen" in rates:
                    out[u.get("name")] = rates
    return out


ORIGINAL, MOD = speeds(REPO / "scripts/source/protoy.xml"), speeds(REPO / "data/protomods.xml")


def test_the_original_places_keep_the_original_speeds():
    both = set(ORIGINAL) & set(MOD)
    assert {"Sheep", "ypGoat", "Cow", "Llama", "ypYak"} <= both
    wrong = {(n, p): (MOD[n][p], v) for n in both for p, v in ORIGINAL[n].items() if MOD[n].get(p, v) != DELIBERATE.get((n, p), v)}
    assert not wrong, f"(mod, original): {wrong}"


def test_the_second_livestock_pen_is_as_fast_as_the_first():
    """zpLivestockPenClone has the name of the Livestock Pen in the game: one building for the player, one speed"""
    pens = {n: (r["LivestockPen"], r["zpLivestockPenClone"]) for n, r in MOD.items() if "zpLivestockPenClone" in r}
    assert len(pens) > 10 and not {n: v for n, v in pens.items() if v[0] != v[1]}


def test_the_town_mill_gives_every_animal_half_its_pen_speed():
    """Goat and Cow had the Sheep's 0.25, the domestic pig the full 0.5 of its pen (corrected 2026-12-29)"""
    mill = {n: (r["LivestockPen"], r["zpSPCTownMill"]) for n, r in MOD.items()}
    assert len(mill) > 15 and {"Sheep", "ypGoat", "Cow", "zpDomesticPig"} <= set(mill)
    assert not {n: v for n, v in mill.items() if v[1] != v[0] / 2}


def livestock_improvements(path):
    """{technology: {place: factor}}: what raises the speed of every herd animal at a place, as a part of the base speed"""
    out = {}
    for t in ET.parse(path).getroot().iter("tech"):
        for e in t.iter("effect"):
            what = (e.get("subtype"), e.get("action"), e.get("relativity"), (e.findtext("target") or "").strip())
            if what == ("WorkRate", "Gather", "BasePercent", "Herdable"):
                assert e.get("unittype") not in out.setdefault(t.get("name"), {}), (t.get("name"), "raises one place twice")
                out[t.get("name")][e.get("unittype")] = float(e.get("amount"))
    return out


def test_every_livestock_improvement_works_at_the_town_mill_as_at_a_pen():
    """The same percentage of half the speed: the mill stays at half the pen at every step"""
    original, mod = (livestock_improvements(REPO / p) for p in ("scripts/source/techtreey.xml", "data/techtreemods.xml"))
    pen = {n: r["LivestockPen"] for records in (original, mod) for n, r in records.items() if "LivestockPen" in r}
    assert {"SelectiveBreeding", "HCFatterSheepTeam", "NatXPNavajoShepherds", "zpParliamentWelshDrovers"} <= set(pen)
    assert {n: r["zpSPCTownMill"] for n, r in mod.items() if "zpSPCTownMill" in r} == pen


def test_an_addition_to_an_original_improvement_only_adds():
    """Without mergemode the record of the mod would stand in for the original one"""
    names = {t.get("name") for t in ET.parse(REPO / "scripts/source/techtreey.xml").getroot().iter("tech")}
    for t in ET.parse(REPO / "data/techtreemods.xml").getroot().iter("tech"):
        if t.get("name") in names and any(e.get("unittype") == "zpSPCTownMill" for e in t.iter("effect")):
            assert [c.tag for c in t] == ["effects"] and all(e.get("mergemode") == "add" for e in t.iter("effect")), t.get("name")
