---
name: game-startup
description: "Start Age of Empires III DE for automated testing - Steam launch, intro-video skip, home-menu recognition, and the crash-relaunch policy. Triggers on \"start the game\", \"game crashed, restart\", \"renew the game\", \"launch AoE3\", \"is the game up\"."
---

# Starting the game for automated testing

## The policy first

Killing `AoE3DE_s.exe` is FORBIDDEN, always. LAUNCHING is allowed in exactly
two cases (user amendment 2026-08-25): a direct user instruction, or the
driver's explicit `--allow-restart` flag. Default automation without the
flag stops and waits for a human.

**"The game does not start" - check for a leftover process first** (2026-10-09): after quitting, `AoE3DE_s.exe`
can stay alive with no window (`MainWindowTitle` empty, CPU flat, ~0.5 GB) - the stats/profile files are already
written. Steam then treats the game as running and a new launch does nothing. It is not a data error (no new
BugSplat dump in `%LOCALAPPDATA%\Temp\AoE3DE_s*.dmp`). The owner stops it with Steam's **Stop** button; agents never
kill it. Right after that the launch starts normally (a new pid with the window title within ~10 s).

## user.cfg is not a toolbox

`<profile>\Startup\user.cfg` holds exactly two lines for the harness (`showAiEchoes`,
`generateAIEchoesOutput`). Never add `debugRandomMaps` (or any other engine debug switch) there: on the
retail build it froze every random-map generation at 20-30 % once the next restart loaded it (2026-09-18,
an evening of emergency bisecting on a map that was fine). If a generation hangs after a restart, that file
is the first thing to read.

## Manual / agent-driven startup sequence

1. **Launch**: `powershell -NoProfile -Command "Start-Process 'steam://rungameid/933110'"`
   (never the exe directly - Steam owns the session). The process appears in
   ~10-30 s; full boot to the main menu takes ~60-100 s.
2. **Skip the intro videos**: 2-3 Esc taps a couple of seconds apart while
   booting - `python scripts/aitest/probe.py key esc`. Harmless if the menu
   is already up.
3. **Recognize "up"** - two layers:
   - process: `tasklist /FI "IMAGENAME eq AoE3DE_s.exe"`
   - home menu: probe the active coordinate sheet's `home_skirmish` point
     (`python scripts/aitest/probe.py pixel <x> <y>` vs its `rgb`, tolerance
     +-30/channel). The sheet comes from `scripts/aitest/coords/` selected by
     the gitignored `whichsheet.json` - see the **ui-calibrate** skill.
   Wait pattern: background `until tasklist | grep -qi aoe3; do sleep 5; done`
   then a settle sleep, then the pixel probe.
4. **Wrong screen after boot** (Tools submenu after a mod reload, etc.):
   screenshot first (`probe.py shot`), identify, then one targeted click
   (e.g. the Back button) - never blind clicking.
5. The mod loads automatically with the profile. For compiled data changes
   follow the verified reload below. Art XML changes need a full process
   restart. AI .xs changes do not.

## Verified compiled data reload (INC-679)

Use the **installed target** for every check. A mod toggle cannot compile XML.
For an authorized live run announce screen control first. Use `gamewin.py`.

1. Rebuild changed twins and run `python sandbox/census/reload_mod.py --check --mod "<local folder name>"`.
   This decodes the installed twins for the supported data and Home City files.
   Check any additional changed files separately. Do not rely on timestamps.
2. From the main menu open Manage Mods, Installed Mods. Scroll to the top
   in priority order. Confirm the intended enabled local mod is the first
   row and Priority 1. Move the pointer off the row, capture the whole game
   client as PNG in scratch and visually verify the name before proceeding.
3. Run `python sandbox/census/reload_mod.py --mod "<local folder name>" --panel "<reviewed PNG>" --evidence "<new scratch folder>"`.
   The tool verifies the row against that image and the retail profile. It
   clicks once, confirms **OFF** in the image and saved profile, then clicks
   once, confirms **ON** in both, and exits Mods via Back. Check the saved
   return image and the fresh Data CRC / enabled mod entry in the retail log.
   The script records hashes and state evidence outside version control.
4. On any failure stop inputs and inspect the actual state. If left disabled,
   restore only the identified target with one verified click and Back.
   Resolve the cause and start a fresh verified cycle. Never infer OFF from
   an ON screenshot, perform a blind double toggle, or score a previous match.
5. Run a fresh match with a build-specific positive control independent of the
   tested behaviour. Confirm its observed result before accepting any scores.
   The checkbox, a log entry, or a compiled trigger alone cannot prove this.
   See [runtime controls](../rm-trigger-testing/SKILL.md#runtime-controls).

## Requested Scenario Editor playtest (verified 2026-10-05)

After the owner requests a game test, generate/load the test map in the editor,
then use **Scenario -> Playtest Scenario**. Choose the intended human player and
difficulty in the dialog and confirm. The first Scenario menu item is Player Data;
Playtest Scenario was the fifth item on the verified build. Read the current menu
rather than reusing screen coordinates. The engine's menu action is
`uiStartScenarioTest`; it is distinct from editor generation.

To return to the editor: **Escape -> Quit -> Yes**. This ends the playtest and
reloads the original editor scenario. Verified return to intact units on KTC-176.
To close the process normally for new art/data: from the editor use
**File -> Exit to Windows -> Yes**. No forced termination.

Playtest creates `Scenario/~testing.age3Yscn`; preserve a task-specific copy with
the fresh `Trigger/trigtemp.xs` before another generation overwrites them. A valid
compiled script proves serialization only. For automatic combat, issue no manual
attack orders and verify actual HP loss/projectiles followed by the intended
destruction states. Label any manual intervention; it invalidates automation proof.

## In the driver

`python scripts/aitest/driver.py --runs N --cap-min M [--record] [--allow-restart]`
- with `--allow-restart`: a dead game (before a run, or the GAME-CRASHED
  verdict mid-batch) is relaunched via the Steam URL, the driver waits up to
  240 s for the home probe, and the batch continues. Crash dumps (BugSplat's
  are in `%LOCALAPPDATA%\Temp\AoE3DE_s*.dmp`, LocalDumps' - if armed - in
  `Games\Age of Empires 3 DE\CrashDumps`) are read with
  `python scripts/aitest/crashdump_triage.py`.
- without it: the driver stops and reports; the human restarts.
