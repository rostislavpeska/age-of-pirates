#!/usr/bin/env python
"""<nation> -> its soldiers, cannons and warships beside the original units that do the same job. It reads; it changes no number.

    python nation_balance.py <Civ> --mod <folder> [--mod <folder> ...] --out table.md      # .json: the same facts as data
    python nation_balance.py <Civ> --mod <folder> [--mod <folder> ...] --unit <unit>       # one unit only, without the fights

--mod names a folder that holds `data/`, the mod with the highest priority first (as for nation_sheet.py). The table is full of
numbers of the original game: keep it outside a public repository.

How it compares
- Every value is worked out by nation_state.py: the record, the start of the nation, the age-ups. On top come the level upgrades that
  the unit can have in that age (a technology with the flag UpgradeTech that renames the unit), for both sides.
- A unit is compared in the first age in which it can be trained, and again in Age IV.
- Units with the same job: those the playable nations of the original game train themselves, by the unit types of the game (JOBS).
  Left out: heroes, mercenaries, outlaws, levies, consulate and native soldiers, and units that take less than half or more than
  double the population. A cannon that comes only by a home city card is in, and marked with *.
- The soldiers of an army that is trained as one count one by one, with their own price and training time.
- Nations that have a unit with the same values count once. The middle is the median of the units.
- A mark stands only where the value lies more than 5% outside everything the original units have.
"""
import argparse
import collections
import json
import math
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from nation_data import Data, NoGame, number, parse  # noqa: E402
from nation_sheet import Nation, plain  # noqa: E402
from nation_state import ROMAN, low  # noqa: E402
from nation_words import n, resource  # noqa: E402

FORMAT = 1                                       # of the data; a new number when a field changes its meaning or goes
LATE, MEETING = 3, 2                             # Age IV for the second look; Age III, where all soldiers can meet, for the fights
CLEARLY = 0.05
SPENT = 3000                                     # resources of each side in a fight of equal cost
STEP, CONTACT, SHOOTS, LONGEST = 0.05, 1.0, 6, 600     # of a fight: seconds per step, metres between hand fighters, a longer reach is a shooter's, seconds until a draw
NOT_COMPARED = {'hero', 'mercenary', 'abstractoutlaw', 'abstractmansabdar', 'lifespanunit', 'abstractconsulateunit', 'abstractnativewarrior', 'abstractvillager',
                'guardian', 'abstracthealer', 'abstractwagon'}

# job, its name, the job (or the type) that the unit is made to fight, in words; the first job that fits counts (see job_of)
JOBS = collections.OrderedDict((
    ('musketeer', ('Musketeers', 'cavalry', 'cavalry')),
    ('archer', ('Archers and skirmishers', 'musketeer', 'musketeers')),
    ('spearman', ('Spearmen', 'cavalry', 'cavalry')),
    ('rider', ('Ranged cavalry', 'cavalry', 'hand cavalry')),
    ('cavalry', ('Hand cavalry', 'archer', 'archers')),
    ('cannon', ('Cannons against soldiers', 'musketeer', 'musketeers')),
    ('heavy', ('Heavy cannons (6 population or more)', 'musketeer', 'musketeers')),
    ('boat', ('Small warships that also fish', 'ship', 'large warships')),
    ('bombard', ('Ships against buildings', 'building', 'buildings')),
    ('ship', ('Large warships', 'ship', 'large warships')),
))
SOLDIERS = ('musketeer', 'archer', 'spearman', 'rider', 'cavalry')
LABELS = collections.OrderedDict((
    ('cost', 'Cost, all resources'), ('population', 'Population'), ('train', 'Training time, s'), ('hitpoints', 'Hitpoints'), ('ranged armour', 'Armour against shots, %'),
    ('hand armour', 'Armour against hand attacks, %'), ('siege armour', 'Armour against siege attacks, %'),
    ('damage', 'Damage of one attack, all shots'), ('shots', 'Shots in one attack'), ('aimed', 'Shots aimed exactly, %'),
    ('every', 'Time between attacks, s'), ('range', 'Range'), ('area', 'Area of the hit'), ('speed', 'Speed'), ('dps', 'Damage per second'), ('against', 'Damage per second against %s'),
    ('hitpoints for 100', 'Hitpoints for 100 resources'), ('dps for 100', 'Damage per second for 100 resources'),
    ('against for 100', 'Damage per second against %s, for 100 resources')))
ORDINARY = {'shots': 1, 'aimed': 100}              # a row where every unit has this value says nothing and is left out
LIMITS = ('The values come from the data; nobody played. Every shot counts as a hit on one target: area damage, missed shots, powers, stances and home city cards '
          'are not in the numbers. '
          'All resources count the same, so 100 food equal 100 coin.',
          'A fight: both sides start at the longer range, the other side walks in, nobody runs away and no shot is wasted on the dead. In an army everybody can attack at once, '
          'which is kinder to hand fighters than a real battle.')


def playable(data):
    """the nations of the original game that a player can choose, no campaign nations"""
    root = parse(data.game.read('data/civs.xml'))
    return [c.findtext('name').strip() for c in root.findall('civ') if number(c.findtext('main'), 1) and c.findtext('settlerprotoname') and number(c.findtext('visible'), 1)]


class Fighter:
    """one unit of one nation in one age, with the level upgrades of that age"""

    def __init__(self, nation, unit, age, card=False):
        self.nation, self.unit, self.age, self.card = nation, unit, age, card
        s = nation.start
        found = [(s.earliest(t), t) for t in level_upgrades(s.data).get(unit, ())]
        self.levels = tuple(t for first, t in sorted((f[0], t) for f, t in found if f) if first <= age)
        self.x = x = s.unit(unit, age, self.levels)
        self.types = x.types | {unit}
        self.own = {k: a for k, a in nation.words.own_attacks(x, normal=True).items() if x.now('damage', a)}
        self.main = self.own.get('ranged') or self.own.get('hand') or self.own.get('building')
        self.price = sum(v for v in x.all('cost').values() if v > 0)
        self.hitpoints = x.now('hitpoints', default=0)
        self.name = s.data.text(x.record.findtext('displaynameid')) or nation.name(unit)

    def damage(self, action):
        """of one attack; each of its shots does the full damage"""
        return (self.x.now('damage', action) or 0) * self.nation.words.shots(self.x, action)

    def aimed(self, action):
        """the share of the shots that fly straight at the target"""
        x = self.x.actions.get(action)
        return min(1, x is not None and number(x.findtext('accuracy'), 1) or 1)

    def every(self, action):
        return self.x.now('rof', action) or 1.5   # the engine's own value when a record has none

    def kind(self, action):
        """the armour an attack meets: 'ranged', 'hand' or 'siege'"""
        record = [p for p in self.x.record.findall('protoaction') if low(p.findtext('name')) == action] + [self.x.actions.get(action)]
        found = [low(p.findtext('damagetype')) for p in record if p is not None and p.findtext('damagetype')]
        return found[0] if found else {'building': 'siege'}.get(self.nation.words.logic(self.x, action), self.nation.words.logic(self.x, action))

    def bonus(self, action, types):
        return math.prod(v for (a, on), v in self.x.all('bonus').items() if a == action and on in types)

    def hit(self, action, other):
        """what one attack takes from another fighter: damage, every bonus that fits, less the armour"""
        return max(0.0, self.damage(action) * self.bonus(action, other.types) * (1 - other.x.now('armor', self.kind(action), default=0)))

    def per_second(self, other):
        """against another fighter, with the better of the shot and the hand attack"""
        return max([self.hit(a, other) / self.every(a) for k, a in self.own.items() if k != 'building'] or [0])

    def job(self):
        """the first job that fits, or None"""
        t, x = self.types, self.x
        if not self.main or 'military' not in t or 'building' in t or t & NOT_COMPARED:
            return None
        shot = self.own.get('ranged')
        if 'abstractwarship' in t:
            if not shot:
                return None
            on_buildings = self.bonus(shot, {'building'})
            return 'boat' if 'abstractfishingboat' in t else 'bombard' if on_buildings >= 3 else 'ship'
        if 'abstractartillery' in t:
            on_soldiers = x.now('damage', shot) * self.bonus(shot, {'abstractinfantry'}) if shot else 0
            siege = self.own.get('building')
            for_siege = siege and x.now('damage', siege) > x.now('damage', shot or siege, default=0)
            if not shot or for_siege or on_soldiers < x.now('damage', shot) * self.bonus(shot, {'abstractartillery'}):
                return None                      # against cannons or against buildings
            return 'heavy' if (x.now('population') or 0) >= 6 else 'cannon'
        if 'abstractmusketeer' in t:
            return 'musketeer'
        if 'abstractskirmisher' in t and shot:
            return 'archer'
        if 'abstractpikeman' in t:
            return 'spearman'
        if 'abstractrangedcavalry' in t and shot:
            return 'rider'
        return 'cavalry' if {'abstracthandcavalry', 'abstractheavycavalry'} <= t else None

    def values(self, target=None):
        """{key of LABELS: number}; target: the fighter, or the set of types, that this job is made to fight"""
        x, a = self.x, self.main
        dps = self.damage(a) / self.every(a)
        out = dict(cost=self.price, population=x.now('population') or 0, train=x.now('train') or 0, hitpoints=self.hitpoints, damage=self.damage(a), every=self.every(a),
                   shots=self.nation.words.shots(x, a), aimed=100 * self.aimed(a), range=x.now('maxrange', a) or 0, area=x.now('damagearea', a) or 0, speed=x.now('speed') or 0, dps=dps)
        out.update({k + ' armour': 100 * x.now('armor', k, default=0) for k in ('ranged', 'hand', 'siege')})
        if isinstance(target, Fighter):
            out['against'] = self.per_second(target)
        elif target:
            out['against'] = max(self.damage(a) * self.bonus(a, target) / self.every(a) for a in self.own.values())
        if self.price:
            out.update({k + ' for 100': out[k] * 100 / self.price for k in ('hitpoints', 'dps', 'against') if k in out})
        return {k: plain(round(out[k], 2)) for k in LABELS if k in out}


def level_upgrades(data):
    """{unit: [technologies that lift it to its next level]}: they have the flag UpgradeTech and give the unit a new name"""
    if not hasattr(data, 'levels'):
        data.levels = collections.defaultdict(list)
        for name, t in data.techs.items():
            if any(low(f.text) == 'upgradetech' for f in t.findall('flag')):
                for unit in dict.fromkeys(low(e.get('proto')) for e in t.findall('effects/effect') if low(e.get('type')) == 'setname' and e.get('proto')):
                    data.levels[unit].append(name)
    return data.levels


# ---- a fight ----------------------------------------------------------------------------------------------------------
def fight(a, b, spent=None):
    """(1 when a wins, -1 when b wins, 0 for a draw; the share of hitpoints the winner has left). spent: both sides are armies of that cost"""
    sides = (a, b)
    count = [spent / s.price if spent else 1 for s in sides]
    health = [c * s.hitpoints for c, s in zip(count, sides)]
    full, wait = list(health), [0.0, 0.0]
    weapons = [[(s.x.now('minrange', w) or 0, max(s.x.now('maxrange', w) or 0, CONTACT), s.every(w), s.hit(w, o)) for k, w in s.own.items() if k != 'building']
               for s, o in ((a, b), (b, a))]
    if not all(weapons):
        return 0, 1.0
    apart = max(w[1] for side in weapons for w in side)
    for _ in range(int(LONGEST / STEP)):
        ready = [[w for w in side if w[0] <= apart <= w[1]] for side in weapons]
        dealt = [0.0, 0.0]
        for i in (0, 1):
            wait[i] -= STEP
            if ready[i] and wait[i] <= 1e-9:
                _, _, every, hit = max(ready[i], key=lambda w: w[3] / w[2])
                dealt[i], wait[i] = hit * min(count[i], math.ceil(health[i] / sides[i].hitpoints - 1e-9)), every
        health = [health[0] - dealt[1], health[1] - dealt[0]]
        if min(health) <= 1e-9:
            left = [max(0.0, h) / f for h, f in zip(health, full)]
            return (0, 0.0) if max(left) <= 1e-9 else (1 if left[0] else -1, max(left))
        for i in (0, 1):
            if not ready[i]:                     # it walks until its longest weapon reaches, never back; hand fighters end side by side
                reach, near = max(w[1] for w in weapons[i]), apart - (sides[i].x.now('speed') or 0) * STEP
                apart = min(apart, max(near, reach) if reach > SHOOTS else CONTACT if near <= reach else near)
    return 0, max(h / f for h, f in zip(health, full))


# ---- the table --------------------------------------------------------------------------------------------------------
class Balance:
    def __init__(self, data, civ):
        self.data, self.nation = data, Nation(data, civ)
        self.others = [Nation(data, c) for c in playable(data) if c.lower() != civ.lower()]
        self._pool, self._typical = {}, {}

    @staticmethod
    def trained(nation, cards=False):
        """{unit: (first age, True when it comes only by a card)} of everything a nation trains; an army counts for its soldiers"""
        out = {}
        for u, age in nation.first.items():
            for x in [i for _, i in nation.words.armies[u]] if u in nation.words.armies else [u]:
                out[x] = (min(age, out.get(x, (9,))[0]), False)
        for u, age in nation.extra.items() if cards else ():
            if u not in nation.words.armies and 'abstractartillery' in nation.data.types(u):
                out.setdefault(u, (max(age, int(number(nation.data.units[u].findtext('allowedage'), 0))), True))
        return out

    def pool(self, age):
        """[(job, Fighter, first age, nation)] of the original units that the original nations can have in an age"""
        if age not in self._pool:
            self._pool[age] = out = []
            for nation in self.others:
                for unit, (first, card) in self.trained(nation, True).items():
                    if first <= age and unit not in self.data.new and 'military' in self.data.types(unit) and not self.data.types(unit) & NOT_COMPARED:
                        f = Fighter(nation, unit, age, card)
                        if f.job():
                            out.append((f.job(), f, nation.start.name))
        return self._pool[age]

    def typical(self, job, age):
        """the original unit of a job that most nations train, or None"""
        if (job, age) not in self._typical:
            count = collections.Counter(f.unit for j, f, _ in self.pool(age) if j == job and not f.card)
            best = min(count, key=lambda u: (-count[u], u)) if count else None
            self._typical[job, age] = next((f for j, f, _ in self.pool(age) if j == job and f.unit == best), None)
        return self._typical[job, age]

    def target(self, job, age):
        aim = JOBS[job][1]
        return self.typical(aim, age) if aim in JOBS else {aim}

    def rivals(self, me, job):
        """[(values, Fighter, [nations])]: each original unit once for each set of values it has"""
        found, mine = collections.OrderedDict(), me.x.now('population') or 0
        for j, f, nation in self.pool(me.age):
            other = f.x.now('population') or 0
            if j == job and not (mine and other and not mine / 2 <= other <= mine * 2):
                v = f.values(self.target(job, me.age))
                found.setdefault((f.unit, tuple(v.items())), (v, f, []))[2].append(nation)
        return list(found.values())

    def look(self, unit, age):
        """one unit in one age beside the others: {age, levels, target, units, closest, rows}"""
        me = Fighter(self.nation, unit, age)
        job, target = me.job(), self.target(me.job(), age)
        mine, others = me.values(target), self.rivals(me, job)
        name = lambda f: f.name + ('*' if f.card else '')
        rows = []
        for key, value in mine.items():
            seen = sorted(((v[key], name(f)) for v, f, _ in others if key in v), key=lambda s: s[0])
            if not seen or not (value or seen[-1][0]) or {value, *(v for v, _ in seen)} == {ORDINARY.get(key)}:
                continue
            low_, high = seen[0][0], seen[-1][0]
            edge = 5 if key.endswith('armour') else None     # armour is a share already: 5 points
            mark = 'above all' if value > high + (edge or CLEARLY * abs(high)) else 'below all' if value < low_ - (edge or CLEARLY * abs(low_)) else ''
            rows.append(dict(key=key, label=LABELS[key] % JOBS[job][2] if '%s' in LABELS[key] else LABELS[key], value=value, low=low_, low_units=sorted({s for v, s in seen if v == low_}),
                             middle=plain(round(statistics.median(v for v, _ in seen), 2)), high=high, high_units=sorted({s for v, s in seen if v == high}), mark=mark))
        near = min(others, key=lambda o: sum(o[0].get(k) != v for k, v in mine.items()), default=None)
        closest = near and dict(name=name(near[1]), record=self.record(near[1].unit), nations=len(near[2]),
                                differs={k: [mine[k], near[0].get(k)] for k in mine if k not in ('dps', 'against') and not k.endswith('100') and near[0].get(k) != mine[k]})
        return dict(age=age + 1, levels=[self.nation.words.tech(t) for t in me.levels], target=target.name if isinstance(target, Fighter) else '',
                    units=sorted({name(f) for _, f, _ in others}), closest=closest, rows=rows)

    def record(self, unit):
        return self.data.units[unit].get('name')

    def unit(self, unit, first):
        me = Fighter(self.nation, unit, first)
        job = me.job()
        return dict(name=me.name, record=self.record(unit), job=JOBS[job][0], cost={resource(k): plain(v) for (k,), v in me.x.all('cost').items() if v > 0},
                    limit=plain(me.x.now('limit') or 0), ages=[self.look(unit, a) for a in dict.fromkeys((first, max(first, LATE)))])

    def fights(self):
        """every soldier of the nation against the most common original unit of each job, in Age III with the level of that age; then those original
        units against each other, to compare with"""
        mine = [Fighter(self.nation, unit, max(first, MEETING)) for unit, (first, _) in self.trained(self.nation).items()]
        out = []
        for me in [f for f in mine if f.job() in SOLDIERS] + [f for f in (self.typical(j, MEETING) for j in SOLDIERS) if f is not None]:
            row = []
            for job in SOLDIERS:
                other = self.typical(job, me.age)
                if other is not None:
                    row.append(dict(against=other.name, **{k: dict(zip(('winner', 'left'), (w, plain(round(left, 2))))) for k, (w, left) in
                                                           (('one', fight(me, other)), ('equal', fight(me, other, SPENT)))}))
            out.append(dict(name=me.name, record=self.record(me.unit), original=me.nation is not self.nation, age=me.age + 1, fights=row))
        return out

    def table(self, only=None):
        mine = sorted(self.trained(self.nation).items(), key=lambda x: x[1][0])
        jobs = {u: Fighter(self.nation, u, age).job() for u, (age, _) in mine if 'military' in self.data.types(u) and 'building' not in self.data.types(u)}
        if only and not jobs.get(low(only)):
            raise SystemExit('%r is no soldier, cannon or warship of this nation that can be compared; there are: %s' % (only, ', '.join(self.record(u) for u in jobs if jobs[u])))
        units = [self.unit(u, age) for u, (age, _) in mine if jobs.get(u) and only in (None, u, self.record(u))]
        return dict(format=FORMAT, nation=self.nation.start.name, title=self.data.text(self.nation.start.civ.findtext('displaynameid')) or self.nation.start.name, limits=list(LIMITS),
                    units=units, fights=[] if only else self.fights(), left_out=[] if only else [self.nation.name(u) for u in jobs if not jobs[u]])


# ---- the readable page ------------------------------------------------------------------------------------------------
def outcome(f):
    return 'draw' if not f['winner'] else '%s, %d%% left' % ('wins' if f['winner'] > 0 else 'loses', round(100 * f['left']))


def page(doc):
    names = lambda units: ', '.join(units[:2]) + (' and %d more' % (len(units) - 2) if len(units) > 2 else '')
    out = ['# %s: the balance table' % doc['title'], '', *('- ' + x for x in doc['limits']), '', '## Clearly outside the original units', '']
    for u in doc['units']:
        for look in u['ages']:
            marks = ['%s %s (%s to %s)' % (r['label'], n(r['value']), n(r['low']), n(r['high'])) for r in look['rows'] if r['mark']]
            if marks:
                out.append('- **%s**, Age %s: %s.' % (u['name'], ROMAN[look['age'] - 1], '; '.join(marks)))
    for u in doc['units']:
        out += ['', '## %s' % u['name'], '', '%s. %s%s.' % (u['job'], ' + '.join('%s %s' % (n(v), k) for k, v in u['cost'].items()), ', limit %s' % n(u['limit']) if u['limit'] else '')]
        for look in u['ages']:
            out += ['', '### %s, Age %s%s' % (u['name'], ROMAN[look['age'] - 1], ' with ' + ', '.join(look['levels']) if look['levels'] else ''), '']
            c = look['closest']
            if not c:
                out.append('No original unit with this job in this age.')
                continue
            differs = ', '.join('%s (%s, not %s)' % (LABELS[k].split(',')[0].lower(), n(a), n(b or 0)) for k, (a, b) in c['differs'].items())
            out += ['Closest original unit: %s, %s.' % (c['name'], 'different in ' + differs if differs else 'with the same numbers in this table'),
                    'Compared with %d: %s.' % (len(look['units']), ', '.join(look['units'])), '',
                    '| | %s | lowest | middle | highest | |' % u['name'], '|---|---|---|---|---|---|']
            out += ['| %s | **%s** | %s (%s) | %s | %s (%s) | %s |' % (r['label'], n(r['value']), n(r['low']), names(r['low_units']), n(r['middle']), n(r['high']),
                                                                       names(r['high_units']), r['mark']) for r in look['rows']]
    if doc['fights']:
        heads = [f['against'] for f in max(doc['fights'], key=lambda r: len(r['fights']))['fights']]
        for key, title in (('one', 'One against one'), ('equal', 'Armies of equal cost')):
            out += ['', '## %s, Age III' % title, '', '| | %s |' % ' | '.join(heads), '|---|' + '---|' * len(heads)]
            out += ['| %s | %s |' % (r['name'] + ' (original)' * r['original'], ' | '.join(outcome(f[key]) for f in r['fights'])) for r in doc['fights']]
    if doc['left_out']:
        out += ['', 'Not compared: %s.' % ', '.join(dict.fromkeys(doc['left_out']))]
    return '\n'.join(out) + '\n'


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('civ')
    p.add_argument('--mod', action='append', default=[], help='folder that holds data/, the mod with the highest priority first')
    p.add_argument('--game', help='a folder of plain XML files instead of the installed game (for tests)')
    p.add_argument('--unit', help='one unit only, by its record')
    p.add_argument('--out', help='.md for the readable table, .json for the same facts as data')
    a = p.parse_args(argv)
    sys.stdout.reconfigure(encoding='utf-8')
    for m in a.mod:
        if not (Path(m) / 'data').is_dir():
            p.error('no data folder in %s' % m)
    try:
        data = Data(a.mod, a.game)
    except NoGame as e:
        print('The original game is not on this machine: %s' % e, file=sys.stderr)
        return 2
    if a.civ.lower() not in data.civs:
        p.error('no nation %r in the data' % a.civ)
    doc = Balance(data, a.civ).table(a.unit)
    text = json.dumps(doc, ensure_ascii=False, indent=1) + '\n' if (a.out or '').lower().endswith('.json') else page(doc)
    if a.out:
        Path(a.out).write_bytes(text.encode('utf-8'))
        print('%s: %d units' % (a.out, len(doc['units'])))
    else:
        print(text)
    return 0


if __name__ == '__main__':
    sys.exit(main())
