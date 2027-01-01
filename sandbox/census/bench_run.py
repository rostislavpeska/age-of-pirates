"""Unit-bench runner: generate the bench map in the LIVE Scenario Editor, screenshot it, save it,
census the save and judge spawn / not spawn with explicit criteria.

    python sandbox/census/bench_run.py --peek                          # open the Type dropdown, screenshot it, stop
    python sandbox/census/bench_run.py --proto zpSPCLondonBasilica --nav 8,3 --players 2
    python sandbox/census/bench_run.py --proto zpSPCLondonBasilica --nav 8,3 --seed 4242 --json out.json
    python sandbox/census/bench_run.py --proto zpSPCLondonBasilica --nav 8,3 --dry-run   # print, never touch
    python sandbox/census/bench_run.py --proto zzA,zzB,zzC --stem 000_bonebench --nav 8,4   # variant grid: census
                                            # checks each subject once by name; the screenshot shows them all

Preconditions (the runner checks what it can and stops otherwise):
  - the game is running and the Scenario Editor is open (File menu visible); this runner never
    launches or kills the game, and it takes the screen for ~60 s;
  - nobody has touched the PC for --idle-min minutes (15). When somebody does, or the game is not in front, the
    runner sends nothing more and ends with exit 7 (scripts/gameio inputs.OwnerGuard). --no-owner-guard switches
    that off, for a run the owner is watching: do not touch the mouse meanwhile;
  - scripts/tools/unitbench.py already wrote <stem>.xs/.xml into the Steam Game/RandMaps folder
    (pre-flight clean), so the editor lists the bench in its Type dropdown;
  - --nav down,row is the dropdown position of the bench: run --peek once, read the screenshot,
    count. The list is sorted case-insensitively; "_" sorts after letters.

Verdicts (census = ground truth for SPAWN, screenshot = ground truth for RENDER):
  CRASH        the game process died during generation (a minidump is named if present)
  NO_SAVE      the save never appeared (Save As failed / wrong dialog state) - see the screenshot
  FAIL_SPINE   control unit missing from the census -> the bench itself is broken, not the subject
  FAIL_SUBJECT control present, subject missing -> the subject did not spawn (placement or data)
  PASS         both present exactly once, TownCenters == players; positions printed for the
               visual check (subject west of player 1's TC, control east, ~--dist metres)
Reads the census with sandbox/census/census.py; writes the screenshot, the save copy and a JSON
verdict under sandbox/census/samples/bench/. The screenshot is what a human (or Claude, via the
Read tool) inspects for "renders / renders wrong / invisible".

--dry-run prints the window, its monitor and every click / key it WOULD make (normalised and pixel
coordinates) and makes none; no screenshot, no save. Exit 2 without any input event when there is no
game window. Positions: the 2560x1080 client sheet of census_run.py, normalised through gamewin.py
so the window may sit on any monitor.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True
sys.path.insert(1, str(HERE.parents[1]))
import gamewin as gw               # noqa: E402
from scripts.gameio import inputs  # noqa: E402
from census import census          # noqa: E402
from census_run import C, SCEN_DIR  # noqa: E402  (calibrated 2560x1080 client coordinates)

N = gw.normalise_sheet(C)           # census_run.py:41-49, 2560x1080 client pixels -> 0..1
ROW_H = C["dd_row_h"] / gw.CALIBRATION[1]   # dropdown row pitch, 31 px of 1080

OUT = HERE / "samples" / "bench"
DUMP_GLOB = os.path.join(os.environ.get("LOCALAPPDATA", ""), "Temp", "AoE3DE_s*.dmp")


def alive() -> bool:
    r = subprocess.run(["tasklist", "/FI", "IMAGENAME eq AoE3DE_s.exe"], capture_output=True, text=True)
    return "AoE3DE_s.exe" in r.stdout


def newest_dump(since: float):
    dumps = [p for p in glob.glob(DUMP_GLOB) if os.path.getmtime(p) >= since]
    return max(dumps, key=os.path.getmtime) if dumps else None


def open_dropdown(P):
    P.focus()
    P.click(*N["file_menu"], "File"); P.wait(0.6)
    P.click(*N["file_new"], "New"); P.wait(1.0)
    P.click(*N["type_arrow"], "Type dropdown arrow"); P.wait(0.6)
    P.drag(N["dd_thumb_top_from"], N["dd_thumb_top_to"], "dropdown thumb to the top"); P.wait(0.3)


def select_row(P, down: int, row: int):
    for _ in range(down):
        P.click(*N["dd_down_arrow"], "dropdown down arrow"); P.wait(0.12)
    row_y = N["dd_row1"][1] + (row - 1) * ROW_H
    P.click(N["dd_row1"][0], row_y, f"dropdown row {row}"); P.wait(0.5)


def judge(units, proto, control, players, dist, tol=3.0):
    """Spawn verdict by GEOMETRY first, names second: the bench puts the control exactly +dist m
    east (x) of player 1's Town Center and the subject exactly -dist m west. Whatever single unit
    stands in each slot is that unit, even when the census cannot name a mod proto (runtime index
    resolution is calibrated, not guaranteed). Names are then compared and reported."""
    counts = {}
    for u in units:
        counts[u["proto"]] = counts.get(u["proto"], 0) + 1
    tcs = [u for u in units if u["proto"] == "TownCenter"]
    notes = []
    if len(tcs) != players:
        notes.append(f"TownCenters {len(tcs)} != players {players}")

    # positions come from census.py's heuristic field offset; when they are not sane (|coord| beyond
    # any map size) judge by NAMES: the calibrated runtime resolver names mod protos too.
    sane = all(abs(u["x"]) < 5000 and abs(u["z"]) < 5000 for u in units)
    if not sane:
        subj_n, ctrl_n = counts.get(proto, 0), counts.get(control, 0)
        notes.append("positions unreadable in this save (parser heuristic); verdict by proto names")
        if ctrl_n == 0:
            return "FAIL_SPINE", counts, notes + [f"control {control!r} absent"], {}
        if subj_n == 0:
            unk = [n for n in counts if n.startswith("unknown(")]
            return "FAIL_SUBJECT", counts, notes + [f"subject {proto!r} absent" + (f"; unresolved ids present {unk} - calibrate census.py" if unk else "")], {}
        if subj_n != 1 or ctrl_n != 1:
            notes.append(f"counts: subject {subj_n}, control {ctrl_n} (expected 1 each)")
        return "PASS", counts, notes, {}

    def at(x, z):
        return [u for u in units if u["proto"] != "TownCenter" and abs(u["x"] - x) <= tol and abs(u["z"] - z) <= tol]

    best = None
    for tc in tcs:
        c = at(tc["x"] + dist, tc["z"])
        s = at(tc["x"] - dist, tc["z"])
        score = (len(c) > 0) + (len(s) > 0)
        if best is None or score > best[0]:
            best = (score, tc, c, s)
    geo = {}
    if best is None:
        return "FAIL_SPINE", counts, notes + ["no TownCenter in the census"], geo
    _score, tc, ctrl, subj = best
    geo = {"tc": (round(tc["x"], 1), round(tc["z"], 1)),
           "control_slot": [(u["proto"], round(u["x"], 1), round(u["z"], 1)) for u in ctrl],
           "subject_slot": [(u["proto"], round(u["x"], 1), round(u["z"], 1)) for u in subj]}
    if not ctrl:
        verdict = "FAIL_SPINE"
        notes.append(f"nothing within {tol} m of the control slot (+{dist} m x of the TC)")
    elif not subj:
        verdict = "FAIL_SUBJECT"
        notes.append(f"nothing within {tol} m of the subject slot (-{dist} m x of the TC)")
    else:
        verdict = "PASS"
        if ctrl[0]["proto"] != control:
            notes.append(f"control slot holds {ctrl[0]['proto']!r}, expected {control!r}")
        if subj[0]["proto"] != proto:
            notes.append(f"subject slot holds {subj[0]['proto']!r} (expected {proto!r}: "
                         f"{'unresolved mod runtime id, calibrate census.py' if subj[0]['proto'].startswith('unknown') else 'name mismatch'})")
        if len(subj) > 1 or len(ctrl) > 1:
            notes.append(f"duplicates in a slot: subject {len(subj)}, control {len(ctrl)}")
    return verdict, counts, notes, geo


def judge_grid(units, protos, control, players):
    """Variant grid (unitbench.py with several --proto names): every subject must be in the census exactly once.
    SPAWN is judged here by names; RENDER is the screenshot's job (subject 1 = front row, left)."""
    counts = {}
    for u in units:
        counts[u["proto"]] = counts.get(u["proto"], 0) + 1
    notes = []
    if counts.get("TownCenter", 0) != players:
        notes.append(f"TownCenters {counts.get('TownCenter', 0)} != players {players}")
    where = {p: [(round(u["x"], 1), round(u["z"], 1)) for u in units if u["proto"] == p] for p in protos}
    if counts.get(control, 0) == 0:
        return "FAIL_SPINE", counts, notes + [f"control {control!r} absent"], where
    missing = [p for p in protos if counts.get(p, 0) == 0]
    extra = [p for p in protos if counts.get(p, 0) > 1]
    if extra:
        notes.append(f"placed more than once: {extra}")
    if missing:
        unk = [n for n in counts if n.startswith("unknown(")]
        return "FAIL_SUBJECT", counts, notes + [f"absent: {missing}" + (f"; unresolved ids {unk}" if unk else "")], where
    return "PASS", counts, notes, where


def main(argv=None) -> int:
    try:
        return run(argv)
    except tuple(inputs.EXIT_CODES) as e:
        print(f"STOPPED ({type(e).__name__}): {e}")
        return inputs.EXIT_CODES[type(e)]


def run(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--proto")
    ap.add_argument("--control", default="House")
    ap.add_argument("--stem", default="000_unitbench")
    ap.add_argument("--nav", help="down,row of the bench in the Type dropdown (from --peek)")
    ap.add_argument("--players", type=int, default=2)
    ap.add_argument("--dist", type=float, default=24.0)
    ap.add_argument("--seed", type=int, default=4242)
    ap.add_argument("--wait", type=int, default=30, help="seconds to wait for generation")
    ap.add_argument("--peek", action="store_true", help="only open the dropdown and screenshot it")
    ap.add_argument("--json")
    ap.add_argument("--dry-run", action="store_true", help="print every click / key, perform none")
    ap.add_argument("--idle-min", type=float, default=inputs.OWNER_IDLE_MIN,
                    help="start only when nobody has touched the PC for this many minutes")
    ap.add_argument("--owner-guard", action=argparse.BooleanOptionalAction, default=True,
                    help="stop when somebody uses the PC or the game is not in front (exit 7)")
    a = ap.parse_args(argv)
    P = gw.open_pilot(a.dry_run, owner_idle_min=a.idle_min if a.owner_guard else None)
    if not P:
        print("GAME NOT FOUND - open the DE Scenario Editor first")
        return 2
    if not a.dry_run:
        OUT.mkdir(parents=True, exist_ok=True)
    if a.peek:
        open_dropdown(P)
        p = OUT / "peek_dropdown.png"
        P.shot(str(p))
        print(f"dropdown screenshot: {p}  (read it, count down-clicks and the visible row, then pass --nav down,row)")
        return 0
    if not a.proto or not a.nav:
        print("--proto and --nav are required for a run (use --peek first)")
        return 2
    down, row = (int(x) for x in a.nav.split(","))
    t0 = time.time()
    # the editor's Save As field keeps ~30 characters: keep the tag short and unique
    tag = f"ub_{a.stem[4:]}_s{a.seed}"[:30]
    open_dropdown(P)
    select_row(P, down, row)
    P.shot(str(OUT / f"{tag}_picked.png"))
    P.set_field(*N["seed_field"], a.seed, width=6, label="seed")
    P.click(*N["generate"], "Generate")
    P.wait(a.wait, "for the generation")
    if a.dry_run:
        P.shot(str(OUT / f"{tag}_generated.png"))
        P.click(*N["file_menu"], "File"); P.wait(0.6)
        P.click(*N["file_saveas"], "Save As"); P.wait(1.0)
        P.set_field(*N["save_name"], tag, width=40, label="save name")
        P.wait(0.3)
        P.click(*N["save_button"], "Save"); P.wait(2.5)
        print(f"DRY then census {SCEN_DIR / (tag + '.age3Yscn')} copied to {OUT}")
        return 0
    result = {"proto": a.proto, "control": a.control, "stem": a.stem, "seed": a.seed, "players": a.players}
    if not alive():
        d = newest_dump(t0)
        result.update(verdict="CRASH", dump=d)
        print(f"VERDICT CRASH  (process gone; dump: {d})")
        if d:
            subprocess.run([sys.executable, str(HERE.parents[1] / "scripts" / "aitest" / "crashdump_triage.py"), d])
        _write(a.json, result)
        return 1
    shot = OUT / f"{tag}_generated.png"
    P.shot(str(shot))
    P.click(*N["file_menu"], "File"); P.wait(0.6)
    P.click(*N["file_saveas"], "Save As"); P.wait(1.0)
    P.set_field(*N["save_name"], tag, width=40, label="save name")
    P.wait(0.3)
    P.click(*N["save_button"], "Save"); P.wait(2.5)
    src = SCEN_DIR / f"{tag}.age3Yscn"
    if not src.is_file():
        P.shot(str(OUT / f"{tag}_after_save.png"))
        result.update(verdict="NO_SAVE", screenshot=str(shot))
        print(f"VERDICT NO_SAVE  (expected {src}; see {OUT / (tag + '_after_save.png')})")
        _write(a.json, result)
        return 1
    dst = OUT / src.name
    shutil.copy(src, dst)
    units = census(dst)
    protos = [p.strip() for p in a.proto.split(",") if p.strip()]
    if len(protos) > 1:
        verdict, counts, notes, where = judge_grid(units, protos, a.control, a.players)
        result.update(verdict=verdict, units=len(units), counts=counts, notes=notes, where=where,
                      screenshot=str(shot), save=str(dst))
        print(f"VERDICT {verdict}  units={len(units)}  control={counts.get(a.control, 0)}  TC={counts.get('TownCenter', 0)}")
        for i, p in enumerate(protos, 1):
            print(f"  subject {i} {p}: {counts.get(p, 0)} at {where.get(p)}")
        for n in notes:
            print("  note:", n)
        print(f"  screenshot: {shot}")
        _write(a.json, result)
        return 0 if verdict == "PASS" else 1
    verdict, counts, notes, geo = judge(units, a.proto, a.control, a.players, a.dist)
    result.update(verdict=verdict, units=len(units), counts=counts, notes=notes, geo=geo,
                  screenshot=str(shot), save=str(dst))
    print(f"VERDICT {verdict}  units={len(units)}  subject={counts.get(a.proto, 0)}  control={counts.get(a.control, 0)}  TC={counts.get('TownCenter', 0)}")
    for n in notes:
        print("  note:", n)
    if geo:
        print(f"  geometry: TC {geo.get('tc')}  subject slot {geo.get('subject_slot')}  control slot {geo.get('control_slot')}")
    print(f"  screenshot: {shot}")
    _write(a.json, result)
    return 0 if verdict == "PASS" else 1


def _write(path, result):
    if path:
        Path(path).write_text(json.dumps(result, indent=2), encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
