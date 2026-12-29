"""Herd animals fatten at every pen of the original game at the original speed.

The mod repeats the Gather action of each herd animal only to add its own buildings. Goat and Cow were written with the
values of the Sheep (0.5; found and corrected 2026-12-29). A deliberate change of a speed needs its line in DELIBERATE.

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
