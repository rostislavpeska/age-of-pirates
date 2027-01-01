"""scripts/tools/mod_version.py on temporary mod folders: a small git history with fixed install times. No game needed."""
from __future__ import annotations

import datetime as dt
import os
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import mod_version as V  # noqa: E402

T0 = int(dt.datetime(2026, 12, 29, 12, 0).timestamp())
HOUR = 3600


def install(folder, files, title, when):
    """One installed version: the files written and committed at `when` (git dates its reflog by the committer date)."""
    env = {**os.environ, "GIT_AUTHOR_DATE": "%d +0000" % when, "GIT_COMMITTER_DATE": "%d +0000" % when}

    def git(*a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false",
                        "-C", str(folder), *a], check=True, capture_output=True, env=env)
    if not (folder / ".git").exists():
        folder.mkdir(parents=True)
        git("init", "-q")
    for rel, text in files.items():
        p = folder / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)
        os.utime(p, (when, when))
    git("add", "-A")
    git("commit", "-q", "-m", title)


@pytest.fixture
def mods(tmp_path):
    for _, folder in V.MODS:
        install(tmp_path / folder, {"data/protomods.xml": "one"}, "First version", T0)
    return tmp_path


def run(mods, capsys, start):
    code = V.main(["--started", dt.datetime.fromtimestamp(start).isoformat()], mods_dir=mods)
    return code, capsys.readouterr().out


def test_the_installed_version_is_the_one_in_the_game(mods, capsys):
    code, out = run(mods, capsys, T0 + 60)
    assert code == 0 and "restart" not in out
    assert out.count("First version  (installed 29 Dec 12:00)") == 2


def test_a_version_installed_after_the_start_needs_a_restart(mods, capsys):
    install(mods / "age-of-pirates-koreans", {"data/protomods.xml": "two"}, "Second version", T0 + HOUR)
    code, out = run(mods, capsys, T0 + 60)
    aop, koreans = out.split("Koreans: ")
    assert code == 1 and "restart" not in aop
    assert "First version" in koreans.splitlines()[0]
    assert "newer version installed after the game started: restart needed" in koreans
    assert "Second version" in koreans.splitlines()[-1]
    assert run(mods, capsys, T0 + HOUR + 60)[0] == 0              # after the restart


def test_a_merge_of_tools_alone_needs_no_restart(mods, capsys):
    install(mods / "age-of-pirates", {"scripts/tool.py": "x"}, "A tool", T0 + HOUR)
    code, out = run(mods, capsys, T0 + 60)
    assert code == 0 and "no restart needed" in out


def test_a_version_committed_later_but_written_before_the_start_is_in_the_game(mods, capsys):
    folder = mods / "age-of-pirates"
    install(folder, {"data/protomods.xml": "two"}, "Second version", T0 + HOUR)
    os.utime(folder / "data/protomods.xml", (T0 + 30, T0 + 30))
    assert run(mods, capsys, T0 + 60)[0] == 0


@pytest.mark.parametrize("change", ["edit", "new file", "delete"])
def test_an_uncommitted_change_after_the_start_is_named(mods, capsys, change):
    folder = mods / "age-of-pirates"
    if change == "delete":
        (folder / "data/protomods.xml").unlink()
    else:
        (folder / "data" / ("protomods.xml" if change == "edit" else "new.xml")).write_text("edited by hand")   # now
    code, out = run(mods, capsys, T0 + 60)
    assert code == 1 and "1 file(s) changed after the game started, not in any version" in out


def test_a_start_before_the_history_is_unknown_not_guessed(mods, capsys):
    code, out = run(mods, capsys, T0 - HOUR)
    assert code == 2 and "unknown" in out and "First version" not in out


def test_no_game_shows_what_the_next_start_loads(mods, capsys, monkeypatch):
    monkeypatch.setattr(V, "game_start", lambda: None)
    assert V.main([], mods_dir=mods) == 2
    out = capsys.readouterr().out
    assert out.startswith("The game is not running. The next start will load:") and out.count("First version") == 2


def test_a_missing_folder_is_reported(tmp_path, capsys):
    assert V.main(["--started", "2026-12-29T12:00"], mods_dir=tmp_path) == 2
    assert capsys.readouterr().out.count("not readable") == 2


def test_the_mod_folders_are_not_written(mods, capsys):
    def state():
        return {p: (p.stat().st_mtime_ns, p.stat().st_size) for p in mods.rglob("*") if p.is_file()}
    before = state()
    run(mods, capsys, T0 + 60)
    assert state() == before


@pytest.mark.skipif(sys.platform != "win32", reason="reads the Windows process list")
def test_the_start_time_of_a_real_process():
    assert V.game_start("no-such-game.exe") is None
    started = V.game_start(Path(sys.executable).name)             # this test run is such a process
    assert started and abs(started - dt.datetime.now().timestamp()) < 24 * HOUR
