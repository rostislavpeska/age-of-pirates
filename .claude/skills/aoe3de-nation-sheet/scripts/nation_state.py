"""What a nation really has in each age: its start technology is run like the game runs it, then every age-up.

    start = Start(data, 'SomeCiv')
    unit = start.unit('SomeUnit', age=1)          # its record after every effect up to Age II
    unit.now('hitpoints'), unit.now('rate', 'Gather', 'Tree'), unit.on('RangedAttack')
    start.buttons('SomeUnit', age=1)              # what stands on its panel then, only what this nation can use

How the start runs
- The civ entry names one technology for each age. A technology's effects run in their order; an effect that activates
  another technology runs that one at once, whole, before the next effect.
- A hidden technology ("Shadow", research time 0) fires by itself as soon as it is obtainable and its conditions are met.
- Effects are kept in one list, with the age. A unit's values at an age are its record plus the effects up to that age
  that name the unit or one of its types.

Relativity: Assign sets the value. Absolute adds. BasePercent adds a share of the base value. Percent multiplies the
value as it stands. Override sets the value and the base, so a later BasePercent counts from it.

Not run, because they depend on the match: cards, upgrades the player buys, map triggers, special game modes.
"""
import collections

from nation_data import number

AGES = ('Age0', 'Age1', 'Age2', 'Age3', 'Age4')
ROMAN = ('I', 'II', 'III', 'IV', 'V')

# <effect subtype> -> our name of the value, for values that stand once in a unit's record
PLAIN = {'hitpoints': 'hitpoints', 'buildlimit': 'limit', 'trainpoints': 'train', 'buildpoints': 'build', 'populationcount': 'population',
         'populationcapaddition': 'room', 'maximumvelocity': 'speed', 'los': 'sight', 'allowedage': 'age', 'unitregenrate': 'regen',
         'buildbounty': 'xp', 'bounty': 'worth', 'maximumcontained': 'holds', 'buildingworkrate': 'work',
         'rechargetime': 'charge', 'auxrechargetime': 'auxcharge'}
FIELD = {'hitpoints': 'maxhitpoints', 'limit': 'buildlimit', 'train': 'trainpoints', 'build': 'buildpoints', 'population': 'populationcount',
         'room': 'populationcapaddition', 'speed': 'maxvelocity', 'sight': 'los', 'age': 'allowedage', 'regen': 'unitregenrate', 'xp': 'buildbounty',
         'worth': 'bounty', 'holds': 'maxcontained', 'work': 'buildingworkrate', 'charge': 'rechargetime', 'auxcharge': 'auxrechargetime'}
# values that stand in an action
ACTION = {'damage': 'damage', 'maximumrange': 'maxrange', 'minimumrange': 'minrange', 'rateoffire': 'rof', 'damagearea': 'damagearea', 'damagecap': 'damagecap'}
MARKS = ('chargeaction', 'auxchargeaction', 'basedamagecap')          # yes or no; they stand in the tactics or in the record of the unit
LOOKS = {'updatevisual', 'copyunitportraitandicon', 'copytechicon', 'unithelpoverride', 'setname', 'textoutput', 'textoutputtechname', 'texteffectoutput',
         'sound', 'commandadd', 'commandremove', 'techstatus', 'setage'}


def low(text):
    return (text or '').strip().lower()


def kind_of(effect):
    """the one word that says what an effect does: its subtype for Data effects, else its type"""
    return low(effect.get('subtype')) if low(effect.get('type')) in ('data', 'data2') else low(effect.get('type'))


def targets(effect, kind='protounit'):
    return [low(t.text) for t in effect.findall('target') if low(t.get('type')) == kind and t.text]


class Start:
    def __init__(self, data, civ):
        self.data = data
        self.civ = data.civs[civ.lower()]
        self.name = (self.civ.findtext('name') or '').strip()
        self.status = {name: low(t.findtext('status')) or 'unobtainable' for name, t in data.techs.items()}
        self.history = collections.defaultdict(list)   # technology -> [(age, status)] for every change
        self.log = []                       # [(age, technology, effect)] in the order in which they ran
        self.ran = collections.OrderedDict()  # technology -> age
        self.unknown = collections.OrderedDict()   # conditions that cannot be judged here: technology -> what it asks
        self.age = 0
        self._hidden = [n for n, t in data.techs.items() if self._fires_alone(t)]
        ages = {a.findtext('age').strip(): a.findtext('tech').strip() for a in self.civ.findall('agetech')}
        for self.age, name in enumerate(AGES):
            if name in ages:
                self._run(low(ages[name]))
                self._run_hidden()
        self._by_target = collections.defaultdict(list)
        for i, (age, tech, e) in enumerate(self.log):
            for t in set(targets(e)):
                self._by_target[t].append(i)
        self._units = {}

    # ---- technologies -----------------------------------------------------------------------------------------------
    @staticmethod
    def _fires_alone(tech):
        flags = {low(f.text) for f in tech.findall('flag')}
        cost = any(number(c.text, 0) for c in tech.findall('cost'))
        return 'shadow' in flags and number(tech.findtext('researchpoints')) == 0 and not cost and not flags & {'homecity', 'ageupgrade', 'ypinfinitetech'}

    def conditions(self, name):
        """True, False or None (cannot be judged without a match) for the conditions of a technology"""
        t = self.data.techs.get(low(name))
        found = []
        for c in (list(t.find('prereqs')) if t is not None and t.find('prereqs') is not None else ()):
            if c.tag == 'techstatus':
                found.append(self.status.get(low(c.text), 'unobtainable') == low(c.get('status')))
            elif c.tag == 'specificage':
                found.append(self.age >= AGES.index((c.text or '').strip().capitalize()) if (c.text or '').strip().capitalize() in AGES else None)
            else:
                found.append(None)
        if t is not None and any(low(f.text) == 'orprereqs' for f in t.findall('flag')) and found:
            return True if True in found else None if None in found else False
        return False if False in found else None if None in found else True

    def _run(self, name):
        tech = self.data.techs.get(name)
        if tech is None or self.status.get(name) == 'active':
            return
        self._set(name, 'active')
        self.ran.setdefault(name, self.age)
        for e in tech.findall('effects/effect'):
            self.log.append((self.age, name, e))
            if low(e.get('type')) == 'techstatus':
                other, status = low(e.text), low(e.get('status'))
                if status == 'active':
                    self._run(other)
                elif self.status.get(other) != 'active' or status == 'unobtainable':
                    self._set(other, status)

    def _set(self, name, status):
        self.status[name] = status
        self.history[name].append((self.age, status))

    def _run_hidden(self):
        again = True
        while again:
            again = False
            for name in self._hidden:
                if self.status[name] != 'obtainable':
                    continue
                ready = self.conditions(name)
                if ready:
                    self._run(name)
                    again = True
                elif ready is None and len(self.data.techs[name].findall('effects/effect')):
                    self.unknown[name] = self.age

    def status_at(self, name, age):
        """the status of a technology at an age: 'active', 'obtainable' or 'unobtainable'"""
        t = self.data.techs.get(low(name))
        now = low(t.findtext('status')) if t is not None else ''
        for a, status in self.history.get(low(name), ()):
            now = status if a <= age else now
        return now or 'unobtainable'

    def earliest(self, name):
        """(age, True if a condition stays open) from which the player can research a technology; None if never"""
        t = self.data.techs.get(low(name))
        if t is None:
            return None
        for age in range(len(AGES)):
            if self.status_at(name, age) != 'obtainable':
                continue
            state = []
            for c in (list(t.find('prereqs')) if t.find('prereqs') is not None else ()):
                if c.tag == 'techstatus':
                    ok = self.status_at(c.text, age) == low(c.get('status'))
                    # a technology that the player can research first is a condition the player can meet; a hidden one fires alone or not at all
                    first = low(c.get('status')) == 'active' and self.status_at(c.text, age) == 'obtainable' and low(c.text) not in self._hidden
                    state.append(True if ok else None if first or low(c.text) in self.unknown else False)
                elif c.tag == 'specificage' and (c.text or '').strip().capitalize() in AGES:
                    state.append(age >= AGES.index((c.text or '').strip().capitalize()))
                else:
                    state.append(None)
            either = any(low(f.text) == 'orprereqs' for f in t.findall('flag')) and state
            ok = (True in state or None in state) if either else False not in state
            if ok:
                return age, None in state
        return None

    # ---- units ------------------------------------------------------------------------------------------------------
    def effects_on(self, unit, age, types=None):
        """[(age, technology, effect)] of everything that ran up to an age and names the unit or one of its types"""
        names = {low(unit)} | (self.data.types(unit) if types is None else types)
        found = sorted({i for n in names for i in self._by_target.get(n, ()) if self.log[i][0] <= age})
        return [self.log[i] for i in found if not self._undone(self.log[i][1], age)]

    def _undone(self, tech, age):
        """a few technologies take their effects back when a later age closes them; their flag says so"""
        return self.status_at(tech, age) != 'active' and any(low(f.text) == 'deforceunapplyifactive' for f in self.data.techs[tech].findall('flag'))

    def unit(self, name, age, extra=()):
        """a unit at an age; age -1 is the bare record. extra: technologies on top, for example the one that built a wonder"""
        key = low(name), age, tuple(extra)
        if key not in self._units:
            self._units[key] = Unit(self, low(name), age, tuple(extra)) if low(name) in self.data.units else None
        return self._units[key]

    def player(self, age):
        """[(age, technology, effect)] for the player, not for a unit"""
        return [x for x in self.log if x[0] <= age and any(low(t.get('type')) == 'player' for t in x[2].findall('target'))]

    def names(self, age):
        """{unit or technology: number of the text} for names that the start changes"""
        out = {}
        for a, _, e in self.log:
            if a <= age and low(e.get('type')) == 'setname' and e.get('newname'):
                for key in ('proto', 'tech'):
                    if e.get(key):
                        out[low(e.get(key))] = e.get('newname')
        return out

    def buttons(self, name, age, usable=True, only=None):
        """[(page, column, row, kind, what)]: kind is 'unit', 'tech' or 'command'; only what this nation can use at this age, or all of them.
        only='unit' leaves the other kinds out: a walk over everything that can be trained then takes a fraction of the time"""
        unit = self.unit(name, age)
        if unit is None:
            return []
        out = collections.OrderedDict()
        for tag, kind in (('train', 'unit'), ('tech', 'tech'), ('command', 'command')):
            for b in unit.record.findall(tag) if only in (None, kind) else ():
                out[kind, low(b.text)] = place(b)
        for _, _, e in unit.effects:
            what = low(e.get('type'))
            if what in ('commandadd', 'commandremove'):
                for attribute, kind in (('proto', 'unit'), ('tech', 'tech'), ('command', 'command')):
                    if e.get(attribute) and only in (None, kind):
                        if what == 'commandadd':
                            out[kind, low(e.get(attribute))] = place(e)
                        else:
                            out.pop((kind, low(e.get(attribute))), None)
            elif kind_of(e) == 'addtrain' and only in (None, 'unit'):
                out['unit', low(e.get('unittype'))] = place(e)
        return sorted((at + (kind, what) for (kind, what), at in out.items() if not usable or self._usable(kind, what, age)))

    def _usable(self, kind, what, age):
        if kind == 'unit':
            u = self.unit(what, age)
            return u is not None and u.enabled and u.now('age', default=0) <= age
        if kind == 'tech':
            return self.status_at(what, age) == 'obtainable'
        return True


class NoNation:
    """in the place of Start: Unit(NoNation(data), name, age) is a unit as its record says, without the technologies of a nation"""

    def __init__(self, data):
        self.data = data

    def effects_on(self, *_):
        return []


def place(e):
    return tuple(int(number(e.get(k), 0)) for k in ('page', 'column', 'row'))


class Unit:
    """One unit or building at one age. A value has a name and maybe an action and a target: ('rate', 'gather', 'tree')."""

    def __init__(self, start, name, age, extra=()):
        self.start, self.name, self.age, self.extra = start, name, age, extra
        self.record = r = start.data.units[name]
        self.types = set(start.data.types(name))
        self.base, self.value, self.off = {}, {}, {}
        self.enabled = False
        self.skipped = []                    # effects that change this unit but that this script does not work out
        self.actions = collections.OrderedDict()   # action in lower case -> its element in the tactics file, or None
        self._read()
        self.effects = start.effects_on(name, age, self.types)
        mine = {name} | self.types
        self.effects += [(age, tech, e) for tech in extra for e in start.data.techs[tech].findall('effects/effect') if mine & set(targets(e))]
        for _, tech, e in self.effects:
            self._apply(e, tech)

    # ---- the record -------------------------------------------------------------------------------------------------
    def _set(self, key, value):
        value = number(value)
        if value is not None:
            self.base[key] = self.value[key] = value

    def _read(self):
        r = self.record
        for name, field in FIELD.items():
            self._set((name,), r.findtext(field))
        for c in r.findall('cost'):
            self._set(('cost', low(c.get('resourcetype'))), c.text)
        for a in r.findall('armor'):
            self._set(('armor', low(a.get('type'))), a.get('value'))
        tactics = self.start.data.tactics(r.findtext('tactics'))
        self.tactics = [t for t in tactics.findall('tactic')] if tactics is not None else []
        for a in (tactics.findall('action') if tactics is not None else ()):
            name = low(a.findtext('name'))
            self.actions[name] = a
            self.off[name] = number(a.findtext('active'), 1) == 0
            self._read_action(name, a)
        for a in r.findall('protoaction'):
            name = low(a.findtext('name'))
            self.actions.setdefault(name, None)
            self.off.setdefault(name, False)
            self._read_action(name, a)

    def _read_action(self, name, a):
        for field in (*ACTION.values(), *MARKS):
            if a.find(field) is not None:
                self._set((field, name), a.findtext(field))
        for b in a.findall('damagebonus'):
            self._set(('bonus', name, low(b.get('type'))), b.text)
        for x in a.findall('rate'):
            self._set(('rate', name, low(x.get('type'))) + ((low(x.get('resource')),) if x.get('resource') else ()), x.text)

    # ---- the effects ------------------------------------------------------------------------------------------------
    def _change(self, key, e, new=False):
        amount, how = number(e.get('amount')), low(e.get('relativity'))
        if amount is None:
            return
        if key not in self.value:
            if not new or how not in ('absolute', 'assign', 'override'):
                return                       # a share of nothing stays nothing
            self.value[key] = self.base[key] = 1.0 if key[0] == 'bonus' else 0.0      # no bonus against somebody means full damage, not none
        if how == 'assign':
            self.value[key] = amount
        elif how == 'override':
            self.value[key] = self.base[key] = amount
        elif how == 'basepercent':
            self.value[key] += self.base[key] * (amount - 1)
        elif how == 'percent':
            self.value[key] *= amount
        elif how == 'absolute':
            self.value[key] += amount
        else:
            self.skipped.append(e)

    def _actions(self, e):
        """the actions that an effect means"""
        if e.get('action'):
            return [low(e.get('action'))]
        return list(self.actions)

    def _apply(self, e, tech):
        kind, on = kind_of(e), low(e.get('unittype'))
        if kind in PLAIN:
            self._change((PLAIN[kind],), e, new=PLAIN[kind] in ('limit', 'room', 'regen'))
        elif kind == 'enable':
            self.enabled = number(e.get('amount'), 0) > 0
        elif kind == 'cost':
            self._change(('cost', low(e.get('resource'))), e, new=True)
        elif kind == 'actionenable':
            for a in self._actions(e):
                self.off[a] = number(e.get('amount'), 0) <= 0
        elif kind in ACTION:
            for a in self._actions(e):
                self._change((ACTION[kind], a), e)
        elif kind in ('damageforallhandlogicactions', 'damageforallrangedlogicactions'):
            logic = 'handlogic' if 'hand' in kind else 'rangedlogic'
            for a, x in self.actions.items():
                if x is not None and number(x.findtext(logic), 0):
                    self._change(('damage', a), e)
        elif kind == 'damagebonus':
            for a in self._actions(e):
                if ('damage', a) in self.value:
                    self._change(('bonus', a, on), e, new=True)
        elif kind == 'workrate':
            for a in self._actions(e):
                self._change(('rate', a, on), e, new=bool(e.get('action')))
        elif kind == 'workratespecific':
            for a in self._actions(e):
                self._change(('rate', a, on, low(e.get('resource'))), e, new=bool(e.get('action')))
        elif kind == 'armorspecific':
            self._change(('armor', low(e.get('newtype') or e.get('armortype') or e.get('damagetype'))), e, new=True)
        elif kind == 'setunittype':
            (self.types.add if number(e.get('amount'), 0) > 0 else self.types.discard)(on)
        elif kind == 'actionadd':
            self.actions.setdefault(low(e.get('action')), None)
            self.off.setdefault(low(e.get('action')), False)
        elif kind not in LOOKS and kind != 'addtrain':
            self.skipped.append(e)

    # ---- questions --------------------------------------------------------------------------------------------------
    def now(self, *key, default=None):
        return self.value.get(tuple(low(k) for k in key), default)

    def before(self, *key, default=None):
        return self.base.get(tuple(low(k) for k in key), default)

    def on(self, action):
        return low(action) in self.actions and not self.off.get(low(action), False)

    def is_a(self, *types):
        return bool(self.types & {low(t) for t in types})

    def all(self, kind):
        """{rest of the name: value} of every value of a kind, for example all('cost') or all('rate')"""
        return {k[1:]: v for k, v in self.value.items() if k[0] == kind}
