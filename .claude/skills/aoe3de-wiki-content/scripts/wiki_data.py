#!/usr/bin/env python3
"""Everything a website can say about a mod, worked out from the files and tied together. It knows no website and no nation.

    python wiki_data.py --mod <folder> [--mod <folder> ...] [--nation CIV ...] --out facts.json
    python wiki_data.py --mod <folder> --check facts.json        # 1 when the files say something else by now
    python wiki_data.py --mod <folder> --show unit:zpsomething   # one thing with everything that points to it
    ... --hand by_hand.json                                      # what a person decided or wrote, by id

The file holds `things`, `links` and `problems`; SKILL.md explains every field and the file with the hand-written part. A thing says how much room it deserves:
`page` (a player meets it and the mod made it), `line` (it stands on the page of its `owner`), `name` (it is from the original game).
"""
import argparse
import collections
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SKILLS = HERE.parents[1]
sys.path[:0] = [str(HERE), str(SKILLS / 'aoe3de-nation-sheet' / 'scripts')]
from map_script import MapScript, description, trigger_effects  # noqa: E402
from nation_data import Data, NoGame, clean, number  # noqa: E402
from nation_sheet import LAST, Nation, Sheet, plain  # noqa: E402
from nation_state import Start, kind_of, low, targets  # noqa: E402
from nation_words import NOTHING, POWER, Words, resource  # noqa: E402

FORMAT = 1
MAPS = ('randmaps', 'game/randmaps')
POST = 'tradingpost'
LIFE = dict(hunt='huntable', herd='herdable', fish='abstractfish', whale='abstractwhale', mine='abstractmine', sunken='abstractunderwatermine')
INDEPENDENCE = 'deindependence'                                             # active only in matches of the type Independence, never after a revolution
UPGRADE = {'nativedance', 'ypnativeimprovement'}                          # both flags and a new button: the one expansion of natives
AGE = {name: at for at, name in enumerate(('', 'colonialize', 'fortressize', 'industrialize', 'imperialize'))}

flags = lambda tech: {low(f.text) for f in tech.findall('flag')}


class Wiki:
    def __init__(self, data, nations=(), hand=None):
        self.data, self.hand = data, hand or {}
        self.things, self.links, self.problems, self._inside, self._seen = collections.OrderedDict(), [], [], set(), {}
        self.nations, self.asks = collections.OrderedDict(), {}                 # id -> its Nation; unit -> what the button of its stand-in asks
        self.stands, self.joined = collections.OrderedDict(), {}                # (building, unit) -> who puts that button there; record -> the one it was joined with
        civs = data._xml(data.game, 'data/civs.xml')
        self.old_civs = {low(c.findtext('name')) for c in (civs.findall('civ') if civs is not None else ())}
        self.anyone = next(c for c, e in data.civs.items() if c in self.old_civs and e.findtext('homecityfilename'))
        self.start = Start(data, low(nations[0]) if nations else self.anyone)   # sentences need a player; what natives give is the same for all
        self.words = Words(self.start)
        self.same = {}                                                      # record -> the record that has the page
        self.varied = collections.defaultdict(list)                         # natives -> what they offer, once for each different settlement, with its maps
        self.waits = collections.defaultdict(list)                          # technology -> those that ask for it
        for t, e in data.techs.items():
            for q in e.findall('prereqs/techstatus'):
                if low(q.get('status')) == 'active':
                    self.waits[low(q.text)].append(t)
        scripts = [(p, MapScript(p.read_text(encoding='utf-8-sig', errors='replace'))) for p in self._scripts()]
        self._post(scripts)
        self._natives()
        # every unit a player can meet, so that a sentence about pirates finds its pirates; a stand-in is no unit of its own
        self.words.settle(({u for units in self.enables.values() for u in units} | {u for u in data.units if u in data.new}) - set(self.orders))
        self.certain = collections.defaultdict(set)                         # natives -> what every match on one of their maps sets
        for _, script in scripts:
            for n in script.natives():
                self.certain[n] |= {g['tech'] for g in self._given(script) if not g.get('sometimes')}
        for path, script in scripts:
            self._map(path, script)
        for civ in nations:
            self._nation(low(civ))
        self._allowed()
        self._join()
        self._met()
        self._reach()
        self._owners()
        self._by_hand()
        self._alike()
        self._numbers()
        self._counters()
        self._look()

    # ---- small questions ------------------------------------------------------------------------------------------------
    def effects(self, tech):
        return self.data.techs[tech].findall('effects/effect') if tech in self.data.techs else []

    def sets(self, tech, status):
        return [low(e.text) for e in self.effects(tech) if low(e.get('type')) == 'techstatus' and low(e.get('status')) == status]

    def closure(self, techs):
        """these technologies and every one they switch on at once"""
        seen, todo = [], list(techs)
        while todo:
            t = todo.pop(0)
            if t not in seen and t in self.data.techs:
                seen.append(t)
                todo += self.sets(t, 'active')
        return seen

    def later(self, tech):
        """[(hidden technology, age, others it also waits for)] that fire by themselves once this one is there: a hero, a gift in a later age"""
        out = []
        for t in self.waits.get(tech, ()):
            e = self.data.techs[t]
            if Start._fires_alone(e) and (low(e.findtext('status')) == 'obtainable' or t in self.armed or t in self.sets(tech, 'obtainable')):
                asks = [low(q.text) for q in e.findall('prereqs/techstatus') if low(q.get('status')) == 'active' and low(q.text) != tech]
                out.append((t, max([AGE[a] for a in asks if a in AGE], default=0) + 1, [a for a in asks if a not in AGE]))
        return out

    def sent(self, techs):
        """the units that arrive with these technologies: sent like a card, or made by an action that the technology adds to a unit"""
        out = []
        for t in self.closure(techs):
            for e in self.effects(t):
                if kind_of(e).startswith('freehomecityunit'):
                    out.append(low(e.get('unittype')))
                elif kind_of(e) == 'actionadd' and low(e.get('unittype')) in self.data.units:
                    file = self.data.tactics(self.data.units[low(e.get('unittype'))].findtext('tactics'))
                    for a in file.findall('action') if file is not None else ():
                        if low(a.findtext('name')) == low(e.get('action')):
                            out += [low(a.findtext('modifyprotoid'))] + [low(r.get('type')) for r in a.findall('rate')]
        return [u for u in dict.fromkeys(out) if u in self.data.units]

    def buttons(self, tech, way):
        """what a technology adds to the Trading Post (`commandadd`) or takes from it (`commandremove`)"""
        found = [low(e.get('tech') or e.get('proto')) or low(self.data.commands[low(e.get('command'))].findtext('associatedtech') if low(e.get('command')) in self.data.commands else '')
                 for e in self.effects(tech) if low(e.get('type')) == way and POST in targets(e)]
        return [x for x in found if x]

    def button(self, tech):
        """(button, power) of an ability that natives give: a technology behind a button that casts a power"""
        if not hasattr(self, '_buttons'):
            self.words.powers('')                                           # reads the powers
            self._buttons = {low(c.findtext('associatedtech')): c for c in self.data.commands.values() if c.find('castpower') is not None and low(c.findtext('subciv'))}
        c = self._buttons.get(low(tech))
        return (c, self.words._powers.get(low(c.findtext('associatedpower')))) if c is not None else (None, None)

    def says(self, techs):
        """what technologies do, in the sentences of the nation sheet"""
        out = [re.sub(r'^(When Age \w+ is reached): nothing for this nation.*$', '', x) for t in techs for x in self.words.lines(self.words.effects(t), LAST)]
        return [x for x in dict.fromkeys(out) if x and x != NOTHING]

    def picture(self, record, *tags):
        """{file, ours}: ours is false for a picture of the original game, which no public page may show"""
        name = next((record.findtext(t).strip() for t in tags if record is not None and (record.findtext(t) or '').strip()), '').replace('\\', '/')
        if not name:
            return None
        return self._file(name)

    def portrait(self, tech):
        """the big picture of a politician, which has a list of its own"""
        name = (self.data.politicians[tech].get('portraitfilenamewpf') or '').strip() if tech in self.data.politicians else ''
        return self._file(name) if name else None

    def different(self, names):
        """pictures without doubles: the same file twice, or two files with the same content"""
        out, seen = [], set()
        for f in (self._file(x) for x in names):
            path = next((m.root / f['file'] for m in self.data.mods if (m.root / f['file']).is_file()), None)
            key = hashlib.md5(path.read_bytes()).hexdigest() if path else f['file'].lower()
            if key not in seen:
                seen.add(key)
                out.append(f)
        return out

    def _file(self, name):
        name = name.replace('\\', '/').strip('/')
        if name.lower().startswith('ui/random_map/'):                       # the short way that map descriptions write it
            name = 'resources/images/icons/' + name[3:] + ('' if name.lower().endswith('.png') else '.png')
        path = name if name.lower().startswith('data/') else 'data/wpfg/' + name
        return dict(file=path, ours=any((m.root / path).is_file() for m in self.data.mods))

    def copied(self, name, all_):
        """the record of the original game that a record of the mod only copies: the same name behind the mark of its maker (`zpNatFastingClone`, `ypNatFasting`)"""
        core = lambda x: re.sub(r'(clone|proxy)$', '', re.sub(r'^(zp|yp|de|xp|spc)+', '', x))
        if not hasattr(self, '_cores'):
            self._cores = {}
        if id(all_) not in self._cores:
            self._cores[id(all_)] = {core(x): x for x in all_ if x not in self.data.new}
        return self._cores[id(all_)].get(core(name)) if name in self.data.new else None

    def price(self, record):
        return {resource(c.get('resourcetype')): round(number(c.text, 0)) for c in record.findall('cost') if number(c.text, 0)} if record is not None else {}

    # ---- things and links -----------------------------------------------------------------------------------------------
    def thing(self, kind, name, called, **more):
        i = '%s:%s' % ({'native': 'civ', 'nation': 'civ', 'politician': 'tech', 'card': 'tech', 'expansion': 'tech', 'technology': 'tech', 'building': 'unit'}.get(kind, kind), name)
        t = self.things.setdefault(i, dict(id=i, kind=kind, name=called))
        t.update({k: v for k, v in more.items() if v not in (None, '', {}, [])})
        return i

    def link(self, a, how, b, **more):
        if a and b and a != b:
            once(self._seen, self.links, dict({'from': a, 'how': how, 'to': b}, **{k: v for k, v in more.items() if v}))

    def own_text(self, record, tag):
        """the help text of a record, only when the mod made the record: texts of the original game stay in the game"""
        return self.data.text(record.findtext(tag)) if low(record.get('name')) in self.data.new and record.findtext(tag) else ''

    def tech(self, name, kind='technology'):
        name = self.same.get(low(name), low(name))
        t = self.data.techs.get(name)
        if t is None:
            return None
        if 'tech:' + name in self.things:
            return 'tech:' + name
        kind = 'politician' if name in self.politicians else 'expansion' if name in self.data.new and UPGRADE <= flags(t) and self.buttons(name, 'commandadd') else kind
        ages = [AGE[low(q.text)] for q in t.findall('prereqs/techstatus') if low(q.text) in AGE]
        says = self.says([name]) if name in self.data.new else []
        later = [dict(age=age, says=self.says([h]), **({'with': [self.words.tech(o) for o in others]} if others else {}))
                 for h, age, others in (self.later(name) if name in self.data.new else ()) if h in self.data.new]
        copy = self.copied(name, self.data.techs)
        power = None if self.words.has_name(name) else self.button(name)[1]
        return self.thing(kind, name, self.words.tech(name) if power is None else self.data.text(power.findtext('displaynameid')), new=name in self.data.new, copy='tech:' + copy if copy else None, later=later, picture=self.portrait(name) or self.picture(t, 'iconwpf', 'icon'), help=self.own_text(t, 'rollovertextid') if power is None else self.data.text(power.findtext('rolloverid')),
                          facts={k: v for k, v in dict(cost=self.price(t), age=max(ages, default=0) + 1, seconds=round(number(t.findtext('researchpoints'), 0))).items() if v}, says=says)

    def unit(self, name):
        """a unit, ship or building; an order button of natives is told as what it brings"""
        name = self.same.get(low(name), low(name))
        u = self.data.units.get(name)
        if u is None:
            return None
        if 'unit:' + name in self.things:
            return 'unit:' + name
        types = self.data.types(name)
        return self.thing('building' if 'building' in types else 'unit', name, re.sub(r' \((?:wonder|building)\)$', '', self.words.unit(name)), new=name in self.data.new, copy='unit:' + self.copied(name, self.data.units) if self.copied(name, self.data.units) else None, types=sorted(t for t in types if t.startswith('abstract')),
                          picture=self.picture(u, 'portraiticon', 'icon'), help=self.own_text(u, 'rollovertextid'))

    def made(self, a, how, name, at=(), **more):
        """link to a unit, through its stand-in if the button has one: the stand-in has the price, the real unit everything else. `at`: the buildings with the button"""
        name = low(name)
        real = self.orders.get(name)
        for b in at:
            for _, u in real or [(1, name)]:
                if a not in self.stands.setdefault((b, u), []):
                    self.stands[b, u].append(a)
        if real is None:
            self.link(a, how, self.unit(name), **more)
            self.inside(name)
            return
        for count, u in real:
            i = self.unit(u)
            if i:
                self._asks(i, name)
                self.link(a, how, i, count=count if count != 1 else None, **more)
                self.inside(u)

    def _asks(self, i, order):
        """the button that a player presses has the price and the limit, not the unit that comes"""
        u = self.data.units.get(order)
        if u is not None:
            self.asks.setdefault(i, {}).update({k: v for k, v in dict(cost=self.price(u), limit=plain(number(u.findtext('buildlimit'), 0))).items() if v})

    def inside(self, name):
        """what a building or wagon of the mod makes, as far as the mod made that too"""
        u = self.data.units.get(name)
        if u is None or name not in self.data.new or name in self._inside:
            return
        self._inside.add(name)
        for b in u.findall('train'):
            if low(b.text) in self.data.new and low(b.text) in self.data.units:
                self.made('unit:' + name, 'builds' if 'building' in self.data.types(low(b.text)) else 'trains', b.text, button=True)
        for b in u.findall('tech'):
            if low(b.text) in self.data.new and low(b.text) in self.data.techs and self.words.has_name(low(b.text)):
                self.link('unit:' + name, 'researches', self.tech(b.text))

    def follow(self, i, seen=None):
        """what a technology of natives brings: the units it sends, the buttons it opens"""
        seen = set() if seen is None else seen
        name = i.split(':')[1]
        if name in seen:
            return
        seen.add(name)
        for t, age in [(t, 0) for t in self.closure([name])] + [(t, age) for h, age, _ in self.later(name) for t in self.closure([h])]:
            for u in self.sent([t]):
                self.made(i, 'sends', u, age=age if age > 1 else None)
            for e in self.effects(t):
                kind, way = kind_of(e), low(e.get('type'))
                if way == 'commandadd' and e.get('proto'):
                    self.made(i, 'trains', e.get('proto'), at=[b for b in targets(e) if b in self.data.units and 'building' in self.data.types(b)])
                elif kind == 'enable' and number(e.get('amount'), 0) > 0:
                    for u in targets(e):
                        if u in self.data.new and u in self.data.units:
                            self.made(i, 'allows', u)
                elif way == 'commandadd' and e.get('tech') and low(e.get('tech')) in self.data.techs and self.words.has_name(low(e.get('tech'))):
                    x = self.tech(e.get('tech'))
                    self.link(i, 'opens', x)
                    self.follow(x, seen)

    # ---- natives --------------------------------------------------------------------------------------------------------
    def _post(self, scripts):
        """the Trading Post is where a player meets natives: its buttons, and the real unit behind a button that trains a stand-in"""
        post = self.data.units.get(POST)
        self.on_post = {low(b.text) for tag in ('train', 'tech') for b in post.findall(tag)} if post is not None else set()
        self.orders = {}
        self.places, own = collections.defaultdict(list), set()             # civ -> its settlements; the civs with a unit besides their settlement
        for name, u in self.data.units.items():
            n = low(u.findtext('subciv'))
            if n and 'socket' in name:
                self.places[n].append(name)
            elif n:
                own.add(n)
        # the natives of the first game have no `subcivtype`; a settlement without a unit of its own is a place to trade, not a people
        self.native = {n: c for n, c in self.data.civs.items() if (c.findtext('subcivtype') or '0').strip() not in ('', '0')
                       or n in own and self.places.get(n) and not (c.findtext('homecityfilename') or '').strip()}
        for c in self.native.values():
            for block in c.findall('multipleblocktrain'):
                self.orders[low(block.findtext('multipleblockunit'))] = [(round(number(q.text, 1)), low(u.text)) for q, u in zip(block.findall('unitcounts/count'), block.findall('units/unit'))]
        for _, script in scripts:                                           # the other way: a map waits for the stand-in and sends the real one
            for unit, tech in script.orders():
                sent = [u for u in self.sent([tech]) if u != unit]
                if unit in self.data.units and unit not in self.orders and sent:
                    self.orders[unit] = [(1, u) for u in sent]

    def _natives(self):
        d = self.data
        self.opens, self.enables = {}, {}
        for n, c in self.native.items():
            ran = self.closure(low(a.findtext('tech')) for a in c.findall('agetech'))
            self.opens[n] = [t for t in dict.fromkeys(x for r in ran for x in self.sets(r, 'obtainable')) if t in d.techs]
            self.enables[n] = [u for r in ran for e in self.effects(r) if kind_of(e) == 'enable' and number(e.get('amount'), 0) > 0 for u in targets(e) if u in d.units]
        self.armed = {t for techs in self.opens.values() for t in techs}
        opened = collections.defaultdict(list)
        for n, techs in self.opens.items():
            for t in techs:
                opened[t].append(n)
        # a politician takes the button away that opened the choice; the natives that open that button are the natives of the politician
        self.politicians, self.choices = {}, set()                          # `choices`: the buttons that open the choice
        for t in d.techs:
            if t in d.new and 'ypconsulatetech' in flags(d.techs[t]):
                gone = self.sets(t, 'unobtainable') + [low(e.get('tech')) for e in self.effects(t) if low(e.get('type')) == 'commandremove' and e.get('tech')]
                natives = sorted({n for g in gone for n in opened.get(g, ())})
                if natives:
                    self.politicians[t] = natives
                    self.choices |= {g for g in gone if g in opened}

    def _native(self, n):
        """name, picture and settlement come from the settlement on the map: the names in the civ record are often left over"""
        place = next((self.data.units[p] for p in self.places[n] if self.data.text(self.data.units[p].findtext('displaynameid'))), None)
        c = self.native[n]
        ours = [t for t in self.opens[n] if t in self.data.new]
        like = next((o for o in (re.sub(r'^(spc|zp)', '', n),) if o != n and o in self.old_civs), None)   # the mod's own copy of an original native
        return self.thing('native', n, self.data.text(place.findtext('displaynameid')) if place is not None else self.data.text(c.findtext('displaynameid')) or c.findtext('name'),
                          new=n not in self.old_civs and not like, extended=bool(like) or n in self.old_civs and bool(ours), like='civ:' + like if like else None, picture=self.picture(place, 'portraiticon', 'icon'), settlements=['unit:' + p for p in self.places[n]])

    # ---- maps -----------------------------------------------------------------------------------------------------------
    def _scripts(self):
        """every script with the same name as its description; the mod with the highest priority wins"""
        found = collections.OrderedDict()
        for m in self.data.mods:
            for folder in MAPS:
                for p in sorted((m.root / folder).glob('*.xs')) if (m.root / folder).is_dir() else ():
                    if p.with_suffix('.xml').is_file():
                        found.setdefault(p.stem.lower(), p)
        return found.values()

    def _groupings(self):
        if not hasattr(self, '_groups'):
            self._groups = {}
            for m in self.data.mods:
                for folder in MAPS:
                    for p in (m.root / folder / 'groupings').rglob('*.xml') if (m.root / folder / 'groupings').is_dir() else ():
                        self._groups.setdefault(p.stem.lower(), {x.strip().lower() for x in re.findall(r'<unit\b[^>]*>([^<]+)</unit>', p.read_text(encoding='utf-8', errors='replace'))})
        return self._groups

    def _map(self, path, script):
        d = self.data
        about = description(d._xml(d.mods[0], path.with_suffix('.xml')))
        texts = [d.texts.get(about[k] or '', '') for k in ('about', 'loading')]
        many = lambda word: next((int(x) for x in re.findall(word + r'[^:\n]*players?:\s*(\d)', texts[0], re.I)), None)
        rules = {k for k, v in about['rules'].items() if v.lower() == 'enforced'}
        facts = dict(size=list(script.size(2) or ()), size_with_8=list(script.size(8) or ()), routes=script.routes(), players_at_most=many('maximum'), players_at_least=many('minimum'), rules=sorted(rules),
                     treaty=False if 'not support the treaty' in texts[0] else None)
        # what lives there: a grouping can hold a decorated zoo, so only its herds and mines count
        placed, inside, seen = script.placed(), set(), collections.OrderedDict()
        for name, more in script.groupings():
            for g in ([k for k in self._groupings() if k.startswith(name)] if more and len(name) > 5 else [name]):
                inside |= self._groupings().get(g, set())
        for u in sorted(placed | inside):
            kind = next((k for k, t in LIFE.items() if t in d.types(u) and (u in placed or k in ('herd', 'mine', 'sunken'))), None)
            if kind:
                name, picture = self.words.unit(u), self.picture(d.units[u], 'portraiticon', 'icon')
                if name not in facts.setdefault(kind, []):
                    facts[kind].append(name)
                if picture or (kind, name) not in seen:                     # the same animal twice: the one with a picture speaks for both
                    seen.setdefault((kind, name), dict(kind=kind, unit=u, name=name, picture=picture))
                    if picture and not seen[kind, name]['picture']:
                        seen[kind, name].update(unit=u, picture=picture)
        i = self.thing('map', path.stem.lower(), d.text(about['name']), new=True, types=script.types, filters=about['filters'], texts=dict(about=blocks(texts[0]), loading=blocks(texts[1])),
                       pictures={k: self._file(v) if isinstance(v, str) else self.different(v) for k, v in about['pictures'].items() if v}, facts={k: v for k, v in facts.items() if v not in (None, [])}, lives=list(seen.values()))
        self._natives_of(i, script, [n for n in script.natives() if n in self.native])

    def _forced(self, types):
        """technologies that a map gives because of its type"""
        if not hasattr(self, '_by_type'):
            self._by_type = collections.defaultdict(list)
            for m in self.data.mods:
                root = self.data._xml(m, 'data/mapspecifictechmods.xml')
                for x in root if root is not None else ():
                    self._by_type[low(x.get('name'))] += [low(t.text) for t in x if t.tag == 'forcetech']
        return [t for k in types for t in self._by_type.get(k, ())]

    def _natives_of(self, i, script, natives):
        """what each native offers on this map, and what the map changes there"""
        given = self._given(script)
        ran, opened, closed, added, post = self._after(given)
        words = {low(e.get('tech')): (self.data.text(e.get('newname')), self.data.text(e.get('newrollover'))) for r in ran if r in self.data.new for e in self.effects(r)
                 if low(e.get('type')) == 'setname' and e.get('tech')}
        when = collections.defaultdict(list)                                # native technology -> what this map does after it
        for g in given:
            for a in g['after']:
                if g['status'] == 'active' and not a.startswith('not ') and g['tech'] != a:
                    when[a].append(g['tech'])
        for n in natives:
            who = self._native(n)
            states = self._states(n, given)
            offers = list(dict.fromkeys(t for s in states for t in self._offers(n, *s[1:])))
            for state in states:
                x = self._shown(n, state)
                for v in self.varied[who]:
                    if {k: a for k, a in v.items() if k != 'maps'} == x:
                        v['maps'] += [i] if i not in v['maps'] else []
                        break
                else:
                    self.varied[who].append(dict(maps=[i], **x))
            for t in offers:
                x = self.tech(t)
                self.link(who, 'researches', x, map=i)
                if t in self.data.new:
                    self.follow(x)
            for p, natives_ in self.politicians.items():
                if n in natives_ and (p in opened or p in self.opens[n]) and p not in closed - opened:
                    x = self.tech(p)
                    self.link(who, 'offers', x, map=i)
                    self.follow(x)
            for u in dict.fromkeys(self.enables[n] + self._units_of_the_map(n, ran)):
                if u in post or u in self.data.new:
                    self.made(who, 'trains' if u in post else 'allows', u, at=[POST] if u in post else (), map=i)
            for t in offers + [p for p, ns in self.politicians.items() if n in ns and (p in opened or p in self.opens[n])]:
                for u in self.sent(when.get(t, ())):                        # a hero that a trigger of the map sends after the choice
                    if u in self.data.new:
                        self.made(self.tech(t), 'sends', u, map=i)
            changes = []
            for t in offers + [p for p, ns in self.politicians.items() if n in ns]:
                by = [x for x in when.get(t, ()) if x in self.data.new and not set(self.sets(x, 'obtainable')) & set(self.politicians)]    # the choice itself is told by the links
                says = self.says(by)
                if says or t in words:
                    changes.append({k: v for k, v in dict(thing='tech:' + t, by=by if says else None, says=says, name=words.get(t, ('', ''))[0], help=words.get(t, ('', ''))[1]).items() if v})
            self.link(i, 'has', who, changes=changes)

    def _given(self, script):
        """the technologies a map sets by its type or in its triggers. A politician in a trigger is the choice of the computer player."""
        if not hasattr(self, '_trigger_effects'):
            self._trigger_effects = {}
            for m in self.data.mods:
                self._trigger_effects.update(trigger_effects(self.data._xml(m, 'data/trigger/triggerdata.xml')))
        given = [dict(tech=t, status='active', after=[]) for t in self._forced(script.types)] + script.gives(self._trigger_effects)
        return [g for g in given if g['tech'] in self.data.techs and g['tech'] not in self.politicians]

    def _after(self, given):
        """what the Trading Post is like once these technologies of a map are there"""
        ran = self.closure(g['tech'] for g in given if g['status'] == 'active')
        opened = {g['tech'] for g in given if g['status'] == 'obtainable'} | {x for r in ran for x in self.sets(r, 'obtainable')}
        closed = {g['tech'] for g in given if g['status'] == 'unobtainable'} | {x for r in ran for x in self.sets(r, 'unobtainable')}
        added, removed = {b for r in ran for b in self.buttons(r, 'commandadd')}, {b for r in ran for b in self.buttons(r, 'commandremove')}
        return ran, opened, closed, added, (self.on_post | added) - (removed - added)

    def _offers(self, n, opened, closed, added, post):
        """the technologies a player finds at the settlement of these natives"""
        return [t for t in dict.fromkeys(self.opens[n] + [x for x in self.data.techs if x in opened and x in added]) if t in post and (self.words.has_name(t) or self.button(t)[1] is not None)
                and (t in self.opens[n] or t in self._family(n)) and not (t in closed and t not in opened)]

    def _states(self, n, given):
        """how these natives can be on one map. A map that rolls dice about them (`if (line == 1)`) has one state for each result. The state in
        which nothing was rolled counts only when it offers as much as the others: else these natives are not there at all."""
        own = {t for t in self.opens[n] if t in self.data.new} - self.choices
        rolled = collections.OrderedDict()
        for g in given:
            ran = self.closure([g['tech']]) if g['status'] == 'active' else []
            if g.get('sometimes') and own & {b for r in ran for way in ('commandadd', 'commandremove') for b in self.buttons(r, way)}:
                rolled.setdefault(tuple(g['sometimes']), []).append(g)
        dice = {g['tech'] for some in rolled.values() for g in some}
        always = [g for g in given if not g.get('sometimes') or g['tech'] in self.certain[n] - dice]        # where they are sure to live, a map shows what belongs to them
        big = lambda state: sum(t in own for t in self._offers(n, *state[1:]))
        plain_, others = self._after(always), [self._after(always + some) for some in rolled.values()]
        return [plain_] + others if not others or big(plain_) >= max(map(big, others)) else others

    def _shown(self, n, state):
        """one state in things: units, technologies, abilities, the expansion, and every name or picture that is not the usual one"""
        ran, opened, closed, added, post = state
        offers = self._offers(n, opened, closed, added, post)
        power = {t for t in offers if self.button(t)[0] is not None and low(self.button(t)[0].findtext('subciv')) == n}
        big = [t for t in offers if UPGRADE <= flags(self.data.techs[t]) and self.buttons(t, 'commandadd')]
        units = [i for u in dict.fromkeys(self.enables[n] + self._units_of_the_map(n, ran)) if u in post for _, real in self.orders.get(u, [(1, u)]) for i in [self.unit(real)] if i]
        x = dict(units=list(dict.fromkeys(units)), technologies=list(collections.OrderedDict((self.words.tech(t), self.tech(t)) for t in reversed(offers) if t not in power and t not in big and t not in self.choices).values())[::-1], abilities=[self.tech(t) for t in offers if t in power], expansion=[self.tech(t) for t in big])
        only = [t for t in x['technologies'] if t.split(':')[1] in self.waits.get(INDEPENDENCE, ())]
        x.update(technologies=[t for t in x['technologies'] if t not in only], only_in_independence_mode=only)
        looks = {}
        for e in (e for r in ran if r in self.data.new for e in self.effects(r)):
            way, kind = low(e.get('type')), low(e.get('subtype'))
            if way == 'setname' and (e.get('tech') or e.get('proto')):
                i = 'tech:' + low(e.get('tech')) if e.get('tech') else 'unit:' + low(e.get('proto'))
                looks.setdefault(i, {}).update({k: v for k, v in dict(name=self.data.text(e.get('newname')), help=self.data.text(e.get('newrollover'))).items() if v})
            elif kind == 'copyunitportraitandicon':                         # the unit in the effect gets the picture of the target, a technology gives it to the target
                looks.setdefault('unit:' + low(e.get('unittype')), {})['picture'] = next((self.picture(self.data.units[u], 'portraiticon', 'icon') for u in targets(e) if u in self.data.units), None)
            elif kind == 'copytechicon' and low(e.get('tech')) in self.data.techs:
                for t in e.findall('target'):
                    looks.setdefault('tech:' + low(t.text), {})['picture'] = self.picture(self.data.techs[low(e.get('tech'))], 'iconwpf', 'icon')
        met = {i for k in x.values() for i in k}
        met |= {l['to'] for l in self.links if l['from'] in met and l['how'] in ('sends', 'trains', 'opens', 'allows') and l['to'].split(':')[1] in self.data.new} | {'unit:' + p for p in self.places[n]}
        return {k: v for k, v in dict(x, looks={i: v for i, v in looks.items() if i in met and i.split(':')[1] not in self.choices}).items() if v}

    def _units_of_the_map(self, n, ran):
        """units that a technology of the map unlocks and puts on the Trading Post of these natives. It is theirs when it also moves one of their own buttons."""
        own, units = set(self.opens[n]) | set(self.enables[n]), []
        for r in ran:
            added = set(self.buttons(r, 'commandadd'))
            if own & (added | set(self.buttons(r, 'commandremove'))):
                units += [u for e in self.effects(r) if kind_of(e) == 'enable' and number(e.get('amount'), 0) > 0 for u in targets(e) if u in added and u in self.data.units]
        return units

    def _family(self, n):
        """technologies that wait for one this native opens"""
        return {x for t in self.opens[n] if t in self.data.new for x in self.waits.get(t, ())}

    # ---- nations --------------------------------------------------------------------------------------------------------
    def _nation(self, civ):
        """the nation sheet has every fact of a nation; here it only gets tied to the rest"""
        if civ not in self.data.civs:
            raise SystemExit('no nation %r in the data; there are: %s' % (civ, ', '.join(sorted(self.data.civs))))
        d, n = self.data, Nation(self.data, civ)
        sheet = Sheet(n).data()
        self._same_records(sheet['sections'])
        self.nations['civ:' + civ] = n
        me = self.thing('nation', civ, sheet['title'], new=civ not in self.old_civs, picture=self.picture(n.start.civ, 'homecityflagiconwpf', 'homecityflagtexture', 'portrait'), sheet=sheet)
        said = lambda tag: self.data.text((n.city.findtext(tag) or '').strip().strip('$')) if n.city is not None else ''
        city = self.thing('city', civ, said('name') or sheet['title'], new=civ not in self.old_civs, leader=said('heroname'), picture=self.picture(n.start.civ, 'homecitypreviewwpf'))
        self.link(me, 'city', city)
        for u, makers in n.makers.items():
            for m, age in makers.items():
                if u != m:
                    self.link(self.unit(m), 'builds' if n.is_building(u) else 'trains', self.unit(u), nation=me, age=age + 1)
        for x in n.upgrades:
            for host, age in x['hosts'].items():
                self.link(self.unit(host), 'researches', self.tech(x['record']), nation=me, age=max(age, x['age']) + 1)
        for x in n.cards:
            self.link(city, 'card', self.tech(x['record'], 'card'), age=x['age'] + 1)
        orders, sold = [], set()
        for x in n.allies:                                                  # chosen like a captain of natives, so it is a politician too
            ally = self.tech(x['record'], 'politician')
            self.link(me, 'offers', ally, age=x['age'] + 1)
            if x['record'] in d.new:
                orders += self._orders(me, ally, n, x, sold)
        units = [u for u in list(n.first) + list(n.extra) if u not in n.words.armies and u not in self.orders]
        for u in units:
            if u in n.first or u not in sold:                               # what only an ally sells is told by the ally
                self.link(me, 'has', self.unit(u), age=n.first.get(u, n.extra.get(u, 0)) + 1)
        for x in n.cards + n.allies + n.upgrades + orders:
            i, sheet_ = self.tech(x['record']), Sheet(n)
            for e in n.words.effects(x['record']):
                if kind_of(e).startswith('freehomecityunit') and low(e.get('unittype')) in d.units:
                    for count, u in n.words.armies.get(low(e.get('unittype')), [(number(e.get('amount'), 1), low(e.get('unittype')))]):
                        self.link(i, 'sends', self.unit(u), nation=me, count=round(count))
            for u in units:
                if u in d.new and sheet_.changed(u, x['record']):
                    self.link(i, 'improves', self.unit(u), nation=me)

    def _orders(self, me, ally, n, x, sold):
        """what an ally sells: armies are told as their soldiers, and only what has a button counts"""
        d, sheet, out = self.data, Sheet(n), []
        able = [u for e in n.words.effects(x['record']) if kind_of(e) == 'enable' and number(e.get('amount'), 0) > 0 for u in targets(e) if u in d.units]
        added = {low(e.get('proto')) for e in n.words.effects(x['record']) if low(e.get('type')) == 'commandadd' and e.get('proto')}
        added |= {b[4] for u in n.first if n.is_building(u) for b in n.start.buttons(u, LAST, usable=False) if b[3] == 'unit'}
        for u in [u for u in able if u in added]:
            twins = [v for v in able if v not in added and self.words.unit(v) == self.words.unit(u)]          # the button sells a stand-in, the real unit is allowed beside it
            for count, v in [(1, v) for v in twins[:1]] or n.words.armies.get(u, [(1, u)]):
                i = self.unit(v)
                sold.update((u, v))
                if twins:
                    self.orders[u] = [(1, v)]
                if i and v != u:
                    self._asks(i, u)
                self.link(ally, 'trains', i, nation=me, count=round(count) if count != 1 else None)
        for t in self.sets(x['record'], 'obtainable'):
            if t in d.techs and self.words.has_name(t) and 'shadow' not in flags(d.techs[t]):
                self.link(ally, 'opens', self.tech(t), nation=me)
                out.append(dict(record=t, age=sheet.age_of(t)))
        return out

    def _same_records(self, content):
        """a wonder has one record for each age; the sheet already tells them as one"""
        for c in content:
            records = [low(r) for r in c.get('records') or ()] if c.get('kind') in ('entry', 'item') else []
            for r in records[1:]:
                self.same.setdefault(r, self.same.get(records[0], records[0]))
            self._same_records(c['content'] if isinstance(c.get('content'), list) else ())

    def _allowed(self):
        """a button alone sells nothing: the unit must be allowed too. `needs` names who allows it; a button that nobody serves is dropped"""
        allows, able = collections.defaultdict(list), {u for t in self.data.techs for e in self.effects(t) if kind_of(e) == 'enable' and number(e.get('amount'), 0) > 0 for u in targets(e)}
        for x in self.links:
            if x['how'] == 'allows' and x['from'] not in allows[x['to']]:
                allows[x['to']].append(x['from'])
        kept = []
        for x in self.links:
            if x.pop('button', None):
                if allows[x['to']]:
                    x['needs'] = allows[x['to']]
                elif x['to'].split(':')[1] not in able:
                    continue
            kept.append(x)
        sold = {(x['from'], x['to']) for x in kept if x['how'] in ('trains', 'builds', 'sends')}
        self.links = [x for x in kept if x['how'] != 'allows' or (x['from'], x['to']) not in sold]

    # ---- the part of a person ----
    def _met(self):
        """only what a player can come to from a map, a nation or its city stays"""
        ways = collections.defaultdict(set)
        for x in self.links:
            ways[x['from']].add(x['to'])
        met = {i for i, t in self.things.items() if t['kind'] in ('map', 'nation', 'city')}
        todo = list(met)
        while todo:
            more = ways[todo.pop()] - met
            met |= more
            todo += more
        self.things = collections.OrderedDict((i, t) for i, t in self.things.items() if i in met)
        self.links = [x for x in self.links if x['from'] in met]

    def _join(self):
        """`same`: records that are one thing for a player. The first one keeps the page, the others stay readable as `also`."""
        to = {}
        for keep, o in [(keep, o) for keep, others in self.hand.get('same', {}).items() for o in others]:
            if o not in self.things or keep not in self.things:
                self.problems.append('by hand: %s and %s are not both there any more' % (keep, o))
                continue
            to[o] = keep
            self.things[keep].setdefault('also', []).append({k: v for k, v in self.things.pop(o).items() if k in ('id', 'name', 'facts', 'help')})
        out, seen = [], {}
        for x in self.links:
            x = dict(x, **{'from': to.get(x['from'], x['from']), 'to': to.get(x['to'], x['to'])})
            if x['from'] != x['to']:
                once(seen, out, x)
        self.links, self.joined = out, to

    def _by_hand(self):
        """`texts`: anything a person wrote about a thing; `right`: [wrong, right] for typing mistakes in texts of the mod. Both complain when they are out of date."""
        for i, text in self.hand.get('texts', {}).items():
            if i in self.things:
                self.things[i]['by_hand'] = text
            else:
                self.problems.append('by hand: a text about %s, which is not there any more' % i)
        for wrong, right in self.hand.get('right', ()):
            found = False
            for t in self.things.values():
                for key in ('help', 'texts'):
                    if key in t:
                        raw = json.dumps(t[key], ensure_ascii=False)
                        a, b = (json.dumps(x, ensure_ascii=False)[1:-1] for x in (wrong, right))
                        if a in raw:
                            found, t[key] = True, json.loads(raw.replace(a, b))
            if not found:
                self.problems.append('by hand: "%s" is right in the mod by now' % wrong)

    # ---- page, line or only a name --------------------------------------------------------------------------------------
    def _reach(self):
        for t in self.things.values():
            new = t.pop('new', False)
            if t['kind'] in ('map', 'nation', 'city'):
                t['show'] = 'page'
            elif t['kind'] == 'native':
                t['show'], t['origin'] = 'page' if new or t.get('extended') else 'name', 'new' if new else 'extended' if t.get('extended') else 'original'
                t.pop('extended', None)
            elif not new:
                t['show'] = 'name'
            else:
                t['show'] = 'page' if t['kind'] in ('politician', 'unit', 'building') else 'line'
            if t['show'] == 'name':
                t.pop('facts', None)                                        # numbers of the original game stay in the game

    def _owners(self):
        """a line stands on one page: the card on its city, a technology where a player finds it"""
        order = ['card', 'opens', 'researches', 'offers', 'improves', 'sends']
        found = collections.defaultdict(dict)
        for x in self.links:
            if x['how'] in order[:4]:
                found[x['to']].setdefault(order.index(x['how']), []).append(x['from'])
            elif x['how'] in ('improves', 'sends') and self.things[x['to']]['show'] == 'page':
                found[x['from']].setdefault(order.index(x['how']), []).append(x['to'])
        builds = collections.defaultdict(set)
        for x in self.links:
            if x['how'] == 'builds':
                builds[x['from']].add(x['to'])
        for i, t in self.things.items():
            if t['kind'] == 'unit' and t['show'] == 'page' and 'abstractwagon' in t.get('types', ()) and len(builds[i]) == 1:
                t['show'], t['owner'] = 'line', next(iter(builds[i]))       # a wagon that can only become one building
        for i, t in self.things.items():
            if t['show'] != 'line' or 'owner' in t:
                continue
            t['owner'] = self._owner(i, found, set())
            if not t['owner']:
                del t['owner']
                self.problems.append('%s (%s): no page tells it' % (i, t['name']))

    def _owner(self, i, found, seen):
        seen.add(i)
        for at in sorted(found.get(i, ())):
            for o in dict.fromkeys(found[i][at]):
                if o in seen:
                    continue
                if self.things[o]['show'] == 'page':
                    return o
                up = self._owner(o, found, seen) if self.things[o]['show'] == 'line' else None
                if up:
                    return up
        return next((x.get('nation') for x in self.links if x['to'] == i and x.get('nation')), None)

    def _alike(self):
        """the same facts for all natives, so that one template fits: how they grow, how much there is, what is not the same on every map"""
        for i, t in self.things.items():
            if t['kind'] != 'native':
                continue
            mine = [x for x in self.links if x['from'] == i and x.get('map')]
            kinds = {'politicians': {x['to'] for x in mine if x['how'] == 'offers'}, 'expansion': {x['to'] for x in mine if x['how'] == 'researches' and self.things[x['to']]['kind'] == 'expansion'}}
            lines = {x['to'] for x in mine if x['how'] == 'researches' and self.things[x['to']]['show'] == 'line'} - kinds['expansion']
            groups = dict(kinds, technologies=lines, units={x['to'] for x in mine if x['how'] == 'trains'})
            maps = [x['from'] for x in self.links if x['how'] == 'has' and x['to'] == i]
            on = {m: {x['to'] for x in mine if x['map'] == m} for m in maps}
            for v in self.varied[i]:                                        # a unit for another building, for example a boat for the Dock
                trained = {self.things[u]['name'] for u in v.get('units', [])}
                v['elsewhere'] = list(dict.fromkeys(l['to'] for l in self.links if l['from'] == i and l['how'] == 'allows' and l.get('map') in v['maps'] and l['to'] in self.things
                                                    and self.things[l['to']]['name'] not in trained and any(x['to'] == l['to'] and x['how'] == 'trains' and i in x.get('needs', ()) for x in self.links)))
                if not v['elsewhere']:
                    del v['elsewhere']
            if self.varied[i]:
                t['variations'] = self.varied[i]
            differs = [k for k, ids in groups.items() if len({frozenset(ids & on[m]) for m in maps}) > 1]
            if any(c.get('says') for x in self.links if x['how'] == 'has' and x['to'] == i for c in x.get('changes', ())):
                differs.append('map bonus')
            t['facts'] = dict(upgrades=next((k for k, ids in kinds.items() if ids), 'none'), maps=len(maps), politicians=len(kinds['politicians']), technologies=len(lines), differs=differs)

    # ---- numbers of units and buildings ---------------------------------------------------------------------------------
    def _numbers(self):
        """what a unit of the mod can do, worked out after the start like in the nation sheet, never read from one record. A unit that natives and a nation
        have gets the plain numbers, and `nations` holds what is different there."""
        who, soon = collections.defaultdict(list), {}                       # soon: the first age in which natives can give it
        for x in self.links:
            if x['to'].startswith('unit:') and x['from'] in self.things:
                who[x['to']].append(x.get('nation') or (x['from'] if x['from'] in self.nations else ''))
                if not who[x['to']][-1]:
                    age = max(x.get('age', 1), self.things[x['from']].get('facts', {}).get('age', 1)) - 1
                    soon[x['to']] = min(soon.get(x['to'], LAST), age)
        nobody = None
        for i, t in self.things.items():
            if t['kind'] not in ('unit', 'building') or t['show'] == 'name':
                continue
            u, homes = i.split(':')[1], [h for h in dict.fromkeys(who[i]) if h]
            if '' in who[i] or not homes:
                nobody = nobody or Nation(self.data, self.anyone)
                t.update(self._can(nobody, u, max(round(nobody.start.unit(u, LAST).now('age', default=0)), soon.get(i, 0))))
            else:
                t.update(self._can(self.nations[homes[0]], u))
                homes = homes[1:]
            for h in homes:
                there = {k: v for k, v in self._can(self.nations[h], u).items() if v != t.get(k)}
                if there:
                    t.setdefault('nations', {})[h] = there
            asks = dict(self.asks.get(i, {}))
            button, own = asks.get('limit'), t['facts'].get('limit')
            if button and own and button != own:                            # both count somehow: the smaller one is safe to say
                asks['limit'] = min(button, own)
                self.problems.append('%s (%s): its button allows %d, the unit itself %d' % (i, t['name'], button, own))
            t['facts'].update(asks)

    def _can(self, n, unit, first=None):
        """{facts, ages, attacks, powers, does} of a unit: `facts` and each attack are complete at the first age, `ages` holds what a later age changes"""
        w, s = n.words, Sheet(n)
        if first is None:
            first = n.first.get(unit, max(n.extra.get(unit, 0), round(n.start.unit(unit, LAST).now('age', default=0))))
        facts, *ages = s.values(unit, first)
        facts = {k: v for k, v in facts.items() if v and k != 'age'}
        fights = []
        for age, now in n.timeline(unit, lambda u: self._attacks(w, u, n.is_building(unit)), first):
            for action, x in now.items():
                old = next((f for f in fights if f['action'] == action), None)
                if old is None:
                    fights.append(dict(action=action, **({'since': age + 1} if age > first else {}), **x))
                elif x:
                    before = dict(old, **{k: v for a in old.get('ages', ()) for k, v in a.items()})
                    old.setdefault('ages', []).append(dict(age=age + 1, **{k: v for k, v in x.items() if before.get(k) != v}))
                else:
                    old['until'] = age
        for f in fights:
            del f['action']
        last = s.s.unit(unit, LAST)
        powers = self._powers(w, last)
        for p in list(powers):                                              # an attack that charges first can have a sign of its own among the powers
            for f in fights:
                if f.get('name') == p['name'] and 'damage' not in p:
                    f['picture'] = p.get('picture')
                    powers.remove(p)
        out = dict(facts=facts, ages=ages, attacks=fights, powers=powers, does=list(w.abilities(last, ('ranged', 'hand', 'building')).values()))
        return {k: v for k, v in out.items() if v or k == 'facts'}

    def _attacks(self, w, u, building):
        """{action: numbers}: of a soldier or a ship the attacks it really uses, of a building every one that works"""
        out = {}
        used = [] if building else [*w.own_attacks(u).values(), *w.charged_attacks(u)]
        for a in used or [a for a in u.actions if w.logic(u, a)]:           # a wagon full of powder has no normal attack, and still it does something
            x, text = self._strikes(w, u, a), w.ability(u, a)
            if x and (text or used) and a not in out:
                on = {k[2] for k in u.value if k[:2] == ('rate', a)}
                only = [w.enemy(t) for t in sorted(on)] if building and len(on) == 1 and not on & {'unit', 'all', 'military', 'logicaltyperangedunitsattack', 'logicaltypehandunitsattack'} else []
                charge = w.charge(u, a)
                name = re.sub(r' *\((attack|charged)\)', '', self.data.text(u.actions[a].find('name').get('stringid') or ''), flags=re.I) if charge else ''
                x = {k: v for k, v in dict(kind='charged' if charge else w.logic(u, a), name=name, only=only, when=text.partition('): ')[2], **x).items() if v}
                if x not in out.values():
                    out[a] = x
        return out

    @staticmethod
    def _strikes(w, u, a):
        """the plain numbers of one attack; `against` is [[2, 'cavalry']]"""
        damage = u.now('damage', a)
        if not damage:
            return {}
        far, near, area = u.now('maxrange', a), u.now('minrange', a), u.now('damagearea', a)
        again = next((float(m[1]) for m in (re.match(r'ready again after ([\d.]+) s', p) for p in w.pace(u, a)) if m), None)
        bonus = collections.OrderedDict()
        for (act, on), v in sorted(u.all('bonus').items(), key=lambda x: (-x[1], x[0])):
            if act == a and v != 1:
                bonus.setdefault(plain(round(max(v, 0), 2)), []).append(w.enemy(on))
        x = dict(damage=damage, every=u.now('rof', a) if again is None and (u.now('rof', a) or 0) >= POWER else None, again=again, range=far if far and far > 6 else None, closest=near if near and near > 2 else None, area=area)
        return {**{k: plain(v) for k, v in x.items() if v}, **({'against': [[m, sorted(set(names))] for m, names in bonus.items()]} if bonus else {})}

    def _powers(self, w, u):
        """the buttons of a unit, with the numbers of the attack behind them"""
        out = []
        for root in w._ability_files('data/abilities/abilities.xml'):
            for p in (p for block in root.iter(u.name) for p in block.findall('ability')):
                told, record = w._power(p), w._powers.get(low(p.text))
                name, note = re.match(r'^(.*?)(?: \((.*)\))?$', told).groups() if told else ('', '')
                if not name or name in [x['name'] for x in out]:
                    continue
                x = self._strikes(w, u, low(record.findtext('unitaction'))) if record is not None else {}
                x.pop('every', None)
                needs = ', '.join(y for y in (note or '').split(', ') if y and not y.startswith('again after'))
                out.append({k: v for k, v in dict(x, name=name, again=plain(number(p.findtext('rof'), 0)), when=needs, picture=self.picture(record, 'icon')).items() if v})
        return out

    def _counters(self):
        """natives and politicians give a unit, a building trains it: most often the Trading Post. `needs` names who puts the button there.
        This runs last, so these links decide no page, no owner and no age."""
        known = lambda i: self.joined.get(i, i) in self.things
        for (building, u), who in self.stands.items():
            b, i = (self.joined.get(x, x) for x in ('unit:' + building, 'unit:' + self.same.get(u, u)))
            who = list(dict.fromkeys(self.joined.get(w, w) for w in who if known(w)))
            if not who or i not in self.things or b == i:
                continue
            if b not in self.things:
                if building != POST:                                        # a building that nobody meets is not told
                    continue
                self.unit(POST)
                self.things[b].pop('new', None)
                self.things[b]['show'] = 'name'
            old = next((x for x in self.links if (x['from'], x['how'], x['to']) == (b, 'trains', i) and not x.get('nation')), None)
            if old is None:
                self.link(b, 'trains', i, needs=who)
            elif old.get('needs'):
                old['needs'] += [w for w in who if w not in old['needs']]

    def _look(self):
        """what a person should look at before a page goes out"""
        same = collections.defaultdict(list)
        for i, t in self.things.items():
            if t['show'] == 'page':
                same[t['name'].lower(), t['kind']].append(i)
            if t['show'] == 'line' and t['kind'] != 'unit' and not t.get('says') and not t.get('help'):
                self.problems.append('%s (%s): neither the data nor a text says what it does' % (i, t['name']))
            if not t['name']:
                self.problems.append('%s: no name' % i)
        for (name, kind), ids in same.items():
            if len(ids) > 1:
                self.problems.append('%s "%s" has %d records (%s): one thing for the player is one page' % (kind, name, len(ids), ', '.join(ids)))

    def doc(self):
        return dict(format=FORMAT, things=list(self.things.values()), links=self.links, problems=self.problems)


def once(seen, links, x):
    """add a link; the same link at several ages is one link from the earliest age on"""
    key = json.dumps({k: v for k, v in x.items() if k != 'age'}, sort_keys=True, ensure_ascii=False)
    if key not in seen:
        seen[key] = x
        links.append(x)
    elif x.get('age', 0) < seen[key].get('age', 0):
        seen[key]['age'] = x['age']


def blocks(text):
    """a map text as [{head, text}]: the game writes the heads in colour. Which of them a page shows is not decided here."""
    out = []
    for part in re.split(r'(?:\\n|\n)\s*(?:\\n|\n)|(?=<color=1\.0, ?1\.0, ?0\.0>)', text or '', flags=re.I):
        head = re.match(r'\s*<color=[^>]*>([^<]*?):?\s*</color>:?', part, re.I)
        body = [x for x in (clean(line) for line in re.split(r'\\n|\n', part[head.end():] if head else part)) if x]
        if head and clean(head[1]) or body:
            out.append(dict(head=clean(head[1]) if head else '', text=body))
    return out


def dump(doc):
    """one thing and one link on a line, so that a comparison of two versions reads well"""
    row = lambda x: json.dumps(x, ensure_ascii=False)
    part = lambda key: '"%s": [\n%s\n]' % (key, ',\n'.join(row(x) for x in doc[key]))
    return '{"format": %d,\n%s}\n' % (doc['format'], ',\n'.join(part(k) for k in ('things', 'links', 'problems')))


def differences(old, new):
    """what is new, gone or changed, by id"""
    old = json.loads(old) if old else dict(things=[], links=[])
    a, b = ({t['id']: t for t in x['things']} for x in (old, new))
    out = ['new: %s (%s)' % (i, b[i]['name']) for i in b if i not in a] + ['gone: %s (%s)' % (i, a[i]['name']) for i in a if i not in b]
    out += ['changed: %s (%s): %s' % (i, b[i]['name'], ', '.join(k for k in sorted({*a[i], *b[i]}) if a[i].get(k) != b[i].get(k))) for i in b if i in a and a[i] != b[i]]
    count = lambda x: collections.Counter(json.dumps(l, sort_keys=True) for l in x['links'])
    more, less = count(new) - count(old), count(old) - count(new)
    return out + (['links: %d new, %d gone' % (sum(more.values()), sum(less.values()))] if more or less else [])


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--mod', action='append', required=True, help='folder that holds data/, the mod with the highest priority first')
    p.add_argument('--nation', action='append', default=[], help='a playable nation (name of the civ); repeat it for more')
    p.add_argument('--game', help='a folder of plain XML files instead of the installed game (for tests)')
    p.add_argument('--hand', help='a JSON file with `same`, `texts` and `right`, see SKILL.md')
    p.add_argument('--out')
    p.add_argument('--check', help='a file that --out wrote')
    p.add_argument('--show', help='the id of one thing')
    a = p.parse_args(argv)
    sys.stdout.reconfigure(encoding='utf-8')
    try:
        doc = Wiki(Data(a.mod, a.game), a.nation, json.loads(Path(a.hand).read_text(encoding='utf-8')) if a.hand else None).doc()
    except NoGame as e:
        print('The original game is not on this machine: %s' % e, file=sys.stderr)
        return 2
    if a.show:
        found = [t for t in doc['things'] if t['id'] == a.show.lower()]
        print(json.dumps(dict(thing=found, links=[x for x in doc['links'] if a.show.lower() in (x['from'], x['to'])]), ensure_ascii=False, indent=1))
        return 0 if found else 1
    if a.check:
        changed = differences(Path(a.check).read_text(encoding='utf-8') if Path(a.check).is_file() else '', json.loads(dump(doc)))
        print('\n'.join(['%s is older than the files:' % a.check] + changed[:60] + (['... and %d more' % (len(changed) - 60)] if len(changed) > 60 else [])) if changed else '%s is up to date' % a.check)
        return 1 if changed else 0
    if a.out:
        Path(a.out).write_text(dump(doc), encoding='utf-8', newline='\n')
    show = collections.Counter((t['kind'], t['show']) for t in doc['things'])
    print('%d things, %d links: %s' % (len(doc['things']), len(doc['links']), ', '.join('%d %s (%s)' % (c, k, s) for (k, s), c in sorted(show.items()))))
    print('\n'.join('look at: ' + x for x in doc['problems']))
    return 0


if __name__ == '__main__':
    sys.exit(main())
