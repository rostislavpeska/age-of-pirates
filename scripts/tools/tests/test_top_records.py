from pathlib import Path
import warnings
import xml.etree.ElementTree as ET

import pytest

ROOT = Path(__file__).resolve().parents[3]
GUIDE = ROOT / ".claude/skills/aoe-xml/references/top-records.md"
KNOWN = {"zpLockShipCapture", "zpNativeEconomyMiners", "zpNatArcabuceroEstate", "zpNatEclaireurEstate"}


def settings(record):
    for e in record.iter():
        yield e.tag
        yield e.get("type")
        yield e.get("subtype")


@pytest.mark.parametrize("family,count", [("protomods", 12), ("techtreemods", 29)])
def test_prefix(family, count):
    table = GUIDE.read_text("utf8").split("## " + family + ".xml")[1].split("## ")[0]
    rows = [line.split(" | ") for line in table.splitlines() if line.startswith("| zp")]
    expected = {name[2:]: set(setting.split(", ")) - {"none"} for name, setting, _ in rows}
    assert len(rows) == len(expected) == count
    watched = set.union(*expected.values())
    assert len(watched) == (3 if family == "protomods" else 7)
    root = ET.parse(ROOT / "data" / (family + ".xml")).getroot()
    assert [r.get("name") for r in root[:count]] == list(expected)
    for record in root:
        name = record.get("name")
        found = watched.intersection(settings(record))
        if name in expected:
            assert found == expected[name], name
        elif found:
            status = "known" if name in KNOWN else "new"
            warnings.warn(f"{status} below protected section: {name} uses {sorted(found)}")
