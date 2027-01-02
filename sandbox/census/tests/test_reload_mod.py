"""Replay the Priority 1 reload contract without a desktop or game process."""
import sys
from pathlib import Path

import pytest
from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import reload_mod as rm

ON = {"local/test": (1, True), "local/other": (2, False)}
OFF = {**ON, "local/test": (1, False)}


def panel(enabled, width=2560):
    frame = Image.new("RGB", (width, 1080), (35, 32, 27))
    draw = ImageDraw.Draw(frame)
    x = width // 2 - 858
    for y in (260, 300):
        draw.ellipse((x-12, y-12, x+12, y+12), outline=(230, 180, 90), width=2)
    if enabled:
        draw.ellipse((x-7, 253, x+7, 267), fill=(91, 250, 252))
    draw.rectangle((x+60, 252, x+160, 267), fill="white")
    return frame


@pytest.mark.parametrize("width", [1920, 2560])
def test_two_confirmed_transitions(width):
    clicks = []
    def observe(label, expected):
        enabled = clicks[-1] if clicks else True
        rm.verify_state(panel(enabled, width), panel(True, width), ON, ON if enabled else OFF, expected)
    rm.cycle(observe, clicks.append)
    assert clicks == [False, True]


@pytest.mark.parametrize("visible,saved", [(True, ON), (False, ON), (True, OFF)])
def test_missed_off_never_clicks_again(visible, saved):
    clicks = []
    def observe(label, expected):
        if clicks:
            rm.verify_state(panel(visible), panel(True), ON, saved, expected)
    with pytest.raises(ValueError):
        rm.cycle(observe, clicks.append)
    assert clicks == [False]


def test_missed_on_stops():
    clicks = []
    def observe(label, expected):
        if clicks:
            rm.verify_state(panel(False), panel(True), ON, OFF, expected)
    with pytest.raises(ValueError):
        rm.cycle(observe, clicks.append)
    assert clicks == [False, True]


def test_other_mod_or_wrong_panel():
    with pytest.raises(ValueError):
        rm.verify_state(panel(False), panel(True), ON, {**OFF, "local/other": (2, True)}, False)
    wrong = panel(True)
    ImageDraw.Draw(wrong).rectangle((490, 250, 555, 268), fill="black")
    with pytest.raises(ValueError):
        rm.checked(wrong, panel(True))
    with pytest.raises(ValueError):
        rm.checked(Image.new("RGB", (2560, 1080)), panel(True))


def test_latest_crc_requires_correct_enabled_mod():
    record = 'Data CRC version set to 123\nEnabled Mods:\n 1 "test" Crc: 100\n'
    assert rm.log_delta(record, "test") == "123"
    assert rm.log_delta(record, "wrong") is None
    assert rm.log_delta(record.replace('1 "', '11 "'), "test") is None
    assert rm.log_delta(record + "Data CRC version set to 999", "test") is None
    assert rm.log_delta("Mod CRC version set to 111", "test") is None


def test_missing_or_mismatched_twin(tmp_path):
    (tmp_path / "data").mkdir()
    src = tmp_path / "data/techtreemods.xml"
    src.write_text("<root/>")
    with pytest.raises(FileNotFoundError):
        rm.builds(tmp_path)
    import xmbc
    src.with_suffix(".xml.xmb").write_bytes(xmbc.wrap_alz4(xmbc.compile_xml(src)[0]))
    assert len(rm.builds(tmp_path)) == 2
    src.write_text("<root><changed/></root>")
    with pytest.raises(ValueError, match="Stale"):
        rm.builds(tmp_path)
