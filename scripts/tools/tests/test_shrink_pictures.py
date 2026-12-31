"""Protect the stored RGB used for player colour."""
import io
import subprocess
import sys
from pathlib import Path

import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts/tools"))
import shrink_pictures as shrink  # noqa: E402

# Transparent indexed images already present at 27abdef8.
EXISTING = {
    "data/wpfg/resources/art/units/natives/christmass_content/candy_howitzer.png",
    "data/wpfg/resources/images/mods/lny2022/lny22_deco_flag.png",
    "data/wpfg/resources/images/mods/lny2022/lny22_deco_flags2.png",
}


@pytest.mark.parametrize("alpha", [0, 1, 254])
def test_one_translucent_pixel_refused(monkeypatch, alpha):
    image = Image.new("RGBA", (16, 16), "white")
    image.putpixel((15, 15), (201, 188, 155, alpha))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    monkeypatch.setattr(Path, "read_bytes", lambda self: buffer.getvalue())
    monkeypatch.setattr(Path, "open", lambda *args: pytest.fail("unexpected write"))
    result = shrink.process("icon.png", set(), set(), None, write=True)
    assert result["reason"] == "player colour"
    assert shrink.exclusion("random_map/test.png", image, set(), set()) is None


def test_rgb_transparency_key():
    image = Image.new("RGB", (1, 1), (10, 20, 30))
    image.info["transparency"] = (10, 20, 30)
    assert shrink.exclusion("icon.png", image, set(), set()) == "player colour"


def test_no_new_transparent_palettes():
    paths = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    violations = []
    for path in paths:
        if not path.lower().endswith(".png") or "random_map" in Path(path.lower()).parts or path in EXISTING:
            continue
        with Image.open(ROOT / path) as image:
            if image.mode in ("P", "PA") and image.convert("RGBA").getextrema()[3][0] < 255:
                violations.append(path)
    assert not violations

def test_alpha_limits_and_endpoints():
    source = shrink.np.full((1, 3, 4), 128, dtype="uint8")
    source[0, :, 3] = [0, 100, 255]
    for alphas in ([1, 100, 255], [0, 100, 254], [0, 109, 255]):
        candidate = source.copy()
        candidate[0, :, 3] = alphas
        assert shrink.metrics(source, candidate)["failure"] == "alpha"
    candidate[0, :, 3] = [0, 108, 255]
    assert "failure" not in shrink.metrics(source, candidate)


def test_partial_edge_block_and_hidden_colours():
    source = shrink.np.full((17, 17, 4), 255, dtype="uint8")
    source[0, 0, 3] = 0
    candidate = source.copy()
    candidate[0, 0, :3] = 0
    candidate[16, 16, 0] = 252
    assert shrink.metrics(source, candidate)["block"] == 3
    candidate[16, 16, 0] = 251
    assert shrink.metrics(source, candidate)["failure"] == "block"


def test_all_candidates_preserve_endpoints_and_soft_edges():
    np = shrink.np
    a = np.random.default_rng(42).integers(0, 256, (32, 256, 4), dtype=np.uint8)
    a[:, :, 3] = np.arange(256)
    methods = set()
    for name, blob in shrink.candidates(a, "maps", None):
        methods.add(name.split("-")[0])
        b = np.asarray(Image.open(io.BytesIO(blob)).convert("RGBA"))
        assert a.shape == b.shape
        assert (b[:, 0, 3] == 0).all() and (b[:, -1, 3] == 255).all()
        delta = np.abs(a[:, 1:-1, 3].astype(int) - b[:, 1:-1, 3])
        assert delta.max() <= 20 and (delta > 8).sum()*100 <= delta.size
        if name == "lossless":
            assert np.array_equal(a[:, 1:], b[:, 1:])
            assert np.array_equal(b[:, 0, :3], a[:, 1, :3])
    assert methods == {"split", "round", "lossless"}


def test_no_palette_for_icons_with_transparency():
    a = shrink.np.full((16, 16, 4), 255, dtype="uint8")
    a[0, 0, 3] = 0
    # object() is no encoder: asking it for a palette would raise
    assert "palette-256" not in [name for name, _ in shrink.candidates(a, "icons", object())]


def test_ship_portraits_never_get_dots():
    np = shrink.np
    assert shrink.kind("data/wpfg/resources/art/units/naval/spc/prau_portrait.png", (512, 512)) == "ships"
    assert shrink.kind("data/wpfg/resources/art/units/naval/spc/prau_icon.png", (64, 64)) == "icons"
    assert shrink.kind("data/wpfg/resources/art/units/natives/wyatt.png", (512, 512)) == "icons"
    a = np.full((256, 64, 4), 255, dtype="uint8")
    a[:, :, :3] = np.arange(256)[:, None, None]
    # object() is no encoder: asking it for a palette would raise
    (name, blob), = shrink.candidates(a, "ships", object())
    b = np.asarray(Image.open(io.BytesIO(blob)).convert("RGBA"))
    assert name == "smooth-4" and np.abs(a.astype(int) - b).max() == 2
    assert (b == b[:, :1]).all(), "a flat line of water got a pattern"
    assert (b[0] == a[0]).all() and (b[255] == a[255]).all()
    assert "failure" not in shrink.metrics(a, b, "ships")


def test_no_ship_portrait_in_the_repository_has_dots():
    """The dotted settings leave only multiples of 8 or of 5 (and white) in a picture."""
    np, seen = shrink.np, 0
    for path in subprocess.check_output(["git", "ls-files", "-z", "data/wpfg"], cwd=ROOT).decode().split("\0"):
        if not path.lower().endswith(".png"):
            continue
        with Image.open(ROOT / path) as image:
            if shrink.kind(path, image.size) != "ships" or image.mode not in ("RGB", "RGBA"):
                continue
            v = np.asarray(image.convert("RGBA"))
        seen += 1
        v = v[v[..., 3] == 255][:, :3]          # under the player colour the grey is not a picture
        v = v[v < 255]
        assert (v % 8).any() and (v % 5).any(), path
    assert seen >= 18


def test_soft_percentile_uses_only_soft_pixels():
    a = shrink.np.full((10, 100, 4), 255, dtype="uint8")
    a[0,:,3] = 100
    b = a.copy()
    b[0,0,3] = 120
    assert "failure" not in shrink.metrics(a, b, "maps")
    b[0,1,3] = 109
    assert shrink.metrics(a, b, "maps")["failure"] == "alpha"
    b[0,:2,3] = [121, 100]
    assert shrink.metrics(a, b, "maps")["failure"] == "alpha"


def test_whole_repository_refuses_transparent_non_maps():
    paths = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    for path in paths:
        if path.lower().endswith(".png") and "random_map" not in Path(path.lower()).parts:
            with Image.open(ROOT / path) as image:
                if image.convert("RGBA").getextrema()[3][0] < 255:
                    assert shrink.exclusion(path, image, set(), set()), path
