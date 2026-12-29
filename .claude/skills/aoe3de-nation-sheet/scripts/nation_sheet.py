#!/usr/bin/env python
"""<nation> -> one sheet: what the nation has once its whole start has run, worked out from the game data.

    python nation_sheet.py <Civ> --mod <folder> [--mod <folder> ...] --out sheet.md     # write the sheet
    python nation_sheet.py <Civ> --mod <folder> [--mod <folder> ...] --check sheet.md   # exit 1 when it is out of date
    python nation_sheet.py <Civ> --mod <folder> --trace <unit or technology>            # where a value comes from

A file name that ends in .json gives the same facts as data, for a website or a tool. The readable sheet is made from that data.

--mod names a folder that holds `data/`, the mod with the highest priority first. Without --mod the original game alone.
The sheet has no date and no path in it, so the same data always gives the same text and a test can compare it.
"""
import argparse
import collections
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nation_data import Data, NoGame, number  # noqa: E402
from nation_state import AGES, ROMAN, Start, kind_of, low, targets  # noqa: E402
from nation_words import NOTHING, ON_THE_MAP, TYPES, Words, capital, join, n, pretty, resource, slash, times  # noqa: E402

LAST = len(AGES) - 1
FORMAT = 1                                       # of the data; a new number when a field changes its meaning or goes
ABOUT = ('A script made this page from the game data. Nobody writes into it by hand; a test fails when it is older than the data.',
         'What it counts: the start of the nation and every age-up, each with everything it switches on, in the order of the game. '
         'What it does not count: cards that were not sent, upgrades that were not bought, and the special rules of single maps.',
         'Times are in seconds, rates are per second. "Limit" is how many a player may have at once. "×2 against" multiplies the damage.')
NO_EFFECT = 'no effect of its own in the data'
VALUE = {'hitpoints': 'hitpoints', 'limit': 'limit', 'train': 'training time', 'build': 'building time', 'population': 'population it takes',
         'room': 'population room', 'speed': 'speed', 'sight': 'sight', 'age': 'earliest age', 'holds': 'units it can hold', 'work': 'work speed'}


class Nation:
    """Everything the sheet tells, collected once."""

    def __init__(self, data, civ):
        self.data, self.start = data, Start(data, civ)
        s = self.start
        self.city = data.file('data/' + low(s.civ.findtext('homecityfilename'))) if s.civ.findtext('homecityfilename') else None
        self.settler = low(s.civ.findtext('settlerprotoname'))
        self.first = collections.OrderedDict()                              # unit -> earliest age
        self.makers = collections.defaultdict(collections.OrderedDict)      # unit -> {maker: earliest age}
        self.hosts = collections.defaultdict(collections.OrderedDict)       # technology -> {building: earliest age}
        roots = [self.settler, 'towncenter'] + [low(u.text) for u in s.civ.findall('startingunit')]
        self._walk([r for r in roots if r in data.units], 0, self.first)
        self.words = w = Words(s)
        self.cards = self._cards()
        # what cards, armies and allies add: needed to know which effects matter, and told apart from what can be made
        self.sent = collections.OrderedDict()                               # unit -> [cards]
        for card in self.cards:
            for e in w.effects(card['record']):
                if kind_of(e).startswith('freehomecityunit') and self._arrives(e, card['age']):
                    for u in (low(e.get('unittype')), low(e.get('unittype2'))):
                        if u in data.units:
                            self.sent.setdefault(u, []).append(card)
        self.allies = self._allies()
        self.extra = collections.OrderedDict()                              # unit that comes only by a card -> earliest age
        for u, cards in self.sent.items():
            self._walk([u], min(c['age'] for c in cards), self.extra)
        self.age_tech = {low(p.get('wondername')): t for t, p in data.politicians.items() if p.get('wondername') and t in data.techs}
        self.by_wonder = collections.OrderedDict()                          # unit that a wonder sends or unlocks -> [wonders]
        for u in [x for x in self.first if x in self.age_tech]:
            for e in w.effects(self.age_tech[u]):
                for made in [low(e.get('unittype'))] if kind_of(e) == 'freehomecityunit' else targets(e) if kind_of(e) == 'enable' and number(e.get('amount'), 0) > 0 else []:
                    if made in data.units and made not in self.first:
                        self.by_wonder.setdefault(made, []).append(u)
                        self._walk([made], min(self.first[u] + 1, LAST), self.extra)
        for ally in self.allies:
            for e in w.effects(ally['record']):
                if kind_of(e) == 'enable':
                    for t in targets(e):
                        if t in data.units:
                            self.extra.setdefault(t, 1)
        for u in list(self.first) + list(self.extra):
            for _, inside in w.armies.get(u, ()):
                self.extra.setdefault(inside, self.first.get(u, self.extra.get(u, 0)))
            for made in self._spawned(u):
                self.extra.setdefault(made, self.first.get(u, 0))
                for _, inside in w.armies.get(made, ()):
                    self.extra.setdefault(inside, self.first.get(u, 0))
        self.extra = collections.OrderedDict((u, a) for u, a in self.extra.items() if u not in self.first)
        w.settle(list(self.first) + list(self.extra))
        self.upgrades = self._upgrades()
        self._technologies()

    def _technologies(self):
        """every technology the nation can get, and which hidden ones wait for which"""
        todo = list(self.start.ran) + [x['record'] for x in self.upgrades + self.cards + self.allies] + list(self.age_tech.values())
        gets = self.words.gets
        while todo:
            t = todo.pop()
            if t not in gets and t in self.data.techs:
                gets.add(t)
                if t in self.start.ran:
                    continue                 # what the start opens and closes again is judged at the end of the start
                todo += [low(e.text) for e in self.words.effects(t) if low(e.get('type')) == 'techstatus' and low(e.get('status')) in ('active', 'obtainable')]
        opened = {t for t in self.data.techs if self.start.status_at(t, LAST) == 'obtainable'}
        self.opener = {}                     # hidden technology -> the ally, card or upgrade that arms it
        for x in [y['record'] for y in self.allies + self.cards + self.upgrades]:
            for e in self.words.effects(x):
                if low(e.get('type')) == 'techstatus' and low(e.get('status')) == 'obtainable' and low(e.text) not in opened:
                    self.opener.setdefault(low(e.text), x)
        opened |= set(self.opener)
        self.waiting, self.asked = collections.defaultdict(list), collections.defaultdict(list)
        for t in self.data.techs:
            for c in self.data.techs[t].findall('prereqs/techstatus'):
                self.asked[low(c.text)].append(t)
        for t in self.data.techs:
            if t in opened and t not in self.start.ran and Start._fires_alone(self.data.techs[t]):
                for c in self.data.techs[t].findall('prereqs/techstatus'):
                    if low(c.get('status')) == 'active' and low(c.text) not in self.start.ran:
                        self.waiting[low(c.text)].append(t)

    def deeds(self, tech, age):
        """[sentence] for everything a card, an upgrade or an ally does, with the hidden rules that wait for it"""
        w = self.words
        lines = w.lines(w.effects(tech), age)
        direct = {low(e.text) for e in w.effects(tech) if low(e.get('type')) == 'techstatus'}
        for hidden in self.waiting.get(low(tech), ()):
            if hidden in direct:
                continue
            when = w.when(hidden, but=tech) or ('With %s' % w.tech(self.opener[hidden]) if hidden in self.opener else '')
            for line in w.lines(w.effects(hidden), age, (low(tech), hidden)):
                if line != NOTHING:
                    lines.append((when + ': ' + line[:1].lower() + line[1:]) if when else line)
        lines = list(dict.fromkeys(lines))
        return [x for x in lines if x != NOTHING] or lines[:1]

    def _arrives(self, e, age):
        kind = kind_of(e)
        if kind == 'freehomecityunitiftechobtainable':
            return self.words.true(e.get('tech'), age)
        if kind in ('freehomecityunitiftechactive', 'freehomecityunitbytechactivecount'):
            return self.start.status_at(e.get('tech'), age) == 'active'
        return True

    def _walk(self, roots, age, found):
        """everything that can be built or trained from these units, with the earliest age"""
        for at in range(age, len(AGES)):
            todo, seen = list(roots) + [u for u in found if found[u] <= at], set()
            while todo:
                u = todo.pop(0)
                if u in seen or self.start.unit(u, at) is None:
                    continue
                seen.add(u)
                found.setdefault(u, at)
                for _, _, _, kind, what in self.start.buttons(u, at):
                    if kind == 'unit':
                        found.setdefault(what, at)
                        if found is getattr(self, 'first', None):
                            self.makers[what].setdefault(u, at)
                        todo.append(what)

    def _spawned(self, unit):
        """units that an ability of this unit trains by itself"""
        u = self.start.unit(unit, LAST)
        return [low(x.findtext('modifyprotoid')) for a, x in u.actions.items() if x is not None and u.on(a) and low(x.findtext('type')) == 'dancebonus'
                and low(x.findtext('modifyprotoid')) in self.data.units] if u is not None else []

    def _cards(self):
        out = []
        for c in (self.city.findall('cards/card') if self.city is not None else ()):
            if c.find('revoltcard') is not None or c.find('fakecard') is not None or low(c.findtext('name')) not in self.data.techs:
                continue
            needs = low(c.findtext('prereqtech'))
            out.append(dict(record=low(c.findtext('name')), age=int(number(c.findtext('age'), 0)), count=(c.findtext('maxcount') or '1').strip(),
                            again=c.find('infiniteinlastage') is not None, level=int(number(c.findtext('level'), 0)), needs=needs if needs in self.data.techs else ''))
        return sorted(out, key=lambda c: c['age'])

    def _allies(self):
        """the nations a consulate offers: technologies with the flag YPConsulateTech that the start opens"""
        out = []
        for name, t in self.data.techs.items():
            if any(low(f.text) == 'ypconsulatetech' for f in t.findall('flag')):
                ages = [a for a in range(len(AGES)) if self.start.status_at(name, a) == 'obtainable']
                if ages:
                    out.append(dict(record=name, age=ages[0]))
        return out

    def _upgrades(self):
        """[{record, hosts, age, after, by}] for every technology with a button on a building of the nation"""
        flags = lambda t: {low(f.text) for f in t.findall('flag')}
        opener, out = {}, collections.OrderedDict()
        for host in self.first:
            for age in range(self.first[host], len(AGES)):
                for _, _, _, kind, what in self.start.buttons(host, age, usable=False):
                    if kind == 'tech' and what in self.data.techs:
                        self.hosts[what].setdefault(host, age)
        ready = [t for t in self.hosts if self.start.earliest(t)]
        for t in ready:                                                     # a technology can open the next one
            for e in self.words.effects(t):
                if low(e.get('type')) == 'techstatus' and low(e.get('status')) == 'obtainable' and low(e.text) in self.hosts and low(e.text) not in ready:
                    opener.setdefault(low(e.text), t)
                    ready.append(low(e.text))
        for t in ready:
            record = self.data.techs[t]
            if flags(record) & {'shadow', 'ageupgrade', 'ypconsulatetech', 'homecity', 'ypinfinitetech'} or not self.words.has_name(t):
                continue
            first = self.start.earliest(t)
            before = t
            while not first and before in opener:                           # opened by another one: not earlier than that
                before = opener[before]
                first = self.start.earliest(before)
            age = max(first[0] if first else 0, min(self.hosts[t].values()))
            after = [low(c.text) for c in record.findall('prereqs/techstatus') if low(c.text) not in self.start.ran and low(c.get('status')) == 'active']
            out[t] = dict(record=t, hosts=self.hosts[t], age=age, after=[opener[t]] if t in opener else after)
        return sorted(out.values(), key=lambda u: u['age'])

    # ---- questions the sheet asks -----------------------------------------------------------------------------------
    def name(self, unit):
        return self.words.unit(unit)

    def is_building(self, unit):
        return 'building' in self.data.types(unit)

    def timeline(self, unit, tell, first=None):
        """[(age, {key: text})] with only what changed since the age before; the first entry is complete"""
        out, before = [], {}
        for age in range(self.first.get(unit, self.extra.get(unit, 0)) if first is None else first, len(AGES)):
            now = tell(self.start.unit(unit, age))
            changed = {k: v for k, v in now.items() if before.get(k) != v}
            changed.update({k: '' for k in before if k not in now})
            if changed or not out:
                out.append((age, changed))
            before = now
        return out

    def shared_limit(self, unit):
        """names of the others that count against the same limit"""
        record = self.data.units[unit]
        others = [low(t.text) for t in record.findall('sharedbuildlimitunittypes/unittype')] + [low(t.text) for t in record.findall('sharedbuildlimitunittype')]
        names = [self.name(o) if o in self.data.units else TYPES.get(o, pretty(o)) for o in others if o != unit and (o in self.words.have or self.words.members(o))]
        return [x for x in dict.fromkeys(names) if x != self.name(unit)]


def count(number_of, what):
    return '%d %s%s' % (number_of, what, '' if number_of == 1 else 's')


# ---- the sheet --------------------------------------------------------------------------------------------------------
def plain(value):
    """a number without the noise of a float: 80, 0.84"""
    value = round(value, 6)
    return int(value) if value == int(value) else value


# ---- the readable page, made from the data ----------------------------------------------------------------------------
def page(doc):
    out = ['# %s: what they have once the start has run' % doc['title'], '', '<!-- Made by the skill aoe3de-nation-sheet from the game data. Do not edit: run it again. -->']
    for text in doc['about']:
        out += [text, '']
    for s in doc['sections']:
        out += ['## ' + s['title'], ''] + lines_of(s['content'])
    return re.sub(r'\n{3,}', '\n\n', '\n'.join(out)).strip() + '\n'


def lines_of(content):
    out, listed = [], ('fact', 'item')
    for i, b in enumerate(content):
        if b['kind'] == 'fact':
            out.append('- %s%s' % (b['text'], b.get('end', '.')))
        elif b['kind'] == 'item':
            out.append('- %s**%s**%s%s.' % (b['before'], b['name'], b['note'], ': ' + b['text'] if b['text'] else ''))
        elif b['kind'] == 'text':
            out.append(b['text'])
        elif b['kind'] == 'table':
            out += ['| %s |' % ' | '.join(b['head']), '|' + '---|' * len(b['head'])] + ['| %s |' % ' | '.join(r) for r in b['rows']]
        elif b['kind'] == 'names':
            out.append('**%s**: %s.' % (b['title'], '; '.join('%s = `%s`' % (k, '`, `'.join(v)) for k, v in b['names'].items())))
        elif b['kind'] == 'entry':
            out += ['### %s%s' % (b['title'], ' (`%s`)' % b['records'][0] if b.get('twin') else ''), ''] + lines_of(b['content'])
        if b['kind'] not in listed or i + 1 == len(content) or content[i + 1]['kind'] not in listed:
            out.append('')
    return out


def dump(doc):
    return json.dumps(doc, ensure_ascii=False, indent=1) + '\n'


class Sheet:
    """data() collects every fact once; text() is the same as a readable page, made from that data and from nothing else."""

    def __init__(self, nation):
        self.n, self.w, self.s = nation, nation.words, nation.start
        self.doc, self.at, self.here = None, [], []

    def data(self):
        """{format, nation, title, about, sections: [{id, title, content}]}; what stands in a content: see the skill"""
        if self.doc is None:
            civ = self.s.civ
            self.doc = dict(format=FORMAT, nation=self.s.name, title=self.n.data.text(civ.findtext('displaynameid')) or self.s.name, about=list(ABOUT), sections=[])
            for part in (self.glance, self.begin, self.villagers, self.buildings, self.wonders, self.units, self.by_card, self.upgrades, self.age_ups, self.cards,
                         self.allies, self.limits, self.open_rules, self.not_known, self.records):
                part()
        return self.doc

    def text(self):
        return page(self.data())

    # ---- where a fact goes ------------------------------------------------------------------------------------------
    def section(self, key, title):
        self.at = self.here = []
        self.doc['sections'].append(dict(id=key, title=title, content=self.here))

    def entry(self, title, content=(), **more):
        """a part of a section with a name of its own: a building, a unit, an age"""
        self.here = list(content)
        self.at.append(dict(kind='entry', title=title, **more, content=self.here))

    def say(self, text):
        self.here.append(dict(kind='text', text=text))

    def fact(self, text, end='.'):
        self.here.append(dict(kind='fact', text=text, **({} if end == '.' else {'end': end})))

    def item(self, name, note='', text='', before='', **more):
        """a fact with a name: a card, an upgrade, an army. The sheet writes: before **name** note: text"""
        self.here.append(dict(kind='item', name=name, before=before, note=note, text=text, **more))

    def table(self, head, rows):
        self.here.append(dict(kind='table', head=list(head), rows=[list(r) for r in rows]))

    def values(self, unit, age, made=True, extra=()):
        """[{age, hitpoints, cost, ...}] of a unit: the first is complete, a later one holds only what that age changes (None: gone)"""
        army = self.w.armies.get(unit, ())                                  # it only stands for its soldiers: its own hitpoints would be a wrong fact

        def tell(u):
            out = {k: plain(u.now(k)) for k in (('limit', 'population') if army else ('hitpoints', 'limit', 'population', 'room', 'holds', 'speed')) if u.now(k)}
            armour = {k: plain(v) for (k,), v in sorted(u.all('armor').items()) if v}
            if army:
                out['brings'] = {self.w.unit(x): int(c) for c, x in army}
            elif armour:
                out['armour'] = armour
            if made:
                out['cost'] = {resource(k): plain(v) for (k,), v in u.all('cost').items() if v > 0}
                out['seconds'] = plain(u.now('build' if self.n.is_building(unit) else 'train', default=0))
            return out
        if extra:
            return [dict(age=age + 1, **tell(self.s.unit(unit, age, extra)))]
        return [dict(age=a + 1, **{k: None if v == '' else v for k, v in now.items()}) for a, now in self.n.timeline(unit, tell, age)]

    def price(self, element):
        return {resource(c.get('resourcetype')): plain(number(c.text)) for c in element.findall('cost') if number(c.text, 0)}

    def record(self, name):
        found = self.s.data.units.get(name)
        return (self.s.data.techs[name] if found is None else found).get('name')

    # ---- pieces -----------------------------------------------------------------------------------------------------
    def by_age(self, entries, first):
        """[(age, {key: text})] -> lines. A value that only grows is told once: '8 / 12 / 20 damage (Age I / II / III)'"""
        lines, keys = [], list(dict.fromkeys(k for _, c in entries for k in c))
        for key in keys:
            steps = [(a, c[key]) for a, c in entries if key in c]
            short = slash([t for _, t in steps]) if len(steps) > 1 and all(t for _, t in steps) else None
            if short:
                lines.append('%s (Age %s)' % (short, ' / '.join(ROMAN[a] for a, _ in steps)))
                continue
            for i, (age, text) in enumerate(steps):
                since = '' if age == first else 'From Age %s: ' % ROMAN[age]
                if text:
                    lines.append(since + (text if not since else text[:1].lower() + text[1:]))
                elif i:
                    lines.append('From Age %s it no longer has: %s' % (ROMAN[age], steps[i - 1][1][:1].lower() + steps[i - 1][1][1:]))
        for line in lines:
            self.fact(line)

    def glance(self):
        n_, w = self.n, self.w
        names = lambda units: join([w.unit(u) for u in units])
        u = self.s.unit(n_.settler, 0)
        wonders = [x for x in n_.first if 'abstractwonder' in self.s.data.types(x)]
        self.section('glance', 'At a glance')
        self.fact('Villagers: at most %s. They %s. They %s' % (n(u.now('limit', default=0)), 'hunt' if self.hunts(u) else 'do not hunt', 'take food from herd animals' if self.herds(u) else
                                                               'take no food from herd animals'))
        self.fact('Buildings: %s' % names(x for x in n_.first if n_.is_building(x) and x not in wonders))
        if wonders:
            self.fact('Wonders: %s' % names(wonders))
        self.fact('Units: %s' % names(x for x in n_.first if not n_.is_building(x) and x != n_.settler))
        self.fact('%s, %s%s' % (count(len(n_.cards), 'home city card'), count(len(n_.upgrades), 'upgrade'), ', allies: %s' % join([w.tech(a['record']) for a in n_.allies]) if n_.allies else ''))

    @staticmethod
    def hunts(u):
        kills = any(u.on(k[0]) and v and u.actions.get(k[0]) is not None and low(u.actions[k[0]].findtext('type')) == 'hunting' for k, v in u.all('rate').items() if k[1:] == ('huntable',))
        return kills and bool(u.now('rate', 'gather', 'huntable'))

    @staticmethod
    def herds(u):
        return bool(u.now('rate', 'gather', 'herdable'))       # not NoWork: its rate is 1 for nations that do it as well

    def begin(self):
        civ, w = self.s.civ, self.w
        self.section('start', 'The start')
        for title, tag in (('With a Town Center', 'townstartingunit'), ('Always', 'startingunit')):
            count = collections.Counter(low(u.text) for u in civ.findall(tag))
            if count:
                self.fact('%s: %s' % (title, join(['%d %s%s' % (c, w.unit(u), w.content(u, c) if u in self.s.data.units else '') for u, c in count.items()])))
        for line in w.lines([e for _, _, e in self.s.player(0)], 0):
            self.fact(line)
        self.entry('What the start changes')
        self.say('The record of a unit alone is not the truth. These values are different in Age I, once the start of this nation has run:')
        rows = collections.OrderedDict()
        for unit in list(self.n.first):
            text = self.differences(unit)
            if text:
                rows.setdefault(text, []).append(unit)
        for text, units in rows.items():
            self.item(join([w.unit(u) for u in units]), text=text, records=[self.record(u) for u in units])
        if not rows:
            self.fact('Nothing')
        self.entry('What a new age changes by itself')
        for age in range(1, len(AGES)):
            effects = [e for a, _, e in self.s.log if a == age and kind_of(e) not in ('techstatus', 'enable', 'commandadd', 'commandremove', 'actionenable')]
            for line in w.lines(effects, age):
                if line != NOTHING:
                    self.fact('Age %s: %s' % (ROMAN[age], line[:1].lower() + line[1:] if line.split(':')[0] in TYPES.values() else line))

    def differences(self, unit):
        """the values of a unit in Age I that the start changed, old -> new"""
        u, plain = self.s.unit(unit, 0), self.s.unit(unit, -1)
        old = plain.value
        parts = []
        for key, new in u.value.items():
            was = old.get(key, 0)
            if was is None or abs(was - new) < 1e-6:
                continue
            text = None
            if key[0] in VALUE:
                text = '%s %s' % (VALUE[key[0]], self.w.enemy(key[1]) if len(key) > 1 else '')
            elif key[0] == 'cost':
                text = 'cost in %s' % resource(key[1])
            elif key[0] in ('damage', 'maxrange', 'rof', 'damagearea') and self.w.logic(u, key[1]):
                logic = {'building': 'siege'}.get(self.w.logic(u, key[1]), self.w.logic(u, key[1]))
                text = logic + ' ' + {'damage': 'damage', 'maxrange': 'range', 'rof': 'time between attacks', 'damagearea': 'damage area'}[key[0]]
            elif key[0] == 'rate' and u.on(key[1]):
                x = u.actions.get(key[1])
                kind = low(x.findtext('type')) if x is not None else ''
                if kind == 'autogather':
                    text = 'makes %s' % resource(key[-1])
                elif kind == 'gather' and self.w.source(key[2]):
                    text = 'gathers from %s%s' % (self.w.source(key[2]), ' (%s)' % resource(key[3]) if len(key) > 3 else '')
                elif kind == 'build' and self.w.members(key[2]):
                    text = 'builds %s' % (self.w.who(key[2]))
            if text:
                parts.append('%s %s → %s' % (text.strip(), n(was), n(new)))
        for a in u.actions:
            if a in plain.actions and plain.on(a) != u.on(a):
                text = self.w.ability(u, a, forced=True)
                if text:
                    parts.append(('switched on: ' if u.on(a) else 'switched off: ') + text[:1].lower() + text[1:])
        return '; '.join(dict.fromkeys(parts))

    def villagers(self):
        w, u = self.w, self.s.unit(self.n.settler, 0)
        self.section('villagers', 'Villagers')
        self.doc['sections'][-1].update(records=[self.record(self.n.settler)], values=self.values(self.n.settler, 0))
        self.say('%s: %s, %s s, limit %s, %s hitpoints.' % (
            w.unit(self.n.settler), w.price(u), n(u.now('train', default=0)), n(u.now('limit', default=0)), n(u.now('hitpoints', default=0))))
        rates, rows, never, told = u.all('rate'), collections.OrderedDict(), [], []
        for key, v in rates.items():
            if len(key) < 2 or not u.on(key[0]) or low((u.actions[key[0]].findtext('type') if u.actions.get(key[0]) is not None else '')) != 'gather':
                continue
            place = w.source(key[1])
            if len(key) == 2 and any(k[:2] == key and len(k) == 3 for k in rates):
                continue                     # a rate for each resource stands beside it
            if place:
                rows[key[1] not in ON_THE_MAP, ON_THE_MAP.index(key[1]) if key[1] in ON_THE_MAP else 99, place, key[2] if len(key) > 2 else ''] = v
        for (built, _, place, res), v in sorted(rows.items()):
            what = capital(place) + (' (%s)' % resource(res) if res else '')
            if v:
                told.append((what, n(v)))
            else:
                never.append(what if built else what[:1].lower() + what[1:])
        self.table(('They gather from', 'Rate per second'), told)
        self.fact('Hunting: %s' % ('yes, they kill wild animals and take the food' if self.hunts(u) else 'no'))
        self.fact('Food from herd animals: %s' % ('yes' if self.herds(u) else 'no'))
        if never:
            self.fact('They take nothing from: %s' % join(never))
        self.grown(self.n.settler)
        for text in self.w.abilities(u, ('hand', 'ranged', 'building')).values():
            self.fact(text)
        self.attacks(self.n.settler)
        self.fact('They build: %s' % join([w.unit(b) for b in self.n.first if self.n.settler in self.n.makers[b] and self.n.is_building(b)]))

    def facts(self, u, building, made=True):
        """the plain values of one unit in one line"""
        w, parts = self.w, []
        if made:
            parts.append(w.price(u))
        time = u.now('build' if building else 'train')
        if time and made:
            parts.append('%s s' % n(time))
        if u.now('hitpoints'):
            parts.append('%s hitpoints' % n(u.now('hitpoints')))
        for key, form in (('limit', 'limit %s'), ('population', '%s population'), ('room', '+%s population room')):
            if u.now(key):
                parts.append(form % n(u.now(key)))
        if not building:
            for (kind,), v in sorted(u.all('armor').items()):
                if v:
                    parts.append('%s%% armour against %s' % (n(v * 100), {'hand': 'hand attacks', 'ranged': 'ranged attacks', 'siege': 'siege attacks'}.get(kind, kind)))
            if u.now('speed'):
                parts.append('speed %s' % n(u.now('speed')))
        return ', '.join(parts)

    def grown(self, unit, first=None):
        """values that change by themselves with the ages"""
        def tell(u):
            out = {k[0]: '%s %s' % (VALUE[k[0]], n(v)) for k, v in u.value.items() if len(k) == 1 and k[0] in ('hitpoints', 'limit', 'room', 'speed')}
            out['cost'] = 'cost ' + self.w.price(u)
            return out
        entries = self.n.timeline(unit, tell, first)
        later = {k for _, c in entries[1:] for k in c}
        self.by_age([(a, {k: capital(t) for k, t in c.items() if k in later}) for a, c in entries], entries[0][0])

    def tell_abilities(self, unit, skip=(), first=None):
        """each ability with the age from which it works, and what later ages change"""
        entries = self.n.timeline(unit, lambda u: self.w.abilities(u, skip), first)
        self.by_age(entries, self.n.first.get(unit, entries[0][0]))

    def attacks(self, unit, first=None):
        """the attacks of a soldier: the ranged, the hand and the siege attack that its first stances use"""
        def tell(u):
            out = collections.OrderedDict()
            for logic, word in (('ranged', 'Ranged attack'), ('hand', 'Hand attack'), ('building', 'Attack on buildings')):
                using = [(a, self.w.stances(u, a)[0]) for a in u.actions if self.w.logic(u, a) == logic and u.on(a)]
                using = [(a, names) for a, names in using if names]
                if using:
                    order = [(t.text or '').strip() for t in u.tactics]
                    a, names = min(using, key=lambda x: (order.index(x[1][0]), -self.priority(u, x[1][0], x[0])))
                    text = self.w.attack(u, a)
                    if text:
                        out[word] = '%s: %s' % (word, text)
            return out
        entries = self.n.timeline(unit, tell, first)
        self.by_age(entries, entries[0][0])

    @staticmethod
    def priority(unit, stance, action):
        for t in unit.tactics:
            if (t.text or '').strip() == stance:
                for x in t.findall('action'):
                    if low(x.text) == action:
                        return number(x.get('priority'), 0)
        return 0

    def inside(self, unit):
        """who fits into a building or a ship"""
        record = self.s.data.units[unit]
        room = self.s.unit(unit, LAST).now('holds')
        first = self.s.unit(unit, self.n.first.get(unit, 0)).now('holds')
        if not first and not room:
            return
        who = join([self.w.who(c.text) for c in record.findall('contain') if self.w.members(c.text)])
        if who:
            self.fact('Holds %s units inside: %s' % (n(first or room), who))

    def animals(self, unit):
        """places for animals that fatten, and how fast each one does"""
        record = self.s.data.units[unit]
        places = number(record.findtext('gathererlimit'))
        speed = collections.OrderedDict()
        for name in self.s.data.units:
            if 'herdable' in self.s.data.types(name):
                a = self.s.unit(name, 0)
                rate = [v for k, v in a.all('rate').items() if len(k) == 2 and k[0] == 'gather' and a.on('gather') and (k[1] == unit or k[1] in self.s.data.types(unit)) and v]
                if rate:
                    speed[name] = max(rate)
        mine = [a for a in speed if a in self.w.have]
        if speed and places:
            text = join(['%s %s' % (self.w.unit(a), n(speed[a])) for a in mine])
            rest = sorted({v for a, v in speed.items() if a not in mine})
            self.fact('Fattens herd animals, %s at a time. Food per second for each animal: %s' % (
                n(places), '; '.join(x for x in (text, 'other herd animals of the map %s' % (n(rest[0]) if len(rest) == 1 else '%s to %s' % (n(rest[0]), n(rest[-1]))) if rest else '') if x)))
        elif places and any(self.w.source(k[1]) and unit in self.w.members(k[1]) for k in self.s.unit(self.n.settler, 0).all('rate') if len(k) > 1 and k[0] == 'gather'):
            self.fact('%s villagers can work at one' % n(places))

    def makes(self, unit):
        by_age = collections.OrderedDict()
        trained = {made: makers[unit] for made, makers in self.n.makers.items() if unit in makers}
        if unit not in self.n.first:
            for age in range(self.n.extra.get(unit, 0), len(AGES)):
                for b in self.s.buttons(unit, age):
                    if b[3] == 'unit':
                        trained.setdefault(b[4], age)
        for made, age in trained.items():
            if not self.n.is_building(made):
                by_age.setdefault(age, []).append(self.w.unit(made))
        if by_age:
            self.fact('Trains: %s' % '; '.join('from Age %s %s' % (ROMAN[a], join(by_age[a])) for a in sorted(by_age)))

    def researches(self, units):
        here = {b[4] for u in units for b in self.s.buttons(u, LAST, usable=False) if b[3] == 'tech'}
        names = [self.w.tech(t['record']) for t in self.n.upgrades if t['record'] in here]
        if names:
            self.fact('Upgrades here: %s' % join(names))

    def building(self, unit, age, origin=''):
        u = self.s.unit(unit, age)
        makers = [m for m in self.n.makers[unit] if m != unit]
        self.fact('From Age %s: %s' % (ROMAN[age], self.facts(u, True)))
        if origin:
            self.fact('%s' % origin)
        elif self.n.settler not in makers and makers:
            self.fact('Built by: %s, not by villagers' % join([self.w.unit(m) for m in makers]))
        shared = self.n.shared_limit(unit)
        if shared:
            self.fact('The limit counts together with: %s' % join(shared))
        self.grown(unit, age)
        self.inside(unit)
        self.tell_abilities(unit, (), age)
        self.animals(unit)
        self.extras(unit, age)
        self.makes(unit)
        self.researches([unit])

    def extras(self, unit, age):
        """powers, and buttons that a mod made"""
        for p in self.w.powers(unit):
            self.fact('Power: %s' % p)
        stances = {low(t.findtext('protounitcommand')) for t in self.s.unit(unit, age).tactics}
        for _, _, _, kind, what in self.s.buttons(unit, LAST):
            if kind == 'command' and what in self.s.data.new and what not in stances and what in self.s.data.commands:
                text = self.s.data.text(self.s.data.commands[what].findtext('rollovertextid'))
                if text:
                    self.fact('Button: "%s"' % text, end='')       # the mod's own words, with their own full stop

    def sections(self, items, tell):
        """one section for each name; the same name twice with the same facts is told once"""
        found = collections.OrderedDict()
        for unit, age, *rest in items:
            keep, self.here = self.here, []
            tell(unit, age, *rest)
            block, self.here = self.here, keep
            same = found.setdefault(self.w.unit(unit), collections.OrderedDict()).setdefault(tuple(b['text'] for b in block), dict(units=[], age=age, block=block))
            same['units'].append(unit)
        for title, blocks in found.items():
            for x in blocks.values():
                units = x['units']
                made = self.n.is_building(units[0]) or bool(self.n.makers.get(units[0]))
                self.entry(title, x['block'], records=[self.record(u) for u in units], twin=len(blocks) > 1, values=self.values(units[0], x['age'], made))
                if len(units) > 1:
                    limit = self.s.unit(units[0], LAST).now('limit')
                    self.fact('There are %d of this name with the same values%s' % (len(units), ', each with its own limit' if limit else ''))

    def buildings(self):
        self.section('buildings', 'Buildings')
        items = [(u, a) for u, a in sorted(self.n.first.items(), key=lambda x: x[1]) if self.n.is_building(u) and 'abstractwonder' not in self.s.data.types(u)]
        for u, a in self.n.extra.items():
            if self.n.is_building(u) and 'abstractwonder' not in self.s.data.types(u):
                wagons = [m for m in self.n.extra if 'abstractwagon' in self.s.data.types(m) and any(b[3:] == ('unit', u) for b in self.s.buttons(m, LAST, usable=False))]
                if wagons or u in self.n.by_wonder:
                    items.append((u, a, 'Built by: %s' % join([self.w.unit(m) for m in wagons]) if wagons else 'Unlocked by: %s' % join([self.w.unit(x) for x in self.n.by_wonder[u]])))
        self.sections(items, self.building)

    def wonders(self):
        by_name = collections.OrderedDict()
        for unit, age in sorted(self.n.first.items(), key=lambda x: x[1]):
            if 'abstractwonder' in self.s.data.types(unit):
                by_name.setdefault(self.w.unit(unit), []).append((unit, age))
        if not by_name:
            return
        self.section('wonders', 'Wonders')
        self.say('Villagers build a wonder to reach the next age. "1 / 2 / 3 (built in Age I / II / III)" shows how the value grows with the age in which the wonder is built.')
        prices = collections.OrderedDict()
        for name, levels in by_name.items():
            text = []
            for x, a in levels:
                u = self.s.unit(x, a)
                text.append('Age %s to %s: %s, %s s' % (ROMAN[a], ROMAN[min(a + 1, LAST)], self.w.price(u), n(u.now('build', default=0))))
            prices.setdefault(tuple(text), []).append(name)
        for text, names in prices.items():
            self.say('Price%s:' % ('' if len(prices) == 1 else ' of ' + join(names)))
            for line in text:
                self.fact(line)
        for name, levels in by_name.items():
            unit, age = levels[0]
            u = self.s.unit(unit, age)
            self.entry(name, records=[self.record(x) for x, _ in levels], values=[self.values(x, a)[0] for x, a in levels])
            self.fact('%s hitpoints, limit %s' % (n(u.now('hitpoints', default=0)), n(u.now('limit', default=0))))
            built = {x: (self.n.age_tech[x],) if x in self.n.age_tech else () for x, _ in levels}
            gifts = collections.OrderedDict()
            for x, a in levels:
                for line in self.w.lines([e for t in built[x] for e in self.w.effects(t) if kind_of(e) != 'techstatus'], a):
                    if line != NOTHING:
                        key = re.sub(r'\d+(\.\d+)?', '#', line)
                        gifts.setdefault(key, []).append((a, line))
            for found in gifts.values():
                self.fact('When it is finished: %s' % self.levels(found, levels))
            self.inside(unit)
            deeds, opens = collections.OrderedDict(), {}     # ability -> [(age in which the wonder was built, text)], and the later age that opens it
            for x, a in levels:
                for later in range(a, len(AGES)):
                    for action, text in self.w.abilities(self.s.unit(x, later, built[x])).items():
                        if all(at != a for at, _ in deeds.setdefault(action, [])):
                            deeds[action].append((a, text))
                            if later > a:
                                opens[action] = max(later, opens.get(action, 0))
            for action, found in deeds.items():
                text = self.levels(sorted(found), levels)
                self.fact('%s' % ('From Age %s: %s' % (ROMAN[opens[action]], text[:1].lower() + text[1:]) if action in opens else text))
            self.extras(unit, age)
            for x, _ in levels[1:]:
                more = [p for p in self.w.powers(x) if p not in self.w.powers(unit)]
                for p in more:
                    self.fact('Power: %s' % p)
            made = collections.OrderedDict()
            for x, _ in levels:
                for m, makers in self.n.makers.items():
                    if x in makers and not self.n.is_building(m):
                        made[m] = min(made.get(m, 9), makers[x])
            if made:
                self.fact('Trains: %s' % '; '.join('from Age %s %s' % (ROMAN[a], join([self.w.unit(m) for m in made if made[m] == a])) for a in sorted(set(made.values()))))
            self.researches([x for x, _ in levels])

    @staticmethod
    def levels(found, levels):
        """[(age in which it was built, text)] -> one text"""
        found = list(dict.fromkeys(found))
        if len({t for _, t in found}) == 1:
            return found[0][1] + ('' if len(found) == len(levels) else ' (built in Age %s)' % join([ROMAN[a] for a, _ in found], last=' or '))
        short = slash([t for _, t in found])
        if short:
            return '%s (built in Age %s)' % (short, ' / '.join(ROMAN[a] for a, _ in found))
        return '; '.join('built in Age %s: %s' % (ROMAN[a], t[:1].lower() + t[1:]) for a, t in found)

    def unit_block(self, unit, age, made_at):
        u = self.s.unit(unit, age)
        self.fact('From Age %s%s: %s' % (ROMAN[age], made_at, self.facts(u, False, bool(self.n.makers.get(unit)))))
        army = self.w.army(unit)
        if army:
            self.fact('One order brings %s' % army)
        shared = self.n.shared_limit(unit) if u.now('limit') else ()
        if shared:
            self.fact('The limit counts together with: %s' % join(shared))
        self.grown(unit, age)
        self.attacks(unit, age)
        self.tell_abilities(unit, ('hand', 'ranged', 'building'), age)
        sea = [(self.w.source(k[1]), v) for k, v in u.all('rate').items() if k[0] == 'gather' and len(k) == 2 and v and unit != self.n.settler and self.w.source(k[1])
               and u.on('gather') and u.actions.get('gather') is not None and low(u.actions['gather'].findtext('type')) == 'gather' and 'herdable' not in u.types]
        if sea:
            self.fact('Gathers per second: %s' % join(['%s from %s' % (n(v), p) for p, v in sea]))
        self.extras(unit, age)
        self.inside(unit)
        ups = [t for t in self.n.upgrades if self.changed(unit, t['record'])]
        if ups:
            self.fact('Upgrades: %s' % join(['%s (Age %s)' % (self.w.tech(t['record']), ROMAN[t['age']]) for t in ups]))

    def changed(self, unit, tech):
        """True when a technology really changes a value of this unit"""
        a, b = self.s.unit(unit, LAST), self.s.unit(unit, LAST, (tech,))
        if any(kind_of(e) == 'yield' and ('rate', 'gather', low(e.get('unittype'))) in a.value for _, t, e in b.effects[len(a.effects):]):
            return True
        shown = lambda u: ({k: round(v, 6) for k, v in u.value.items() if v and (k[0] != 'rate' or k in a.value)}, u.off, set(u.actions))
        return shown(a) != shown(b)

    def units(self):
        self.section('units', 'Units')
        items = []
        for unit, age in sorted(self.n.first.items(), key=lambda x: x[1]):
            if self.n.is_building(unit) or unit == self.n.settler:
                continue
            makers = collections.OrderedDict()
            for m, a in self.n.makers[unit].items():
                makers[self.w.unit(m)] = min(a, makers.get(self.w.unit(m), 9))
            at = [name + ('' if a == age else ' (from Age %s)' % ROMAN[a]) for name, a in sorted(makers.items(), key=lambda x: x[1])]
            items.append((unit, age, ' at %s' % join(at) if at else ', from the start'))
        self.sections(items, self.unit_block)

    def by_card(self):
        rows = collections.OrderedDict()
        for unit, cards in self.n.sent.items():
            if unit not in self.n.first and 'abstractresourcecrate' not in self.s.data.types(unit):
                rows.setdefault(unit, []).append('Card: %s' % join(['%s (Age %s)' % (self.w.tech(c['record']), ROMAN[c['age']]) for c in cards]))
        for unit, wonders in self.n.by_wonder.items():
            if not self.n.is_building(unit):
                rows.setdefault(unit, []).append('Wonder: %s' % join([self.w.unit(x) for x in wonders]))
        if not rows:
            return
        self.section('sent', 'Units and wagons that come only with a card or a wonder')
        for unit, origin in rows.items():
            u = self.s.unit(unit, self.n.extra.get(unit, 0))
            if 'abstractwagon' in u.types:
                text = 'builds %s' % join([self.w.unit(b[4]) for b in self.s.buttons(unit, LAST, usable=False) if b[3] == 'unit' and b[4] in self.w.have], last=' or ')
            else:
                text = self.facts(u, False, made=False)
            self.item(self.w.unit(unit), text='%s. %s' % (text, '. '.join(origin)), records=[self.record(unit)], values=self.values(unit, self.n.extra.get(unit, 0), False))

    def technology(self, t, before=''):
        """one technology with price, time and effect"""
        record = self.s.data.techs[t['record']]
        time, price = number(record.findtext('researchpoints'), 0), self.w.cost(record) or 'free'
        after = join([self.w.tech(a) for a in t['after'] if self.w.has_name(a)])
        return dict(name=self.w.tech(t['record']), note=', Age %s, %s%s%s' % (ROMAN[t['age']], price, ', %s s' % n(time) if time else '', ', after ' + after if after else ''),
                    text='; '.join(self.n.deeds(t['record'], t['age'])) or NO_EFFECT, before=before, records=[self.record(t['record'])],
                    values=dict(age=t['age'] + 1, cost=self.price(record), seconds=plain(time), after=[self.w.tech(a) for a in t['after'] if self.w.has_name(a)]))

    def upgrades(self):
        self.section('upgrades', 'Upgrades')
        by_host = collections.OrderedDict()
        for t in self.n.upgrades:
            by_host.setdefault(join(dict.fromkeys(self.w.unit(h) for h in t['hosts'])), []).append(t)
        for host, techs in by_host.items():
            self.entry('At: %s' % host)
            routes, told = collections.OrderedDict(), {}
            for t in techs:
                record = self.s.data.techs[t['record']]
                kinds = {kind_of(e) for e in self.w.effects(t['record'])}
                if kinds and kinds <= {'upgradetraderoute', 'upgradealltraderoutes'}:
                    step = max(number(e.get('amount'), 0) for e in self.w.effects(t['record']))
                    routes.setdefault((step, t['age'], self.w.cost(record), number(record.findtext('researchpoints'), 0)), []).append(t['record'])
                    continue
                x = self.technology(t)
                line = x['name'], x['note'], x['text']
                if line not in told:
                    self.item(**x)
                    told[line] = self.here[-1]
                else:
                    told[line]['records'] += x['records']
            for (step, age, price, time), techs in sorted(routes.items()):
                self.item('Trade route, step %s' % n(step), ', Age %s, %s, %s s. The name depends on the map' % (ROMAN[age], price, n(time)), join([self.w.tech(x) for x in techs]),
                          records=[self.record(x) for x in techs], values=dict(age=age + 1, cost=self.price(self.s.data.techs[techs[0]]), seconds=plain(time), after=[]))

    def age_ups(self):
        """politicians: age-up technologies that are not wonders"""
        rows = []
        for name, t in self.s.data.techs.items():
            if any(low(f.text) == 'ageupgrade' for f in t.findall('flag')) and not self.n.data.politicians.get(name, {}).get('wondername'):
                ages = [a for a in range(len(AGES)) if self.s.status_at(name, a) == 'obtainable']
                to = next((low(e.text) for e in self.w.effects(name) if kind_of(e) == 'setage'), '')
                if ages and self.w.has_name(name) and name in self.n.data.politicians and to.capitalize() in AGES:
                    rows.append((AGES.index(to.capitalize()), name))
        if rows:
            self.section('ageups', 'Age-ups')
            for age, name in sorted(rows):
                self.item(self.w.tech(name), '', '; '.join(self.w.lines([e for e in self.w.effects(name) if low(e.get('status')) != 'unobtainable'], age - 1)) or 'nothing more',
                          'To Age %s, ' % ROMAN[age], records=[self.record(name)], values=dict(age=age + 1))

    def cards(self):
        if not self.n.cards:
            return
        self.section('cards', 'Home city cards')
        self.say('%d cards. The number in brackets is how often a card can be sent.' % len(self.n.cards))
        for age in range(len(AGES)):
            cards = [c for c in self.n.cards if c['age'] == age]
            if not cards:
                continue
            self.entry('Age %s' % ROMAN[age])
            for c in cards:
                record = self.s.data.techs[c['record']]
                notes = [times(c['count']) + (', again without limit in the last age' if c['again'] and c['count'] != '-1' else '')]
                if self.w.cost(record).replace('1 shipment', '').strip(' +'):
                    notes.append('costs ' + ' + '.join(p for p in self.w.cost(record).split(' + ') if 'shipment' not in p))
                if c['level'] > 1:
                    notes.append('from home city level %d' % c['level'])
                if c['needs']:
                    notes.append('after %s' % self.w.tech(c['needs']))
                self.item(self.w.tech(c['record']), ' (%s)' % '; '.join(notes), '; '.join(self.n.deeds(c['record'], age)) or self.leads_to(c), records=[self.record(c['record'])],
                          values=dict(age=age + 1, times=None if c['count'] == '-1' else int(number(c['count'], 1)), again_in_last_age=c['again'], level=c['level'],
                                      cost={k: v for k, v in self.price(record).items() if 'shipment' not in k}, after=[self.w.tech(c['needs'])] if c['needs'] else []))

    def leads_to(self, card):
        """for a card without an effect in the data"""
        after = [self.w.tech(c['record']) for c in self.n.cards if c['needs'] == card['record']]
        asked = [t for t in self.n.asked[card['record']] if t not in self.w.gets]
        return NO_EFFECT + (', it opens the way to: %s' % join(after) if after else '') + (
            '; %d technologies wait for it that only the match can open, for example `%s`' % (len(asked), self.s.data.techs[asked[0]].get('name')) if asked else '')

    def allies(self):
        if not self.n.allies:
            return
        self.section('allies', 'Allies at the consulate')
        self.say('The player picks one of them.')
        told = {}
        for a in self.n.allies:
            plain = [e for e in self.w.effects(a['record']) if kind_of(e) != 'enable' and low(e.get('type')) != 'techstatus']
            deeds = self.w.lines(plain, a['age']) + self.n.deeds(a['record'], a['age'])
            told[a['record']] = [x for x in dict.fromkeys(deeds) if x != NOTHING and not x.startswith(('Unlocks: ', 'Opens: '))]
        shared = [x for x in told[self.n.allies[0]['record']] if len(told) > 1 and all(x in y for y in told.values())]
        for line in shared:
            self.fact('With every ally: %s' % (line[:1].lower() + line[1:]))
        for a in self.n.allies:
            record, armies, techs = self.s.data.techs[a['record']], [], []
            self.entry(self.w.tech(a['record']), records=[self.record(a['record'])], values=[dict(age=a['age'] + 1, cost=self.price(record))])
            self.fact('From Age %s: %s' % (ROMAN[a['age']], self.w.cost(record) or 'free'))
            for e in self.w.effects(a['record']):
                if kind_of(e) == 'enable' and number(e.get('amount'), 0) > 0:
                    armies += [t for t in targets(e) if t in self.s.data.units]
                elif low(e.get('type')) == 'techstatus' and low(e.get('status')) == 'obtainable' and self.w.has_name(low(e.text)) \
                        and not any(low(f.text) == 'shadow' for f in self.s.data.techs[low(e.text)].findall('flag')):
                    techs.append(low(e.text))
            buttons = {low(e.get('proto') or e.get('unittype')) for e in self.w.effects(a['record']) if kind_of(e) in ('commandadd', 'addtrain')}
            buttons |= {b[4] for u in self.n.first if self.n.is_building(u) for b in self.s.buttons(u, LAST, usable=False) if b[3] == 'unit'}
            armies = [u for u in armies if u in buttons] or armies
            for line in told[a['record']]:
                if line not in shared:
                    self.fact(line)
            for u in dict.fromkeys(armies):
                first = int(self.s.unit(u, LAST).now('age', default=0))
                unit = self.s.unit(u, first, (a['record'],))
                army = self.w.army(u)
                self.item(self.w.unit(u), '%s, from Age %s, %s, %s s%s' % (' (%s)' % army if army and army != '1 ' + self.w.unit(u) else '', ROMAN[int(unit.now('age', default=0))], self.w.price(unit),
                                                                          n(unit.now('train', default=0)), ', limit %s' % n(unit.now('limit')) if unit.now('limit') else ''),
                          before='Soldiers: ', records=[self.record(u)], values=self.values(u, first, True, (a['record'],)))
            for t in dict.fromkeys(techs):
                self.item(**self.technology(dict(record=t, age=self.age_of(t), after=[]), 'Technology: '))

    def age_of(self, tech):
        """the age that the conditions of a technology ask for"""
        ages = [0]
        for c in self.s.data.techs[tech].findall('prereqs/*'):
            name = low(c.text)
            ages += [a for a, t in enumerate(('', 'colonialize', 'fortressize', 'industrialize', 'imperialize')) if t and t == name]
            if c.tag == 'specificage' and name.capitalize() in AGES:
                ages.append(AGES.index(name.capitalize()))
        return max(ages)

    def limits(self):
        self.section('limits', 'Limits')
        raised = collections.defaultdict(list)
        wonders = [dict(record=t, name=self.w.unit(x)) for x, t in self.n.age_tech.items() if x in self.n.first]
        rules = [dict(record=t, name=self.w.when(t).replace('When the player has ', '')) for t in self.s.unknown]
        for kind, items in (('card', self.n.cards), ('upgrade', self.n.upgrades), ('ally', self.n.allies), ('wonder', wonders), ('rule', rules)):
            for item in items:
                for e in self._all_effects(item['record']):
                    if kind_of(e) == 'buildlimit':
                        for t in targets(e):
                            for m in self.w.members(t):
                                raised[m].append('%s %s (%s)' % (kind, item.get('name') or self.w.tech(item['record']), self.w._stat('buildlimit', e, m, False, 0).replace('limit ', '')))
        rows = collections.OrderedDict()
        for unit in list(self.n.first) + [u for u in self.n.extra if self.n.is_building(u) or u in self.n.sent]:
            now = self.n.timeline(unit, lambda u: {'limit': n(u.now('limit'))} if u.now('limit') else {})
            values = [(a, c['limit']) for a, c in now if c.get('limit')]
            if values:
                text = values[0][1] + ''.join(', Age %s %s' % (ROMAN[a], v) for a, v in values[1:])
                shared = self.n.shared_limit(unit)
                rows[self.w.unit(unit), text + (' together with %s' % join(shared) if shared else ''), join(raised[unit])] = 1
        self.table(('Unit or building', 'Limit', 'Raised by'), rows)

    def _all_effects(self, tech, seen=()):
        for e in self.w.effects(tech):
            yield e
            if kind_of(e) == 'techstatus' and low(e.get('status')) in ('active', 'obtainable') and low(e.text) not in seen and self.w.effects(e.text) \
                    and not self.w.has_name(e.text):
                yield from self._all_effects(e.text, tuple(seen) + (low(tech), low(e.text)))

    def open_rules(self):
        rows = []
        for name in self.s.unknown:
            lines = self.w.lines(self.w.effects(name), self.s.unknown[name])
            if lines and lines[0] != NOTHING:
                rows.append('%s: %s' % (self.w.when(name), '; '.join(x[:1].lower() + x[1:] for x in lines)))
        if rows:
            self.section('rules', 'Rules that wait for something in the match')
            for row in rows:
                self.fact(row)

    def not_known(self):
        self.section('unknown', 'What the script does not work out')
        for u in self.n.first:
            for e in self.s.unit(u, LAST).skipped:
                self.w.loose.setdefault('effect "%s"' % (e.get('subtype') or e.get('type')), 'on %s' % self.w.unit(u))
        for kind, example in sorted(self.w.loose.items()):
            self.fact('%s, for example: %s' % (capital(kind), example))
        self.fact('Special rules of single maps, treaty and other game modes')
        self.fact('Whether a fact is good for the game: that is for the player to judge')

    def records(self):
        self.section('names', 'Names in the data')
        self.say('For whoever changes the files. The name on the screen, then the record.')
        units = [(self.w.unit(u), u) for u in list(self.n.first) + list(self.n.extra)]
        for title, items in [('Units and buildings', units)] + [(k, [(self.w.tech(x['record']), x['record']) for x in v]) for k, v in
                                                                (('Upgrades', self.n.upgrades), ('Cards', self.n.cards), ('Allies', self.n.allies))]:
            names = collections.defaultdict(list)
            for name, record in items:
                names[name].append(self.record(record))
            if names:
                self.here.append(dict(kind='names', title=title, names=dict(sorted(names.items()))))


def collect(civ, mods, game=None):
    """the sheet of a nation: .data() for a program, .text() for a reader"""
    data = Data(mods, game)
    if civ.lower() not in data.civs:
        raise SystemExit('no nation %r in the data; there are: %s' % (civ, ', '.join(sorted(data.civs))))
    return Sheet(Nation(data, civ))


def make(civ, mods, game=None):
    """the text of the sheet"""
    return collect(civ, mods, game).text()


def trace(civ, mods, name, game=None):
    """where the state of one unit or technology comes from, line by line"""
    data = Data(mods, game)
    s, name = Start(data, civ), low(name)
    out = []
    if name in data.units:
        u = s.unit(name, LAST)
        for age, tech, e in u.effects:
            out.append('Age %s  %s  %s' % (ROMAN[age], data.techs[tech].get('name'), ' '.join('%s=%s' % (k, v) for k, v in e.attrib.items() if k != 'hidetooltip')))
        for key in sorted(u.value):
            out.append('%s = %s (record %s)' % (' / '.join(key), n(u.value[key]), n(u.base[key])))
        out.append('off: ' + (', '.join(a for a in u.actions if not u.on(a)) or 'nothing'))
    elif name in data.techs:
        out += ['Age %s  %s' % (ROMAN[a], status) for a, status in s.history.get(name, ())] or ['never touched: %s' % s.status_at(name, 0)]
    else:
        raise SystemExit('no unit and no technology %r' % name)
    return '\n'.join(out)


def differences(old, new):
    """the lines that differ, short enough for a test message"""
    import difflib
    lines = [x for x in difflib.unified_diff(old.splitlines(), new.splitlines(), 'the sheet', 'the data now', lineterm='', n=0) if not x.startswith('@@')]
    return '\n'.join(x[:240] for x in lines[:40]) + ('\n... and %d more lines' % (len(lines) - 40) if len(lines) > 40 else '')


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('civ')
    p.add_argument('--mod', action='append', default=[], help='folder that holds data/, the mod with the highest priority first')
    p.add_argument('--game', help='a folder of plain XML files instead of the installed game (for tests)')
    p.add_argument('--out', help='.md for the readable sheet, .json for the same facts as data')
    p.add_argument('--check', help='a file that --out wrote')
    p.add_argument('--trace')
    a = p.parse_args(argv)
    sys.stdout.reconfigure(encoding='utf-8')
    for m in a.mod:
        if not (Path(m) / 'data').is_dir():
            p.error('no data folder in %s' % m)
    try:
        if a.trace:
            print(trace(a.civ, a.mod, a.trace, a.game))
            return 0
        found = collect(a.civ, a.mod, a.game)
        text = dump(found.data()) if (a.check or a.out or '').lower().endswith('.json') else found.text()
    except NoGame as e:
        print('The original game is not on this machine: %s' % e, file=sys.stderr)
        return 2
    if a.check:
        old = Path(a.check).read_text(encoding='utf-8') if Path(a.check).is_file() else ''
        if old != text:
            print('%s is older than the data:\n%s' % (a.check, differences(old, text)))
            return 1
        print('%s is up to date' % a.check)
        return 0
    if a.out:
        Path(a.out).write_bytes(text.encode('utf-8'))
        print('%s: %d lines' % (a.out, text.count('\n')))
    else:
        print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
