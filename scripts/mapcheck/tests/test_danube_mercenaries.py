"""The Danube's mercenaries: three different units out of a Central European set of eight, drawn once per match.

A standard map (.claude/skills/rm-workflow, "Standard map or historical map") has no fixed list, but the default pool of
the original game is a worldwide mix with none of the mod's own Central European units in it. So zpdanube.xs switches the
default pool off and draws from its own eight.

The script runs through mapsim's interpreter with real rolls instead of the interpreter's nominal ones. The draw itself
is also run for every possible outcome of its rolls.
"""
from __future__ import annotations

import itertools
import random
import re
import sys
from collections import Counter
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO))

from scripts.mapsim.scene import Scenario  # noqa: E402
from scripts.mapsim.xs_extract import Extractor  # noqa: E402

DANUBE = REPO / "game" / "randmaps" / "zpdanube.xs"
CENTRAL_EUROPE = {"zpMercBohemianKnight", "zpMercHussiteWagon", "zpMercTeutonicCavalry", "MercJaeger", "deMercPandour",
                  "deMercGrenadier", "MercLandsknecht", "MercBlackRider"}
HIRE_BUILDINGS = ("Saloon", "deTavern", "ypMonastery")   # Europeans, Europeans on European maps, every Asian nation


class Dice(Extractor):
    """The interpreter with real rolls; it notes the mercenary calls and where the last placement stood."""

    def __init__(self, scenario, roll):
        super().__init__(scenario)
        self.roll, self.calls, self.placed_after = roll, [], False

    def call(self, name, args, line):
        if name == "rmRandInt":
            return self.roll(int(args[0]), int(args[1]))
        if name in ("rmEnableMerc", "rmEnableOutlaw", "rmDisableDefaultMercs", "rmDisableCivTypeMercRestriction"):
            self.calls.append((name, args))
        elif self.calls and (name.startswith("rmPlace") or name == "rmBuildArea"):
            self.placed_after = True
        return super().call(name, args, line)

    @property
    def drawn(self):
        return [args[0] for name, args in self.calls if name == "rmEnableMerc"]


def _draw_block():
    """The script's own draw, from its heading to the triggers, as a script of its own."""
    text = DANUBE.read_text(encoding="utf-8")
    m = re.search(r"// _+ LOCAL MERCENARIES _+\n(.*?)// \*+ TRIGGERS \*+", text, re.S)
    assert m, "zpdanube.xs has no LOCAL MERCENARIES block before its triggers"
    return "void main(void)\n{\n" + m.group(1) + "\n}\n"


def _ranges(block):
    return [(int(a), int(b)) for a, b in re.findall(r"rmRandInt\((\d+),\s*(\d+)\)", block)]


@pytest.mark.parametrize("players", [2, 8])
def test_the_whole_script_draws_three_units_once_for_everybody(players):
    rng = random.Random(players)
    run = Dice(Scenario(players=players, teams=2), rng.randint)
    run.run(DANUBE.read_text(encoding="utf-8"))
    assert len(run.drawn) == 3 and len(set(run.drawn)) == 3, run.drawn    # per player it would be 3 x players
    assert set(run.drawn) <= CENTRAL_EUROPE
    assert ("rmDisableDefaultMercs", [True]) in run.calls                  # the worldwide mix is off
    assert ("rmDisableCivTypeMercRestriction", [True]) in run.calls        # and no nation is left out
    assert not run.placed_after, "a roll before a placement changes the map of a given seed"


def test_every_outcome_is_three_different_units_and_all_are_equally_likely():
    block = _draw_block()
    ranges = _ranges(block)
    sets = Counter()
    for rolls in itertools.product(*(_sides(lo, hi) for lo, hi in ranges)):
        it = iter(rolls)
        run = Dice(Scenario(players=2, teams=2), lambda lo, hi: next(it))
        run.run(block)
        assert len(run.drawn) == 3 and len(set(run.drawn)) == 3, (rolls, run.drawn)
        weight = 1
        for (lo, hi), r in zip(ranges, rolls):
            weight *= (hi - 3) if r == 4 and hi > 3 else 1
        sets[frozenset(run.drawn)] += weight
    assert set().union(*sets) == CENTRAL_EUROPE
    assert len(sets) == 56 and len(set(sets.values())) == 1, sets          # every trio of eight, each as often


def _sides(lo, hi):
    """The rolls that can differ: the draw compares a roll with 3 or less, so 4 stands for every higher one."""
    return range(lo, min(hi, 4) + 1)


def test_every_unit_can_be_hired_by_europeans_and_asians():
    text = (REPO / "scripts/source/protoy.xml").read_text(encoding="utf-8-sig")
    text += (REPO / "data/protomods.xml").read_text(encoding="utf-8-sig")
    for building in HIRE_BUILDINGS:
        rows = "".join(re.findall(r'<unit [^>]*name="%s"[^>]*>(.*?)</unit>\s*<(?:unit|!--|/)' % building, text, re.S))
        assert CENTRAL_EUROPE <= set(re.findall(r"<train [^>]*>([^<]+)</train>", rows)), building
