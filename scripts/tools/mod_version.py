"""Which version of the mods does the RUNNING game hold? Read-only: never starts, stops or touches the game or a mod.

The game reads the mods when it starts. A version installed later is on the disk but not in the game until a restart.
This command compares the start time of the game process with the git history (reflog) of the installed folders.

    python scripts/tools/mod_version.py                                    # the game that runs now
    python scripts/tools/mod_version.py --started "2026-12-29 12:41:38"    # an earlier start of the game

Exit 0 = the game holds the installed version, 1 = restart needed, 2 = the game is not running or a folder is unreadable.

"Restart needed" is said only when a file the game reads (art data game randmaps sound) was written after the start;
a merge of tools or documents alone does not count. Limit: a picture, sound or map script that the game opens for the
first time after an install can already be the newer one; units, techs and texts are not.
"""
from __future__ import annotations

import argparse
import datetime as dt
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from gameio.win import GAME_EXE  # noqa: E402
from local_env import REPO, main_checkout  # noqa: E402

MODS = (("Age of Pirates", "age-of-pirates"), ("Koreans", "age-of-pirates-koreans"))     # folders in mods/local
GAME_DIRS = ("art", "data", "game", "randmaps", "sound")


def git(folder, *args):
    """stdout of a read-only git call; --no-optional-locks keeps `status` from rewriting the live folder's index."""
    r = subprocess.run(["git", "--no-optional-locks", "-c", "core.quotepath=off", "-C", str(folder), *args],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise RuntimeError(r.stderr.strip() or "git failed")
    return r.stdout


def game_start(exe=GAME_EXE):
    """Start time of the game process (seconds since 1970), or None when it does not run."""
    query = ("Get-CimInstance Win32_Process -Filter \"Name='%s'\" | ForEach-Object "
             "{ ([DateTimeOffset]$_.CreationDate).ToUnixTimeMilliseconds() }" % exe)
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", query], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError("cannot read the process list: " + r.stderr.strip())
    times = [int(x) / 1000 for x in r.stdout.split()]
    return max(times) if times else None


def history(folder):
    """Every version this folder has held, newest first: (installed at, commit, title)."""
    out = git(folder, "log", "-g", "--date=unix", "--format=%gd%x1f%H%x1f%s", "HEAD")
    rows = [line.split("\x1f") for line in out.splitlines()]
    return [(int(when[when.index("{") + 1:-1]), commit, title) for when, commit, title in rows]


def written_after(folder, start, commit):
    """Game files that differ from `commit` (installed or edited since) and were written, or removed, after `start`."""
    names = git(folder, "diff", "--name-only", "-z", "--no-renames", commit, "--", *GAME_DIRS).split("\0")
    names += git(folder, "ls-files", "-z", "--others", "--exclude-standard", "--", *GAME_DIRS).split("\0")
    paths = [Path(folder, n) for n in names if n]
    return [p for p in paths if not p.exists() or p.stat().st_mtime > start]


def look(folder, start=None):
    """The version the game holds (None = older than the history), the installed one, and the files it has not read."""
    rows = history(folder)
    if start is None:
        return {"held": rows[0], "installed": rows[0], "late": []}
    held = next((r for r in rows if r[0] <= start), None)
    return {"held": held, "installed": rows[0], "late": written_after(folder, start, held[1]) if held else []}


def clock(t):
    d = dt.datetime.fromtimestamp(t)
    return "%d %s" % (d.day, d.strftime("%b %H:%M"))


def line(row):
    return "%s  %s  (installed %s)" % (row[1][:7], row[2], clock(row[0]))


def report(name, r):
    held, new, late = r["held"], r["installed"], r["late"]
    if held is None:
        return ["%s: unknown - the folder's history begins after the game started" % name]
    out = ["%s: %s" % (name, line(held))]
    if late and new[1] != held[1]:
        out += ["  newer version installed after the game started: restart needed", "  on the disk now: " + line(new)]
    elif late:
        out.append("  %d file(s) changed after the game started, not in any version: restart needed" % len(late))
    elif new[1] != held[1]:
        out.append("  %s was installed later and changes nothing for the running game: no restart needed" % new[1][:7])
    return out


def main(argv=None, mods_dir=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--started", type=dt.datetime.fromisoformat, metavar="TIME",
                    help='ask about a game started at this local time, e.g. "2026-12-29 12:41:38"')
    a = ap.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(errors="replace")            # a title may hold characters the console cannot print
    try:
        start = a.started.timestamp() if a.started else game_start()
    except (OSError, RuntimeError) as e:
        print("Could not look for the game: %s" % e)
        return 2
    if start is None:
        print("The game is not running. The next start will load:")
    else:
        print("The game started %s and holds:" % clock(start))
    code = 2 if start is None else 0
    mods_dir = Path(mods_dir or Path(main_checkout() or REPO).parent)      # a worktree asks about the installed folder
    for name, folder in MODS:
        try:
            r = look(mods_dir / folder, start)
        except (OSError, RuntimeError) as e:
            print("%s: not readable - %s" % (name, e))
            code = 2
            continue
        print(*report(name, r), sep="\n")
        if r["held"] is None:
            code = 2
        elif r["late"] and code == 0:
            code = 1
    return code


if __name__ == "__main__":
    sys.exit(main())
