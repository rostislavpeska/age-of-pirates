"""The settings page and the tools say the same; the tools compile and keep their safety checks. No game files needed."""
import ast
import re
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
SCRIPTS = {p.name: p.read_text(encoding='utf-8') for p in (SKILL / 'scripts').glob('*.py')}
CONFIG = (SKILL / 'references/config.md').read_text(encoding='utf-8')
TEXT = (SKILL / 'SKILL.md').read_text(encoding='utf-8')


def test_scripts_compile_and_are_all_in_the_skill():
    for name, text in SCRIPTS.items():
        ast.parse(text)
        assert name in TEXT, name


def test_every_setting_read_by_a_tool_is_explained():
    keys = set()
    for text in SCRIPTS.values():
        for owner in (r'cfg', r'CFG', r'dm', r"cfg\['animfile'\]", r"CFG\['damaged'\]", r"CFG\['donor'\]", r"cfg\['pages'\]\[m\]"):
            keys |= set(re.findall(owner + r"""(?:\[|\.get\()['"]([a-z][a-z_]*)['"]""", text))
    assert {'scale', 'pages', 'two_sided', 'inside', 'shared'} <= keys
    explained = set(re.findall(r'[`.]([a-z][a-z_]*)`', CONFIG)) | set(re.findall(r'`([a-z][a-z_]*)\.', CONFIG))
    assert keys - explained == set()


def test_guards_stay():
    assert 'spelt[b.lower()]' in SCRIPTS['ship_install.py']                 # bone names as the donor spells them
    assert "'shared' in page" in SCRIPTS['ship_textures.py']                 # a page of the mod is never written again
    assert not re.search(r'korean|panok|sahu|turtle', ''.join(SCRIPTS.values()), re.I)      # no ship-specific code


def test_links_resolve():
    for link in re.findall(r'\]\(([^)#]+)\)', TEXT + CONFIG):
        assert (SKILL / link).exists() or (SKILL / 'references' / link).exists(), link
