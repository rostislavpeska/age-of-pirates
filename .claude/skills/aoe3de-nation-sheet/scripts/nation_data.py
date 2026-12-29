"""The game's data with the mods on top of it, as the engine sees it. Nothing here knows a nation.

    data = Data([mod_with_highest_priority, next_mod, ...])      # folders that hold `data/`
    data.units['zpsomething']                                    # merged <unit> element, names in lower case
    data.techs['someshadow'], data.texts['12345'], data.tactics('house.tactics'), data.civ('Japanese')

Layers
- The original game is read straight from the archives (skill aoe3de-bar-archives); nothing is written to disk.
- `game=<folder>` reads a folder of plain XML files instead. The tests use it, so they need no game.
- Records of units, technologies, texts and buttons merge: the mod with the lowest priority first, the highest last.
- Whole files (tactics, home cities, abilities) do not merge: the first mod that has the file wins.

Merge rules
- Units: `merge_unit` of the skill aoe3de-anim-viewer (the one implementation in this repository).
- Technologies: see `merge_tech`. The rules follow what the mods in this repository rely on.
"""
import copy
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2]
for folder in ('aoe3de-bar-archives', 'aoe3de-anim-viewer'):
    if str(SKILLS / folder / 'scripts') not in sys.path:
        sys.path.append(str(SKILLS / folder / 'scripts'))
import bartool  # noqa: E402
import proto_resolve  # noqa: E402

COMMENT = re.compile(r'<!--.*?-->', re.S)


class NoGame(Exception):
    """The archives of the original game are not on this machine."""


def parse(raw):
    """XML bytes -> element; tags and attribute names in lower case, because the game does not care about case."""
    if raw[:2] in (b'\xff\xfe', b'\xfe\xff'):
        text = raw.decode('utf-16')
    else:
        text = raw.decode('utf-8-sig')
    root = ET.fromstring(re.sub(r'^\s*<\?xml[^>]*\?>', '', text))
    for e in root.iter():
        if isinstance(e.tag, str) and not e.tag.islower():
            e.tag = e.tag.lower()
        if any(not k.islower() for k in e.attrib):
            e.attrib = {k.lower(): v for k, v in e.attrib.items()}
    return root


class Archive:
    """The original game, read from its archives."""

    def __init__(self):
        try:
            folder = bartool.find_game_dir()
            self.index = bartool.build_index(folder)
        except (SystemExit, OSError) as e:
            raise NoGame(str(e) or 'the archives of the game were not found')
        if not self.index:
            raise NoGame('the archives of the game were not found')

    def read(self, path):
        for name, packed in ((path + '.xmb', True), (path, False)):
            if name in self.index:
                raw = bartool.read_entry(self.index[name])
                return bartool.decode(raw, True, 'lf')[0] if packed else raw
        return None


class Folder:
    """A mod folder, or a small stand-in for the game in a test."""

    def __init__(self, root):
        self.root = Path(root)

    def read(self, path):
        p = self.root / path
        if p.is_file():
            return p.read_bytes()
        packed = p.with_name(p.name + '.xmb')
        return bartool.decode(packed.read_bytes(), True, 'lf')[0] if packed.is_file() else None


def mode_of(e):
    return (e.get('mergemode') or '').strip().lower()


def bare(e):
    """a copy without the mergeMode attribute"""
    out = copy.deepcopy(e)
    out.attrib.pop('mergemode', None)
    return out


def same_effect(a, b):
    def key(e):
        return (sorted((k, v.lower()) for k, v in e.attrib.items() if k != 'mergemode'), (e.text or '').strip().lower(),
                [(t.get('type'), (t.text or '').strip().lower()) for t in e.findall('target')])
    return key(a) == key(b)


def merge_tech(base, mod):
    """one technology after one mod: a new name or mergeMode="replace" is taken whole, "remove" deletes it; else every
    effect is added (mergeMode="remove" takes the same effect away) and every other tag replaces the same tag."""
    mode = mode_of(mod)
    if mode == 'remove':
        return None
    if base is None or mode == 'replace':
        return bare(mod)
    out = copy.deepcopy(base)
    for child in mod:
        if child.tag == 'effects':
            if mode_of(child) == 'replace' or out.find('effects') is None:
                for old in out.findall('effects'):
                    out.remove(old)
                out.append(bare(child))
                continue
            effects = out.find('effects')
            for e in child:
                if mode_of(e) == 'remove':
                    for old in [x for x in effects if same_effect(x, e)]:
                        effects.remove(old)
                else:
                    effects.append(bare(e))
        elif child.tag == 'prereqs' and mode_of(child) != 'replace' and out.find('prereqs') is not None:
            out.find('prereqs').extend(bare(c) for c in child)       # added, like effects: a mod names only its own new condition
        elif mode_of(child) == 'remove':
            for old in [x for x in out.findall(child.tag) if (x.text or '').strip() == (child.text or '').strip()]:
                out.remove(old)
        elif mode_of(child) == 'add' or child.tag == 'flag':
            out.append(bare(child))
        else:
            for old in out.findall(child.tag):
                out.remove(old)
            out.append(bare(child))
    return out


class Data:
    def __init__(self, mods, game=None):
        self.game = Folder(game) if game else Archive()
        self.mods = [Folder(m) for m in mods]
        self.new = set()                     # names of units, technologies and commands that a mod adds
        self.units = self._merge('data/protoy.xml', 'data/protomods.xml', 'unit', lambda a, b: proto_resolve.merge_unit(a, b)[0])
        self.techs = self._merge('data/techtreey.xml', 'data/techtreemods.xml', 'tech', merge_tech)
        self.commands = self._merge('data/protounitcommands.xml', 'data/protounitcommandmods.xml', 'protounitcommand', merge_tech)
        self.texts = {}
        for source, path in [(self.game, 'data/strings/english/stringtabley.xml')] + [(m, 'data/strings/english/stringmods.xml') for m in self.mods[::-1]]:
            root = self._xml(source, path)
            for s in (root.iter('string') if root is not None else ()):
                self.texts[s.get('_locid')] = s.text or ''
        self.civs = {}
        for source, path in [(self.game, 'data/civs.xml')] + [(m, 'data/civmods.xml') for m in self.mods[::-1]]:
            root = self._xml(source, path)
            for c in (root.findall('civ') if root is not None else ()):
                name = (c.findtext('name') or '').strip().lower()
                self.civs[name] = merge_tech(self.civs.get(name), c)
        self.politicians = {}                # age-up technology -> its attributes, among them the wonder that belongs to it
        for source, path in [(self.game, 'data/politiciandata.xml')] + [(m, 'data/politicianmods.xml') for m in self.mods[::-1]]:
            root = self._xml(source, path)
            for p in (root if root is not None else ()):
                if isinstance(p.tag, str):
                    self.politicians.setdefault(p.tag, {}).update(p.attrib)
        self._files, self._types = {}, {}

    @staticmethod
    def _xml(source, path):
        raw = source.read(path)
        return parse(raw) if raw is not None else None

    def _merge(self, original, change, tag, merge):
        out = {}
        for source, path in [(self.game, original)] + [(m, change) for m in self.mods[::-1]]:
            root = self._xml(source, path)
            for e in (root.iter(tag) if root is not None else ()):
                name = (e.get('name') or e.findtext('name') or '').strip().lower()
                if not name:
                    continue
                if source is self.game:
                    out.setdefault(name, e)
                    continue
                if name not in out:
                    self.new.add(name)
                e = merge(out.get(name), e)
                if e is None:
                    out.pop(name, None)
                else:
                    out[name] = e
        return out

    def file(self, path):
        """a whole file: the first mod that has it, else the game's own, else None"""
        path = path.lower().replace('\\', '/')
        if path not in self._files:
            self._files[path] = next((x for x in (self._xml(s, path) for s in self.mods + [self.game]) if x is not None), None)
        return self._files[path]

    def tactics(self, name):
        return self.file('data/tactics/' + name.strip().lower()) if name else None

    def text(self, number):
        return clean(self.texts.get(str(number or '').strip(), ''))

    def types(self, unit):
        """the unit's types in lower case"""
        name = (unit or '').lower()
        if name not in self._types:
            u = self.units.get(name)
            self._types[name] = {(t.text or '').strip().lower() for t in u.findall('unittype')} if u is not None else set()
        return self._types[name]


def clean(text):
    """a text of the game without its colour and icon tags, on one line"""
    text = re.sub(r'<[^>]*>', '', text or '')
    return re.sub(r'\s+', ' ', text.replace('\\n', ' ')).strip()


def number(value, default=None):
    try:
        return float(value)
    except (TypeError, ValueError):
        return default
