"""Compare additive data against --base HEAD, or compare two XML paths.

--allow NAME is repeatable. Shifts caused by insertions/deletions are informational
except at protected positions. Duplicate keys and stale twins always fail.
"""
import argparse
from collections import Counter
import difflib
from pathlib import Path
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / ".claude/skills/aoe3de-bar-archives/scripts"))
import xmbc

TOP = {"protomods": 12, "techtreemods": 29}


def content(e):
    # Ignore indentation between elements, retain text and mixed-content tails.
    return (e.tag, sorted(e.items()), e.text if not len(e) or (e.text or "").strip() else None,
            [(content(c), c.tail if (c.tail or "").strip() else None) for c in e])


def records(root):
    container = root
    for tag in ("stringtable", "language", "nuggets"):
        if len(container) == 1 and container[0].tag == tag:
            container = container[0]
    rows = {}
    seen = Counter()
    duplicates = []
    for e in container:
        name = (e.get("name") or e.get("_locid") or e.findtext("name")
                or ((e.text or "").strip() if e.tag in ("type", "protounit") else e.tag))
        seen["name", name] += 1
        count = seen["name", name]
        # Map and ability fragments can legitimately repeat in the baseline.
        if count > 1:
            duplicates.append(("name", name, count))
        for field, value in (("id", e.get("id")), ("dbid", e.findtext("dbid"))):
            if value and value.strip():
                number = value.strip()
                if number.isdecimal():
                    number = str(int(number))
                seen[field, number] += 1
                if seen[field, number] > 1:
                    duplicates.append((field, number, name))
        rows[name if count == 1 else f"{name}#{count}"] = content(e)
    if not (container.text or "").strip():
        container.text = None
    container[:] = []
    return rows, duplicates, content(root)


def compare(before, after, allow=()):
    old, existing, header = records(before)
    new, duplicates, current = records(after)
    errors = 0

    def report(kind, name, detail=""):
        nonlocal errors
        print(kind, name, detail)
        if kind != "shifted" and name not in allow:
            errors += 1

    if header != current:
        report("changed", "<root>")
    for key in duplicates:
        if after.tag in ("abilitymods", "mapspecifictechmods") and key in existing:
            continue
        print("duplicate", *key)
        errors += 1
    for name in old:
        if name not in new:
            report("removed", name)
        elif old[name] != new[name]:
            report("changed", name)
    for name in new:
        if name not in old:
            report("added", name)

    # Match common records in order, independently of insertions and deletions.
    a = [n for n in old if n in new]
    b = [n for n in new if n in old]
    stable = set()
    for i, _, size in difflib.SequenceMatcher(None, a, b, autojunk=False).get_matching_blocks():
        stable.update(a[i:i + size])
    positions = {n: i for i, n in enumerate(old)}
    for j, name in enumerate(new):
        if name not in positions:
            continue
        i = positions[name]
        if i != j and min(i, j) < TOP.get(before.tag, 0):
            report("protected move", name, f"{i} -> {j}")
        elif name not in stable:
            report("moved", name, f"{i} -> {j}")
        elif i != j:
            report("shifted", name, f"{i} -> {j}")
    return errors


def verify(root, twin, label):
    raw = xmbc.bartool.unwrap_alz4(twin)
    if xmbc.Compiler(root).payload(root) == raw:
        return 0
    decoded = xmbc.bartool.xmb_to_element(raw)
    if xmbc.canon(decoded) == xmbc.canon(root):
        return 0  # line metadata or attribute order differs
    print("stale twin", label)
    compare(ET.fromstring(ET.tostring(root)), decoded)
    return 1


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def pairs(args):
    if args.files:
        left, right = map(Path, args.files)
        twins = [Path(str(p) + ".xmb") for p in (left, right)]
        required = any(p.exists() for p in twins)
        yield right, [(p.read_bytes(), t.read_bytes() if required else None)
                      for p, t in zip((left, right), twins)]
        return
    base = git("rev-parse", "--verify", "--end-of-options", args.base + "^{commit}").decode().strip()
    tracked = set(git("ls-tree", "-r", "--name-only", base, "data").decode().splitlines())
    paths = tracked | {p.relative_to(ROOT).as_posix() for p in (ROOT / "data").rglob("*mods.xml")}
    for path in sorted(paths):
        if not path.endswith("mods.xml") or (path.startswith("data/strings/") and
                                             path != "data/strings/english/stringmods.xml"):
            continue
        source = ROOT / path
        old = [git("show", f"{base}:{path}{s}") for s in ("", ".xmb")] if path in tracked else None
        new = [Path(str(source) + s).read_bytes() for s in ("", ".xmb")] if source.exists() else None
        yield path, (old, new)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", default="HEAD")
    parser.add_argument("--allow", action="append", default=[])
    parser.add_argument("files", nargs="*")
    args = parser.parse_args(argv)
    if len(args.files) not in (0, 2):
        parser.error("supply two paths or neither")
    errors = 0
    try:
        for label, (old, new) in pairs(args):
            print(label)
            before = ET.fromstring(old[0]) if old else ET.Element("missing")
            after = ET.fromstring(new[0]) if new else ET.Element("missing")
            if old and old[1] is not None:
                errors += verify(before, old[1], "before")
            if new and new != old and new[1] is not None:
                errors += verify(after, new[1], "after")
            errors += compare(before, after, args.allow)
    except (OSError, ET.ParseError, ValueError, IndexError, struct.error, subprocess.CalledProcessError) as exc:
        print(f"Cannot complete comparison: {exc}", file=sys.stderr)
        return 2
    print(f"{errors} unexpected differences")
    return int(bool(errors))


if __name__ == "__main__":
    sys.exit(main())
