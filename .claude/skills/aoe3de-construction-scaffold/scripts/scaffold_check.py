#!/usr/bin/env python3
"""Read the building-site chain of an AoE3 DE building animfile and judge its scaffold.

    python .claude/skills/aoe3de-construction-scaffold/scripts/scaffold_check.py --art MOD/art buildings/korean_house/korean_house.xml
    python .claude/skills/aoe3de-construction-scaffold/scripts/scaffold_check.py --game buildings/asian_civs/bansho/bansho.xml

Paths are relative to the art root. --only REGEX keeps chains whose place in the file or models match. Reads files, writes
nothing but a cache of game models in the temp folder. Exit 1 when a chain has a FAIL.

Audit record 2026-12-27-claude-opus-5.6-scaffold-01. Looked at before writing: bartool.py (reads the archives), gr2_lint.py
(reads models), attachment_check.py (bones of attachments), state_frame_check.py (frame of the states), xmlcheck.py (does a
named file exist). None of them reads the chain stage -> body, attachment, ground, or measures a scaffold against the walls.
"""
import argparse
import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np

sys.dont_write_bytecode = True
REPO = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(REPO / '.claude/skills/aoe3de-bar-archives/scripts'), str(REPO / 'scripts/havok')]

# bamboo ring of asi_<size>_stage2, X x Z in metres, without the loose piles (measured 27 December 2026)
RING = {'2x2': (6.5, 6.6), '3x3': (8.6, 8.6), '4x4': (10.9, 10.5), '5x5': (12.7, 12.6), '5x7': (17.1, 12.6), '7x7': (16.7, 16.8)}
FREE = .65                          # least free space on each side, middle of both sides
BAND = (.3, 3.6)                    # the height at which walls and bamboo stand beside each other
SCAFFOLD = re.compile(r'\\constructions?\\(?:asi_|nat_)?(\d+x\d+|dock)[a-z_]*?_(stage\d|frame)$')
BAMBOO_PAGE = 'asian_scaffolding'


def norm(path):
    return (path or '').strip().replace('/', '\\').lower()


def child_text(node, tag):
    c = node.find(tag)
    return None if c is None else (c.text or '').strip()


# ------------------------------------------------------------------------------------------------ the chain in the XML
def models_of(node):
    """models named directly in a component or stage, also behind a logic, never those of a nested component"""
    out = []
    for c in node:
        if c.tag == 'assetreference' and c.get('type') == 'GrannyModel':
            out.append(norm(child_text(c, 'file')))
        elif c.tag == 'logic':
            for k in c:
                out += models_of(k)
    return out


def ground_of(node):
    return [(norm(child_text(d, 'texture')), child_text(d, 'width'), child_text(d, 'height')) for d in node.iter('decal') if child_text(d, 'texture')]


def read_stage(sub):
    """one submodel -> body models, attached models, ground, and what is wrong with the attaching"""
    inside = {id(x) for a in sub.iter('attachment') for x in a.iter()}
    known = {}
    for a in sub.iter('attachment'):
        known[(a.text or '').strip().lower()] = [m for c in a.iter('component') for m in models_of(c)]
    body, ground, attached, wrong = [], [], [], []
    for c in sub.iter('component'):
        if id(c) not in inside:
            body += models_of(c)
            ground += ground_of(c)
    used = set()
    for a in sub.iter('attach'):
        name = (a.get('a') or '').lower()
        if id(a) in inside:
            continue
        used.add(name)
        if name not in known:
            wrong.append(f'attaches "{a.get("a")}", which is not defined')
        attached += known.get(name, [])
    wrong += [f'attachment "{n}" is defined and never attached' for n in known if n not in used]
    return dict(body=body, attached=attached, ground=ground, wrong=wrong)


def chains(root):
    """every BuildingCompletion of an animfile -> [(place in the file, [(step, stage), ...])]"""
    subs = {}
    for s in root.iter('submodel'):
        subs.setdefault((s.text or '').strip().lower(), s)
    parent = {c: p for p in root.iter() for c in p}
    out = []
    for logic in root.iter('logic'):
        if (logic.get('type') or '').lower() != 'buildingcompletion':
            continue
        place, e = [], logic
        while e in parent:
            if parent[e].tag == 'logic':
                place.append(e.tag)
            e = parent[e]
        steps = []
        for k in logic:
            stage = dict(body=models_of(k), attached=[], ground=[], wrong=[])
            for ref in (c.get('ref') or '' for c in k.iter('submodelref')):
                sub = subs.get(ref.strip().lower())
                if sub is None:
                    stage['wrong'].append(f'names the submodel "{ref}", which does not exist')
                    continue
                for key, value in read_stage(sub).items():
                    stage[key] += value
            steps.append((k.tag, stage))
        out.append((' > '.join(reversed(place)) or 'whole file', steps))
    return out


def scaffolds(stage):
    """-> {(size, part)} of the shared scaffold models of a stage"""
    return {m.groups() for m in map(SCAFFOLD.search, stage['body'] + stage['attached']) if m}


def own_models(stage):
    return [m for m in stage['body'] + stage['attached'] if not SCAFFOLD.search(m) and not m.startswith(('effects', 'units')) and not m.endswith('\\paddy_con')]


def judge_chain(steps, exists=lambda model: True):
    """what the XML alone tells -> [(FAIL | LOOK, text)]"""
    out, sizes = [], {}
    building = steps[:-1]                               # the last step is the finished building
    for step, stage in building:
        out += [('FAIL', f'{step} {w}') for w in stage['wrong']]
        out += [('FAIL', f'{step}: no model {m}') for m in stage['body'] + stage['attached'] if not exists(m)]
        found = scaffolds(stage)
        if any(part != 'frame' for _, part in found):
            sizes[step] = sorted(size for size, part in found if part != 'frame')[0]
        if len(building) == 3 and step == building[-1][0]:
            if any(part == 'frame' for _, part in found):
                out.append(('LOOK', f'{step}: the shared timber frame stands inside our own model; no game building does this'))
            if own_models(stage) and not found:
                out.append(('LOOK', f'{step}: our own model stands there without any scaffold'))
            if not own_models(stage):
                out.append(('LOOK', f'{step}: no construction model of our own'))
    if len(set(sizes.values())) > 1:
        out.append(('LOOK', 'the fence changes its size: ' + ', '.join(f'{k} {v}' for k, v in sizes.items())))
    bare = [step for step, stage in building if not stage['ground']]
    if bare and len(bare) < len(building):
        out.append(('LOOK', f'no ground picture at {", ".join(bare)}: the bare map shows for that part of the work'))
    return out


# ------------------------------------------------------------------------------------------------ the size against the walls
def fitting_size(walls, wonder=False):
    """smallest ring that leaves FREE on every side; ordinary buildings of the game never exceed 4x4"""
    sizes = ['2x2', '3x3', '4x4'] + (['5x5', '5x7', '7x7'] if wonder else [])
    for s in sizes:
        if all((r - w) / 2 >= FREE for r, w in zip(RING[s], walls)):
            return s
    return sizes[-1]


class Models:
    """models of the given art folders in order, then of the game's archives"""

    def __init__(self, art=()):
        self.art, self.index, self.cache = art, None, Path(tempfile.gettempdir()) / 'aoe3de-scaffold-check'

    def entry(self, path):
        import bartool
        if self.index is None:
            self.index = {e.path.replace('\\', '/').lower(): e for e in (lambda i: i.values() if isinstance(i, dict) else i)(bartool.build_index(bartool.find_game_dir()))}
        return self.index.get('art/' + path.replace('\\', '/').lower())

    def in_mod(self, name):
        return next((f for f in (a / name.replace('\\', '/') for a in self.art) if f.is_file()), None)

    def file(self, model):
        f = self.in_mod(model + '.gr2')
        if f:
            return f
        e = self.entry(model + '.gr2')
        if e is None:
            return None
        import bartool
        self.cache.mkdir(exist_ok=True)
        f = self.cache / (model.replace('\\', '__') + '.gr2')
        if not f.exists():
            f.write_bytes(bartool.read_entry(e))
        return f

    def exists(self, model):
        return bool(self.in_mod(model + '.gr2')) or self.entry(model + '.gr2') is not None

    def text(self, path):
        """an XML of the game's archives as text"""
        import bartool
        e = self.entry(path) or self.entry(path + '.xmb')
        if e is None:
            raise SystemExit(f'not in the archives: art/{path}')
        d = bartool.decode(bartool.read_entry(e), True)
        d = d[0] if isinstance(d, tuple) else d
        return d.decode('utf-8', 'replace') if isinstance(d, bytes) else d

    def triangles(self, model):
        """bound triangles with Y up, and the material of each; None when the file is compressed"""
        import gr2_lint
        from gr2_read import Gr2
        f = self.file(model)
        if f is None or gr2_lint.header(f).get('compressed'):
            return None
        g = Gr2(str(f))
        lies = abs(gr2_lint.refs(g, g.root()['Models'])[0][0]['InitialPlacement'][4]) > .5      # Z up on disk, turned by the Model
        tris, names = [], []
        for m in gr2_lint.read_raw(str(f))['render']:                                            # only what the Model binds
            if not m['nv']:
                continue
            p = np.stack([m['pos'][:, 0], m['pos'][:, 2], -m['pos'][:, 1]], 1) if lies else m['pos']
            for i, first, count in m['groups']:
                if count:
                    tris.append(p[m['tris'][first:first + count]])
                    names += [(m['mats'][i] if i < len(m['mats']) else '').lower()] * count
        return (np.concatenate(tris), np.array(names)) if tris else None


def points(tris, per_m2=60, most=60000):
    """even points on the surface"""
    rng = np.random.default_rng(7)
    area = np.linalg.norm(np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]), axis=1) / 2
    n = int(min(most, max(400, area.sum() * per_m2)))
    t = tris[rng.choice(len(tris), n, p=area / area.sum())]
    u, v = rng.random((2, n))
    flip = u + v > 1
    u[flip], v[flip] = 1 - u[flip], 1 - v[flip]
    return t[:, 0] + u[:, None] * (t[:, 1] - t[:, 0]) + v[:, None] * (t[:, 2] - t[:, 0])


def outline(p):
    """-> [x low, x high, z low, z high] of the points, without single stray ones"""
    return [float(np.percentile(p[:, a], q)) for a in (0, 2) for q in (.3, 99.7)]


def measure(models, own, scaffold):
    """-> walls, free space per side, share of the bamboo inside the building; None when a file cannot be read"""
    a, b = models.triangles(own), models.triangles(scaffold)
    if a is None or b is None:
        return None
    p = points(a[0])
    low = p[(p[:, 1] > BAND[0]) & (p[:, 1] < BAND[1])]
    bamboo = b[0][b[1] == ('matc' if 'dock_' in scaffold else 'mata')]
    if len(low) < 20 or not len(bamboo):
        return None
    w, r = outline(low), outline(points(bamboo, 40))
    return dict(walls=(w[1] - w[0], w[3] - w[2]), free=(w[0] - r[0], r[1] - w[1], w[2] - r[2], r[3] - w[3]), height=float(np.percentile(p[:, 1], 99.9)))


def judge_size(size, got, wonder):
    """-> [(LOOK, text)]"""
    best = fitting_size(got['walls'], wonder)
    order = list(RING)
    if size not in RING or best == size:
        return []
    if order.index(best) > order.index(size):
        return [('LOOK', f'the walls need {best}: {size} leaves {min(got["free"]):+.1f} m at its tightest side, and the bamboo runs through them')]
    return [('LOOK', f'{best} would be enough; {size} stands {max(got["free"]):.1f} m away at its widest side')]


def carries_bamboo(models, own):
    """our own model must not contain the scaffold: its .material names the bamboo page"""
    f = models.in_mod(own + '.material')
    return bool(f and BAMBOO_PAGE in f.read_text(encoding='utf-8', errors='replace').lower())


# ------------------------------------------------------------------------------------------------ report
def short(model):
    return model.split('\\')[-1]


def report(name, root, models, only=None):
    """prints every different chain once -> number of FAIL"""
    seen, fails = {}, 0
    for place, steps in chains(root):
        if only and not re.search(only, place + ' ' + ' '.join(m for _, s in steps for m in s['body'] + s['attached']), re.I):
            continue
        seen.setdefault(repr(steps[:-1]), (steps, []))[1].append(place)
    print(f'## {name}: ' + (f'{len(seen)} different chains' if seen else 'no BuildingCompletion: the building appears finished at once'))
    for steps, places in seen.values():
        print('\n' + ' | '.join(places)[:200])
        for step, s in steps[:-1]:
            ground = ', '.join(f'{short(t)} {float(w or 0):g} x {float(h or 0):g}' for t, w, h in s['ground']) or 'none'
            print(f'  {step:5s} {" + ".join(map(short, s["body"])) or "-"}' + (f'  with  {" + ".join(map(short, s["attached"]))}' if s['attached'] else '') + f'  | ground: {ground}')
        print(f'  {steps[-1][0]:5s} finished building')
        notes = judge_chain(steps, models.exists)
        last = steps[-2][1] if len(steps) > 1 else None
        if last:
            fence = [m for m in last['body'] + last['attached'] if SCAFFOLD.search(m) and not m.endswith('_frame')]
            for own in own_models(last):
                if carries_bamboo(models, own):
                    notes.append(('FAIL', f'{short(own)} carries the bamboo itself; it comes from the XML'))
                got = measure(models, own, fence[0]) if fence else None
                if got:
                    size = SCAFFOLD.search(fence[0]).group(1)
                    print(f'  walls of {short(own)}: {got["walls"][0]:.1f} x {got["walls"][1]:.1f} m, height {got["height"]:.1f}; free to the bamboo -X {got["free"][0]:+.1f} +X {got["free"][1]:+.1f} -Z {got["free"][2]:+.1f} +Z {got["free"][3]:+.1f}')
                    notes += judge_size(size, got, 'wonders' in fence[0] or fence[0] in last['body'] or size in ('5x5', '5x7', '7x7'))
                elif fence:
                    print(f'  walls of {short(own)}: not measured (compressed file or nothing between {BAND[0]} and {BAND[1]} m)')
        for level, text in dict.fromkeys(notes):
            print(f'  {level}: {text}')
            fails += level == 'FAIL'
        if not notes:
            print('  ok')
    return fails


def main():
    a = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    a.add_argument('files', nargs='+', help='animfiles, relative to the art root')
    a.add_argument('--art', type=Path, action='append', default=[], help="art folder of a mod, repeat for an add-on; the game's archives fill in what they lack")
    a.add_argument('--game', action='store_true', help="read the animfiles from the game's archives")
    a.add_argument('--only', help='keep only chains that match this pattern')
    o = a.parse_args()
    if not o.art and not o.game:
        a.error('give --art or --game')
    models, fails = Models(o.art), 0
    for f in o.files:
        text = models.text(norm(f)) if o.game else next(a / f for a in o.art if (a / f).is_file()).read_text(encoding='utf-8-sig')
        fails += report(f, ET.fromstring(text), models, o.only)
    print(f'\nRESULT: {"FAIL" if fails else "no FAIL"}')
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
