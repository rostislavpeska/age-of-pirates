"""Verify a Priority 1 local data mod through Installed Mods, using gamewin.

Run --check --mod NAME offline first. For an authorized live run open Installed
Mods at the top, verify its first row and save the unobscured panel with gamewin.
Pass --mod NAME --panel SCREENSHOT --evidence NEW_SCRATCH_DIR. The panel must
be from this game layout. Do not start a match until this command succeeds.
A separate in-game control must still prove the intended build is loaded.
"""
from __future__ import annotations

import argparse
import ctypes
import hashlib
import json
from pathlib import Path
import re
import sys
import time
import xml.etree.ElementTree as ET

from PIL import Image, ImageChops

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
MODS = REPO.parents[1]
LOG = MODS.parent.parent / "Logs" / "Age3Log.txt"
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / ".claude/skills/aoe3de-bar-archives/scripts"))
import gamewin as gw  # noqa: E402

DATA = ("protomods", "protounitcommandmods", "techtreemods", "civmods",
        "abilities/abilitymods", "abilities/powermods", "strings/english/stringmods",
        "unittypes", "unittransform")


def builds(root):
    """Compare actual installed trees. Timestamps alone miss stale/copy errors."""
    import bartool
    import xmbc

    hashes = {}
    files = {root / "data" / (name + ".xml") for name in DATA}
    files.update((root / "data").glob("homecity*.xml"))
    for source in sorted(files):
        if not source.is_file():
            continue
        twin = source.with_suffix(".xml.xmb")
        xml, xmb = source.read_bytes(), twin.read_bytes()
        decoded = bartool.xmb_to_element(bartool.unwrap_alz4(xmb))
        if xmbc.canon(ET.fromstring(xml)) != xmbc.canon(decoded):
            raise ValueError(f"Stale {twin}. Recompile before reloading.")
        for path, data in ((source, xml), (twin, xmb)):
            hashes[str(path.relative_to(root))] = hashlib.sha256(data).hexdigest()
    if not hashes:
        raise ValueError(f"No supported data files under {root}")
    return hashes


def profile(name):
    mods = json.loads((MODS / "age3-mod-status.json").read_text(encoding="utf-8-sig"))["Mods"]
    top = [m for m in mods if m["Priority"] == 1]
    if len(top) != 1 or Path(top[0]["Path"].replace("\\", "/")) != Path("local") / name:
        raise ValueError(f"Priority 1 is not local/{name}. Check the active profile.")
    return {m["Path"]: (m["Priority"], m["Enabled"]) for m in mods}


def radio(frame):
    # The 1080p UI is centred on wide clients. Never stretch a 16:9 x coordinate.
    w, h = frame.size
    if w < 16 * h / 9 or h < 720:
        raise ValueError("Unsupported game layout")
    scale = h / 1080
    return round(w / 2 - 858 * scale), round(260 * scale)


def checked(frame, reference):
    """Reject other screens, scrolled rows, hover highlights and ambiguous pixels."""
    if frame.size != reference.size:
        raise ValueError("Panel size changed")
    x, y = radio(frame)
    scale = frame.height / 1080

    def box(a, b, c, d):
        return (x + round(a * scale), y + round(b * scale),
                x + round(c * scale), y + round(d * scale))

    area = box(55, -13, 738, 13)
    label = frame.crop(area).convert("L")
    before = reference.crop(area).convert("L")
    if label.getextrema()[1] < 155 or ImageChops.difference(label, before).getextrema()[1] > 45:
        raise ValueError("First row does not match the reviewed mod label")
    for dy in (0, 40):
        for dx in (-12, 12):
            ring = frame.crop(box(dx - 3, dy - 6, dx + 3, dy + 6))
            if sum(r > 140 and g > 105 and r > 1.3*b for r, g, b in ring.getdata()) < 6*scale**2:
                raise ValueError("Installed Mods circles not visible")
    centre = frame.crop(box(-3, -3, 3, 3))
    if all(g > 180 and b > 180 and r < 140 for r, g, b in centre.getdata()):
        return True
    if all(max(pixel) < 100 for pixel in centre.getdata()):
        return False
    raise ValueError("Unrecognised checkbox state")


def verify_state(frame, reference, initial, current, expected):
    top = next(k for k, v in initial.items() if v[0] == 1)
    if current != {**initial, top: (1, expected)}:
        raise ValueError("Saved mod list disagrees or another mod changed")
    if checked(frame, reference) != expected:
        raise ValueError("Checkbox did not reach the requested state")


def log_delta(text, name):
    """Only parse bytes written after Back, never the previous reload."""
    last = text.rsplit("Data CRC version set to ", 1)
    if len(last) != 2 or "Enabled Mods:" not in last[1]:
        return None
    if not re.search(r'\b1\s+"' + re.escape(name) + r'"\s+Crc:', last[1].split("Enabled Mods:")[-1], re.I):
        return None
    return last[1].splitlines()[0]

def cycle(snapshot, click):
    # No retries. A missed OFF must never cause another click, even when ON is visible.
    snapshot("01-before", True)
    click(False)
    snapshot("02-off", False)
    click(True)
    snapshot("03-on", True)


def reload_mod(name, root, hashes, panel, out):
    if any((p / ".git").exists() for p in (out, *out.parents)) or out.is_relative_to(MODS):
        raise ValueError("Use a new scratch folder outside mods and git repositories")
    out.mkdir(parents=True, exist_ok=False)
    initial = profile(name)
    reference = Image.open(panel).convert("RGB")
    if not checked(reference, reference):
        raise ValueError("Inspect the enabled Priority 1 row before reloading")
    ctypes.windll.user32.SetProcessDPIAware()
    pilot = gw.open_pilot(False)
    if not pilot:
        raise ValueError("Game window unavailable")
    if not gw.is_foreground(pilot.hwnd):
        pilot.focus()
        time.sleep(0.5)

    def guard():
        if not gw.is_foreground(pilot.hwnd) or gw.find_window() != pilot.hwnd or pilot.size() != reference.size:
            raise ValueError("Game lost focus, closed or changed size. Stopped.")

    def snapshot(label, expected):
        guard()
        frame = pilot.grab()
        guard()
        frame.save(out / (label + ".png"))
        current = profile(name)
        (out / (label + ".json")).write_text(json.dumps(current, indent=2), encoding="utf-8")
        verify_state(frame, reference, initial, current, expected)
        print(f"{label} verified in game and profile", flush=True)

    def press(point):
        guard()
        xy = gw.to_screen(*gw.norm(*point, reference.size), pilot.client())
        pilot._mouse(*xy, gw.MOUSEEVENTF_MOVE)
        time.sleep(.12)
        guard()
        pilot._mouse(*xy, gw.MOUSEEVENTF_LEFTDOWN)
        try:
            time.sleep(.10)
        finally:
            pilot._mouse(*xy, gw.MOUSEEVENTF_LEFTUP)
        guard()
        pilot._mouse(*gw.to_screen(.70, .65, pilot.client()), gw.MOUSEEVENTF_MOVE)

    def toggle(enabled):
        press(radio(reference))
        time.sleep(2 if enabled else 1.5)

    LOG.stat()  # fail before any clicks if the retail log is unavailable
    cycle(snapshot, toggle)
    offset = LOG.stat().st_size
    x, _ = radio(reference)
    press((round(x - 340 * reference.height / 1080), round(23 * reference.height / 1080)))
    for _ in range(60):
        time.sleep(.5)
        guard()
        with LOG.open("rb") as stream:
            stream.seek(offset)
            crc = log_delta(stream.read().decode("utf-8", errors="replace"), name)
        if crc:
            break
    else:
        raise ValueError("No fresh Data CRC and enabled target in game log. Discard this run.")
    if profile(name) != initial or builds(root) != hashes:
        raise ValueError("Profile or data changed during reload. Discard this run.")
    guard()
    pilot.shot(str(out / "04-return.png"))
    record = dict(mod=name, crc=crc, sha256=hashes, runtime_control_required=True)
    (out / "reload.json").write_text(json.dumps(record, indent=2), encoding="utf-8")
    print(f"OFF then ON verified for {name}. Fresh Data CRC {crc}. Check the in-game control before scoring.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare installed XML/XMB without screen input")
    parser.add_argument("--mod", default=REPO.name, help="exact local mod folder name")
    parser.add_argument("--panel", type=Path, help="reviewed gamewin screenshot of Installed Mods, row 1 enabled")
    parser.add_argument("--evidence", type=Path, help="new directory outside mods and git")
    args = parser.parse_args()
    root = (MODS / "local" / args.mod).resolve()
    if root.parent != (MODS / "local").resolve() or root.name != args.mod:
        parser.error("Provide one local mod directory name")
    hashes = builds(root)
    print(f"{root.name} verified {len(hashes)//2} installed XML/XMB pairs")
    if not args.check:
        if not args.panel or not args.evidence:
            parser.error("Live reload requires --panel and --evidence")
        reload_mod(args.mod, root, hashes, args.panel, args.evidence.resolve())


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, StopIteration, ET.ParseError) as err:
        raise SystemExit(f"Reload stopped. Inspect the mod state before continuing. {err}")
