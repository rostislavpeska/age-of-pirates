"""Effects, attacks and abilities in short plain English. Made from the data, never from the game's own descriptions.

A sentence about an ability always carries its conditions: inside units, stance, target, age. A sentence about an effect
leaves out what this nation does not have; when nothing is left it says so.

An effect or ability of a kind that is not worked out is named in plain words and kept in `Words.loose`, so the sheet
can list it instead of hiding it. To teach the script a new kind: add it here, then a line to tests/test_nation_sheet.py.
"""
import collections
import re

from nation_data import number
from nation_state import ROMAN, Unit, kind_of, low, targets

RES = {'trade': 'export', 'gold': 'coin', 'xp': 'XP', 'ships': 'shipment'}

# types of units in plain words; a type that is not here is written with the names of the nation's units that have it
TYPES = {
    'abstractvillager': 'villagers', 'logicaltypelandeconomy': 'everybody who gathers on land', 'logicaltypeaffectedbyvillagerupgrades': 'everybody who gathers on land',
    'affectedbyvillagerupgrades': 'everybody who gathers on land',
    'abstractinfantry': 'infantry', 'abstractcavalry': 'cavalry', 'abstractartillery': 'artillery', 'abstracthandinfantry': 'hand infantry',
    'abstractrangedinfantry': 'ranged infantry', 'abstracthandcavalry': 'hand cavalry', 'abstractrangedcavalry': 'ranged cavalry',
    'abstractlightinfantry': 'light infantry', 'abstractheavyinfantry': 'heavy infantry', 'abstractlightcavalry': 'light cavalry',
    'abstractheavycavalry': 'heavy cavalry', 'abstractsiegetrooper': 'siege troops', 'abstractwarship': 'warships', 'ship': 'ships',
    'abstractfishingboat': 'fishing boats', 'building': 'buildings', 'buildingclass': 'buildings', 'abstractwonder': 'wonders', 'abstractwall': 'walls',
    'military': 'the military', 'logicaltypelandmilitary': 'land soldiers', 'unit': 'all units', 'hero': 'heroes', 'herdable': 'herd animals',
    'huntable': 'animals to hunt', 'guardian': 'treasure guardians', 'mercenary': 'mercenaries', 'abstractpet': 'pets', 'abstractwagon': 'wagons',
    'abstractnativewarrior': 'native warriors', 'healed': 'wounded units', 'logicaltypegarrisoninships': 'land units', 'abstractconsulateunit': 'consulate soldiers', 'all': 'everything', 'tree': 'trees', 'abstractmine': 'mines',
    'abstractberrybush': 'berry bushes', 'abstractfish': 'fish', 'abstractwhale': 'whales', 'abstractresourcecrate': 'crates', 'defishinghole': 'fishing holes',
    'defurtrade': 'fur trade posts', 'logicaltypebuildingsnotwalls': 'buildings but not walls', 'logicaltypeshipsandbuildings': 'ships and buildings',
    'abstractbannerarmy': 'armies', 'economic': 'economic units', 'logicaltyperangedunitsattack': 'units and buildings', 'abstractdock': 'docks',
    'abstracthouse': 'houses', 'abstractconsulatesiegefortress': 'consulate artillery', 'abstractconsulatesiegeindustrial': 'consulate artillery',
    'abstractconsulateunitcolonial': 'consulate soldiers', 'abstractgunpowdertrooper': 'gunpowder soldiers', 'waterguardian': 'treasure guardians on water',
    'abstractoutpost': 'outposts', 'abstractfort': 'forts', 'upgradetech': 'upgrades of units', 'abstractcoyoteman': 'coyote soldiers', 'homecity': 'home city cards',
    'ypconsulateimprovement': 'consulate technologies',
    'abstractoutlaw': 'outlaws', 'abstractskirmisher': 'skirmishers', 'abstractpikeman': 'pikemen', 'merctype2': 'spies and assassins', 'abstractelephant': 'elephants',
    'abstractsubmarine': 'submarines', 'abstractpirateship': 'pirate ships', 'abstractlegendaryship': 'legendary ships', 'abstractarmoredtrain': 'armoured trains',
    'abstractbank': 'banks', 'abstractmountainmonastery': 'mountain monasteries', 'abstractunderwaterbuilding': 'underwater buildings',
}
# what lies on a map, with the word for it; everything else a villager gathers from must be a building of the nation
ON_THE_MAP = ('huntable', 'herdable', 'abstractberrybush', 'tree', 'abstractmine', 'abstractresourcecrate', 'defurtrade', 'defishinghole', 'abstractfish', 'abstractwhale')

# groups of technologies by their flag; None says nothing worth a word
FLAGS = {'ypmonasterytech': 'monastery upgrades', 'ypconsulateimprovement': 'consulate technologies', 'ypnativeimprovement': 'native upgrades',
         'ypconsulateimprovementimperial': 'consulate technologies of the last age', 'homecity': 'home city cards', 'shadow': None}
# what comes from the map: an effect on it counts for every nation
FROM_THE_MAP = ('abstractnativewarrior', 'herdable', 'ypnativeimprovement')

STAT = {'hitpoints': 'hitpoints', 'trainpoints': 'training time', 'buildpoints': 'building time', 'researchpoints': 'research time', 'cost': 'cost',
        'maximumvelocity': 'speed', 'maximumrange': 'range', 'los': 'sight', 'buildlimit': 'limit', 'damagearea': 'damage area',
        'populationcapaddition': 'population room', 'buildbounty': 'experience for building', 'bounty': 'experience for killing it', 'populationcount': 'population it takes',
        'rateoffire': 'time between attacks', 'allowedage': 'earliest age', 'unitregenrate': 'healing by itself', 'armorspecific': 'armour', 'armor': 'armour',
        'buildingworkrate': 'work speed', 'maximumcontained': 'units it can hold', 'inventoryamount': 'content', 'carrycapacity': 'load',
        'damageforallhandlogicactions': 'hand damage', 'damageforallrangedlogicactions': 'ranged damage', 'conversionresistance': 'resistance to conversion'}
SILENT = {'updatevisual', 'copyunitportraitandicon', 'copytechicon', 'unithelpoverride', 'setname', 'textoutput', 'textoutputtechname', 'texteffectoutput',
          'sound', 'setage', 'setunittype', 'displayedrange', 'setcivrelation', 'attackpriority', 'initialresource', 'forbidtech', 'replaceunit', 'uiaction'}
POWER = 0.5                                      # seconds: no unit attacks this fast by itself; the shots of a power are 0.05 seconds apart
# auras: what the action changes
AURA = {'gatherrate': 'gather', 'buildrate': 'build', 'autogatherrate': 'trickle', 'damage': 'damage', 'maxhp': 'hitpoints', 'basehp': 'hitpoints', 'speed': 'speed',
        'trainrate': 'train', 'workrate': 'work', 'rof': 'time between attacks', 'los': 'sight', 'armor': 'armour'}
# settings of the engine without a meaning for the player; they stand in the list of what is not worked out
ENGINE = {'enabletraderoutelos', 'minimumresourcetricklerate', 'maximumresourcetricklerate', 'techcostabsolutebountyrate'}
PASSIVE = {'discover', 'boatmanager', 'nowork', 'modifygather', 'autoconvert', 'garrison', 'transport', 'maintainformation', 'unittransform', 'hunting', 'gather',
           'build', 'swarm', 'dropsite', 'repair'}                # nothing to tell, or told in the tables of the sheet


def n(value):
    """a number as a person writes it"""
    value = round(float(value), 3)
    return str(int(value)) if value == int(value) else ('%.3f' % value).rstrip('0').rstrip('.')


def join(words, most=None, last=' and '):
    words = list(dict.fromkeys(w for w in words if w))
    if most and len(words) > most:
        return ', '.join(words[:most]) + ' and %d more' % (len(words) - most)
    return ', '.join(words[:-1]) + last + words[-1] if len(words) > 1 else ''.join(words)


def pretty(name):
    name = re.sub(r'^(yp|YP|xp|de|DE|zp|ZP)?(LogicalType|Abstract)?(yp|YP|xp|de|DE|zp|ZP)?(?=[A-Z])', '', name or '')
    return re.sub(r'(?<=[a-z])(?=[A-Z0-9])', ' ', name)


def capital(text):
    return text[:1].upper() + text[1:]


def resource(name):
    return RES.get(low(name), low(name))


def change(e):
    amount, how = number(e.get('amount')), low(e.get('relativity'))
    if amount is None:
        return ''
    if how == 'percent' and amount > 0:
        return '×%s' % n(amount)             # of the value as it stands, not of the base
    if how in ('basepercent', 'percent'):
        return '%+d%%' % round((amount - 1) * 100) if abs((amount - 1) * 100 - round((amount - 1) * 100)) < .05 else '%+.1f%%' % ((amount - 1) * 100)
    if how in ('assign', 'override'):
        return 'set to %s' % n(amount)
    return ('+' if amount >= 0 else '') + n(amount)


def slash(texts):
    """'9 damage', '12 damage' -> '9 / 12 damage' when the texts differ in one number only, else None"""
    parts = [re.split(r'((?<![\w.])[-+×]?\d+(?:\.\d+)?%?)', t) for t in texts]
    if len({len(p) for p in parts}) != 1 or any(p[0::2] != parts[0][0::2] for p in parts):
        return None
    other = [i for i in range(1, len(parts[0]), 2) if len({p[i] for p in parts}) > 1]
    if len(other) > 1:
        return None
    return ''.join(' / '.join(p[i] for p in parts) if i in other else parts[0][i] for i in range(len(parts[0])))


def times(text):
    return {'1': 'once', '2': 'twice', '-1': 'no limit'}.get(text, text + ' times')


class Words:
    def __init__(self, start, have=()):
        self.start, self.data = start, start.data
        self.have, self.twice = set(have), {}   # every unit this nation can get, in lower case
        self.gets = set()                    # every technology this nation can get, in lower case
        self.renamed = start.names(0)
        self.loose = collections.OrderedDict()   # kinds that are only named, not worked out -> one example
        self.armies = {}
        for block in start.civ.findall('multipleblocktrain'):
            self.armies[low(block.findtext('multipleblockunit'))] = list(zip([number(c.text, 1) for c in block.findall('unitcounts/count')],
                                                                             [low(u.text) for u in block.findall('units/unit')]))

    # ---- names ------------------------------------------------------------------------------------------------------
    def unit(self, name):
        u = self.data.units.get(low(name))
        text = self._plain(low(name)) or pretty(u.get('name') if u is not None else name)
        kinds = self.twice.get(text, ())
        return text + (' (wonder)' if 'abstractwonder' in self.data.types(name) else ' (building)') if len(kinds) > 1 and 'building' in self.data.types(name) else text

    def _plain(self, name):
        u = self.data.units.get(name)
        return self.data.text(self.renamed.get(name) or u.findtext('displaynameid')) if u is not None else ''

    def settle(self, have):
        """say what the nation can get; a wonder and a building of the same name are told apart from here on"""
        self.have, self.twice = set(have), collections.defaultdict(set)
        for u in self.have:
            if 'building' in self.data.types(u):
                self.twice[self._plain(u)].add('abstractwonder' in self.data.types(u))

    def tech(self, name):
        t = self.data.techs.get(low(name))
        text = self.data.text(self.renamed.get(low(name)) or (t.findtext('displaynameid') if t is not None else '')) if t is not None else ''
        return text or pretty(t.get('name') if t is not None else name)

    def has_name(self, tech):
        t = self.data.techs.get(low(tech))
        return t is not None and bool(self.data.text(t.findtext('displaynameid')))

    def members(self, name):
        """the nation's units that a unit name or a type means"""
        name = low(name)
        if name in self.data.units:
            return [name] if name in self.have else []
        return [u for u in sorted(self.have) if name in self.data.types(u) and u not in self.armies]

    def who(self, name):
        """the target of an effect in plain words, or '' when this nation has nothing of the kind"""
        name = low(name)
        members = self.members(name)
        if name in FROM_THE_MAP:
            return TYPES[name]
        if not members:
            return ''
        if name in self.data.units:
            return self.unit(name)
        names = list(dict.fromkeys(self.unit(m) for m in members))
        if name in TYPES and len(names) > 1:
            return TYPES[name]
        return join(names, 5)

    def enemy(self, name):
        """a target that need not belong to the nation: what an attack hits, what a rate works on"""
        name = low(name)
        return TYPES.get(name) or (self.unit(name) if name in self.data.units else pretty(self._cased(name)).lower())

    def _cased(self, name):
        """a type is compared in lower case; its record gives back the capitals"""
        if not hasattr(self, '_cases'):
            self._cases = {low(t.text): t.text.strip() for u in self.data.units.values() for t in u.findall('unittype') if t.text}
        return self._cases.get(name, name)

    def source(self, name):
        """what a gatherer takes from, or '' when neither a map nor this nation has it"""
        name = low(name)
        if name in ON_THE_MAP:
            return TYPES[name]
        members = [m for m in self.members(name) if 'building' in self.data.types(m) or 'resource' in self.data.types(m)]
        return join([self.unit(m) for m in members], 3) if members else ''

    def cost(self, element):
        """the price in a record"""
        return ' + '.join('%s %s' % (n(c.text), resource(c.get('resourcetype'))) for c in element.findall('cost') if number(c.text, 0))

    def price(self, unit):
        order = ['food', 'wood', 'gold', 'trade', 'influence']
        costs = {k[0]: v for k, v in unit.all('cost').items() if v > 0}
        return ' + '.join('%s %s' % (n(costs[k]), resource(k)) for k in sorted(costs, key=lambda k: order.index(k) if k in order else 9)) or 'free'

    def army(self, name):
        """'3 Spearman and 2 Musketeer' for an army that is trained as one, else ''"""
        return join(['%s %s' % (n(c), self.unit(u)) for c, u in self.armies.get(low(name), ())])

    # ---- attacks and abilities --------------------------------------------------------------------------------------
    @staticmethod
    def logic(unit, action):
        """'building', 'ranged' or 'hand' for an attack, '' for anything else"""
        x = unit.actions.get(low(action))
        if x is None:
            return ''
        kind = low(x.findtext('type'))
        if 'attack' not in kind or not number(x.findtext('attackaction'), 1):
            return ''
        on = {k[2] for k in unit.value if k[0] == 'rate' and k[1] == low(action)}
        if on and all('building' in t or t in ('abstractwall', 'abstractwonder') for t in on):
            return 'building'
        return 'hand' if number(x.findtext('handlogic'), 0) else 'ranged'

    def attack(self, unit, action):
        """the numbers of one attack"""
        x, a = unit.actions.get(low(action)), low(action)
        damage = unit.now('damage', a)
        if damage is None:
            return ''
        parts = ['%s damage' % n(damage)]
        reach = unit.now('maxrange', a)
        if reach and reach > 6:
            least = unit.now('minrange', a)
            parts.append('range %s' % n(reach) + (' (not closer than %s)' % n(least) if least and least > 2 else ''))
        parts += self.pace(unit, a)
        if unit.now('damagearea', a):
            parts.append('hits an area of %s' % n(unit.now('damagearea', a)))
        if self.charge(unit, a) and unit.now('damagecap', a) and unit.before('damage', a):
            parts.append('at most %s times its damage in all' % n(round(unit.now('damagecap', a) / unit.before('damage', a), 1))    # the limit grows with the damage
                         + (' (bonuses not counted)' if unit.now('basedamagecap', a) else ''))
        shots = self.shots(unit, a)
        if shots > 1:
            parts.append('shown with %s shots' % n(shots))
        bonus = collections.OrderedDict()
        for (act, on), v in sorted(unit.all('bonus').items()):
            if act == a and v != 1:
                bonus.setdefault(v, []).append(self.enemy(on))
        for v in sorted(bonus, reverse=True):
            parts.append('×%s against %s' % (n(v), join(bonus[v], 6)))
        return ', '.join(parts)

    @staticmethod
    def charge(unit, action):
        """'' for a normal attack. Else the name of the charge it waits for: a unit has one, and sometimes a second one"""
        return 'auxcharge' if unit.now('auxchargeaction', action) else 'charge' if unit.now('chargeaction', action) else ''

    def pace(self, unit, action):
        """how often an attack comes, as parts of a sentence"""
        every, charge = unit.now('rof', action), self.charge(unit, action)
        parts = ['every %s s' % n(every)] if every else []
        if not charge:
            return parts
        lasts = number(unit.record.findtext(charge + 'usagetime'), 0)
        parts = parts + ['for %s s' % n(lasts)] if every and lasts > every else []
        x = unit.record.find('auxrecharge' if charge == 'auxcharge' else 'recharge')
        if unit.now(charge):
            parts.append('ready again after %s s' % n(unit.now(charge)))
        elif x is not None and number(x.text):
            word = {'kills': ' kill', 'attacks': ' hit', 'damage': ' damage'}.get(low(x.get('type')), ' s')
            parts.append('ready again after %s%s' % (n(number(x.text)), word + 's' * (word in (' kill', ' hit') and number(x.text) != 1)))
        return parts

    def charged(self, unit, action):
        """one sentence about an attack that has to charge first, with the name the game shows"""
        x = unit.actions[action]
        name = re.sub(r' *\((attack|charged)\)', '', self.data.text(x.find('name').get('stringid')) if x is not None else '', flags=re.I)
        return 'Charged attack%s: %s' % (' (%s)' % name if name else '', self.attack(unit, action))

    @staticmethod
    def shots(unit, action):
        """how many shots one attack has; each of them does the full damage"""
        x = unit.actions.get(action)
        return x is not None and number(x.findtext('displayednumberprojectiles'), 1) or 1

    @staticmethod
    def stances(unit, action):
        """(the stances that are open at this age and use the action, True if the first open stance is one of them)"""
        opened = []
        for t in unit.tactics:
            name = (t.text or '').strip()
            state = number(t.findtext('active'), 1) > 0
            for _, _, e in unit.effects:
                if kind_of(e) == 'tacticenable' and low(e.get('tactic')) == low(name):
                    state = number(e.get('amount'), 0) > 0
            if state and number(t.findtext('agerequirement'), 0) <= unit.age:
                opened.append((name, {low(x.text) for x in t.findall('action')}))
        using = [name for name, actions in opened if low(action) in actions]
        return using, bool(opened) and low(action) in opened[0][1], len(opened)

    @classmethod
    def own_attacks(cls, unit):
        """{'ranged': action, 'hand': action, 'building': action}: the normal attacks of a unit. Of each kind the one with the highest priority in the first
        of its stances that has one. No normal attack is one that works only against treasure guardians, one that has to charge first, and the shots of a
        power, which the data repeat every 0.05 seconds (a broadside, a ram)."""
        def special(a):
            return (unit.now('rof', a) or 1) < POWER or {k[2] for k in unit.value if k[:2] == ('rate', a)} == {'guardian'} or cls.charge(unit, a)
        order, out = [(t.text or '').strip() for t in unit.tactics], {}
        for logic in ('ranged', 'hand', 'building'):
            using = [(a, cls.stances(unit, a)[0]) for a in unit.actions if cls.logic(unit, a) == logic and unit.on(a)]
            using = [(a, names[0]) for a, names in using if names and not special(a)]
            if using:
                out[logic] = min(using, key=lambda x: (order.index(x[1]), -cls.priority(unit, x[1], x[0])))[0]
        return out

    @classmethod
    def charged_attacks(cls, unit):
        """[action]: the attacks that have to charge first, in the first stance that has one; the highest priority first"""
        order = [(t.text or '').strip() for t in unit.tactics]
        using = [(cls.stances(unit, a)[0], a) for a in unit.actions if cls.charge(unit, a) and unit.on(a) and unit.now('damage', a)]
        using = sorted((order.index(names[0]), -cls.priority(unit, names[0], a), a) for names, a in using if names)
        return [a for stance, _, a in using if stance == using[0][0]]

    @staticmethod
    def priority(unit, stance, action):
        for t in unit.tactics:
            if (t.text or '').strip() == stance:
                for x in t.findall('action'):
                    if low(x.text) == action:
                        return number(x.get('priority'), 0)
        return 0

    def stance_name(self, unit, stance):
        for t in unit.tactics:
            if low(t.text) == low(stance):
                command = self.data.commands.get(low(t.findtext('protounitcommand')))
                if command is not None:
                    for field in ('displaynameid', 'rollovertextid'):
                        text = self.data.text(command.findtext(field))
                        if text:
                            return re.sub(r'^Configure (?:.*? )?to (?:produce|have) (?:the |an? )?', '', re.split(r'[.:(]', text)[0].strip())
        return pretty(stance)

    def ability(self, unit, action, forced=False):
        """one sentence about what an action does and under which conditions; '' when it does nothing for this nation"""
        a, x = low(action), unit.actions.get(low(action))
        if x is None or not (unit.on(a) or forced):
            return ''
        using, first, _ = self.stances(unit, a)
        if not using:
            return ''                        # no stance uses it: the engine never starts it
        kind = low(x.findtext('type'))
        if kind in PASSIVE:
            return ''
        rates = {k[1:]: v for k, v in unit.all('rate').items() if k[0] == a}
        limits = []
        if number(x.findtext('activeifcontainsunits'), 0):
            limits.append('only while units are inside')
        if x.findtext('civtype') is not None or x.findtext('subciv') is not None or x.findtext('subcivtype') is not None:
            return ''                        # for another kind of nation or for a native tribe on the map
        if number(x.findtext('singleuse'), 0) and kind in ('spawn', 'maintain'):
            limits.append('once')
        if number(x.findtext('donotautogatherunlessgathering'), 0):
            limits.append('only while gathering')
        if number(x.findtext('scalebycontainedunits'), 0):
            cap = number(x.findtext('damagefactorcap'))
            limits.append('the damage counts once for each unit inside' + (', at most %s times' % n(cap) if cap else ''))
        if not first:
            limits.append('only when set to %s' % join([self.stance_name(unit, s) for s in using], 3, ' or '))
        text = self._deed(unit, a, x, kind, rates)
        if not text:
            return ''
        return text + (': ' + ', '.join(limits) if limits else '')

    def _deed(self, unit, a, x, kind, rates):
        if self.logic(unit, a):
            on = {t[0] for t in rates} - {'unit', 'all', 'logicaltyperangedunitsattack', 'military', 'economic', 'logicaltypehandunitsattack'}
            numbers = self.attack(unit, a)
            if not numbers:
                return ''
            if self.logic(unit, a) == 'building' or (len(rates) == 1 and on):
                return 'Attacks %s (%s)' % (join([self.enemy(t) for t in on], 3), numbers)
            return ('Shoots (%s)' if self.logic(unit, a) == 'ranged' else 'Strikes (%s)') % numbers
        if kind == 'autogather':
            made = join(['%s %s' % (n(v), resource(t[-1])) for t, v in rates.items() if v])
            own = number(x.findtext('addresourcestoinventory'), 0)
            return ('Fattens by itself, %s per second' if own else 'Makes %s per second') % made if made else ''
        if kind == 'heal':
            made = join(['%s %s hitpoints per second' % (self.enemy(t[0]), n(v)) for t, v in rates.items() if v])
            reach = unit.now('maxrange', a)
            return 'Heals %s' % made + (' within %s' % n(reach) if reach else '') if made else ''
        if kind in ('autorangedmodify', 'likebonus', 'containbonus'):
            return self._aura(unit, a, x, rates)
        if kind == 'dancebonus' and low(x.findtext('dancebonustype')) == 'unitspawn':
            made = low(x.findtext('modifyprotoid'))
            u = self.start.unit(made, unit.age, unit.extra)
            each = self.army(made) or '1 ' + self.unit(made)
            return 'Trains %s by itself, again and again, every %s s' % (each, n(u.now('train', default=0))) if u is not None else ''
        if kind in ('spawn', 'maintain'):
            made = join(['%s %s' % (n(v), self.unit(t[0])) for t, v in rates.items() if v and t[0] in self.have])
            return 'Brings %s' % made if made else ''
        if kind == 'stealth':
            return 'Can hide'
        if kind == 'stunattack':
            return ''                        # told with the powers of the unit
        self.loose.setdefault('ability of the kind "%s"' % kind, '%s of %s' % (pretty(x.findtext('name')), self.unit(unit.name)))
        return ''

    def _aura(self, unit, a, x, rates):
        kind = low(x.findtext('modifytype'))
        whom = low(x.findtext('modifyabstracttype') or x.findtext('modifyprotoid'))
        enemy = number(x.findtext('targetenemy'), 0)
        if low(x.findtext('type')) == 'likebonus':
            near = join([self.who(t[0]) for t, v in rates.items() if v and self.members(t[0])], 3)
            if not near:
                return ''
            cap, base = number(x.findtext('modifyratecap')), number(x.findtext('modifybase'), 1)
            self.loose.setdefault('ability of the kind "likebonus"', '%s of %s' % (pretty(x.findtext('name')), self.unit(unit.name)))
            return 'Gets more %s from %s next to it%s' % (AURA.get(kind, pretty(kind)), near, ' (×%s to ×%s)' % (n(base), n(cap)) if cap else '')
        if not self.who(whom) if not enemy else whom in self.data.units:
            if enemy:
                self.loose.setdefault('ability against one unit of another nation', '%s of %s' % (pretty(x.findtext('name')), self.unit(unit.name)))
            return ''
        many, more, base = (number(x.findtext(f)) for f in ('modifymultiplier', 'modifyamount', 'modifybase'))
        if many not in (None, 1):
            value = '%+d%%' % round((many - 1) * 100)
        elif more:
            value = ('+' if more > 0 else '') + n(more)
        else:
            return ''
        reach = unit.now('maxrange', a)
        who = ('enemy ' if enemy else '') + (self.enemy(whom) if enemy else self.who(whom))
        return '%s %s: %s %s' % (capital(who), 'within %s' % n(reach) if reach else 'everywhere', AURA.get(kind, pretty(kind)), value)

    def abilities(self, unit, skip_logic=()):
        """{action: sentence} for everything that works at the unit's age"""
        out = collections.OrderedDict()
        for a in unit.actions:
            if self.logic(unit, a) in skip_logic and self.logic(unit, a):
                continue
            text = self.ability(unit, a)
            if text and text not in out.values():
                out[a] = text
        return out

    def powers(self, name):
        """[sentence] for the powers in the ability files"""
        out = []
        for source in ('data/abilities/abilities.xml',):
            for root in self._ability_files(source):
                for block in root.iter(low(name)):
                    for p in block.findall('ability'):
                        out.append(self._power(p))
        return [x for x in dict.fromkeys(out) if x]

    def _ability_files(self, path):
        if not hasattr(self, '_abilities'):
            from nation_data import parse
            self._abilities, self._powers = [], {}
            for source in self.data.mods + [self.data.game]:
                for name in (path, path.replace('abilities.xml', 'abilitymods.xml')):
                    raw = source.read(name)
                    if raw is not None:
                        self._abilities.append(parse(raw))
                for name in ('data/abilities/powers.xml', 'data/abilities/powermods.xml'):
                    raw = source.read(name)
                    for p in (parse(raw).iter('power') if raw is not None else ()):
                        self._powers.setdefault(low(p.get('name')), p)
        return self._abilities

    def _power(self, p):
        name = low(p.text)
        record = self._powers.get(name)
        if low(p.findtext('nevershowingrid')) == 'true' or p.findtext('subciv'):
            return ''                        # a helper without a button, or the power of a native tribe on the map
        if p.findtext('tech') and self.start.status_at(p.findtext('tech'), 4) != 'active' and low(p.findtext('tech')) not in self.gets:
            return ''                        # the nation cannot get what it needs
        text = (self.data.text(record.findtext('displaynameid')) if record is not None else '') or pretty((p.text or '').strip())
        limits = []
        if number(p.findtext('rof')):
            limits.append('again after %s s' % n(p.findtext('rof')))
        if p.findtext('tech'):
            tech = p.findtext('tech')
            if low(tech) in AGE_TECHS:
                limits.append('from Age %s' % AGE_TECHS[low(tech)])
            elif self.start.status_at(tech, 0) != 'active':
                limits.append('only with %s' % self.tech(tech))
        return text + (' (%s)' % ', '.join(limits) if limits else '')

    # ---- effects ----------------------------------------------------------------------------------------------------
    def effects(self, tech):
        t = self.data.techs.get(low(tech))
        return t.findall('effects/effect') if t is not None else []

    def true(self, tech, age):
        """the game's "if this technology is obtainable": it also counts when it is active"""
        return self.start.status_at(tech, age) in ('obtainable', 'active')

    def lines(self, effects, age=0, seen=()):
        """[sentence] for a list of effects, one sentence for each unit or building they touch"""
        sent, by_unit, single, others = collections.OrderedDict(), collections.OrderedDict(), collections.OrderedDict(), False

        def tell(head, text):
            if text and text not in single.setdefault(head, []):
                single[head].append(text)

        for e in effects:
            kind = kind_of(e)
            if kind in SILENT:
                continue
            if kind in ENGINE:
                self.loose.setdefault('setting "%s"' % e.get('subtype'), change(e))
                continue
            whom = targets(e)
            if kind.startswith('freehomecityunit'):
                self._sends(kind, e, age, sent, tell)
                continue
            if kind.startswith('resource') and kind != 'resourcetricklerate' and kind != 'resourceexchange':
                self._gives(kind, e, age, tell)
                continue
            if kind == 'resourcetricklerate':
                tell('trickle', '%s %s' % (change(e), resource(e.get('resource'))))
                continue
            if kind == 'techstatus':
                self._status(e, age, seen, tell)
                continue
            if kind == 'enable':
                for t in whom:
                    if t in self.data.units:
                        army = self.army(t) if self.army(t) != '1 ' + self.unit(t) and number(e.get('amount'), 0) > 0 else ''
                        tell('Unlocks' if number(e.get('amount'), 0) > 0 else 'Takes away', self.unit(t) + (' (%s)' % army if army else ''))
                continue
            if kind in ('commandadd', 'addtrain'):
                self._button(e, whom, tell)
                continue
            if kind == 'commandremove':
                continue
            techs = [t for t in e.findall('target') if low(t.get('type')).startswith('tech')]
            if low(e.get('type')) not in ('data', 'data2') or not whom and not techs:
                self._player(kind, e, tell)
                continue
            for t in techs:
                names = self._technologies(t)
                text = self._stat(kind, e, '', True, age) if names else None
                for name in names or () if text else ():
                    by_unit.setdefault(name, []).append(text)
                others = others or names == []
            for t in whom:
                names = [self.who(t)] if self.who(t) else []
                if names and e.get('action') and t not in self.data.units and self.members(t) and kind != 'actionadd' and not kind.startswith('workrate'):
                    able = [m for m in self.members(t) if low(e.get('action')) in self.start.unit(m, 4).actions]
                    if len(able) < len(self.members(t)):
                        names = list(dict.fromkeys(self.unit(m) for m in able))      # only some of the kind have this action
                text = self._stat(kind, e, t, False, age) if names else None
                if text is None:
                    others = True
                for name in names if text else ():
                    by_unit.setdefault(name, []).append(text)
        out = []
        if sent:
            out.append('Sends ' + join(['%s %s%s' % (n(v), self.unit(u), self.content(u, v)) for u, v in sent.items()]))
        same = collections.OrderedDict()
        for name, texts in by_unit.items():
            same.setdefault(tuple(self._merge(list(dict.fromkeys(texts)))), []).append(name)
        for texts, names in same.items():
            out.append('%s: %s' % (capital(join(names, 6)), ('; ' if any(', ' in t or ': ' in t for t in texts) else ', ').join(texts)))
        for head, texts in single.items():
            if head == 'trickle':
                out.append('Every second: ' + join(texts))
            elif head == '':
                out += texts
            else:
                out.append('%s: %s' % (head, join(texts, 8)))
        if not out and others:
            out.append(NOTHING)
        return out

    def _technologies(self, target):
        """names of the technologies a target means, [] when the nation cannot get them, None for hidden ones"""
        kind, name = low(target.get('type')), low(target.text)
        if kind == 'tech':
            return [self.tech(name)] if name in self.gets else []
        if kind == 'techall':
            return ['all technologies']
        if kind == 'techwithflag':
            if name in FROM_THE_MAP:
                return [FLAGS[name]]
            if name in FLAGS and FLAGS[name] is None:
                return None
            found = [t for t in self.data.techs if t in self.gets and any(low(f.text) == name for f in self.data.techs[t].findall('flag'))]
            if name in FLAGS:
                return [FLAGS[name]] if found else []
            return [self.tech(t) for t in found]
        return ['technologies of the kind "%s"' % pretty((target.text or '').strip())]

    def content(self, unit, amount=1):
        """' (300 food)' for crates"""
        if 'abstractresourcecrate' not in self.data.types(unit):
            return ''
        inside = ['%s %s' % (n(number(r.text, 0) * amount), resource(r.get('resourcetype'))) for r in self.data.units[unit].findall('initialresource') if number(r.text, 0)]
        return ' (%s)' % join(inside) if inside else ''

    def _sends(self, kind, e, age, sent, tell):
        pairs = [(e.get('amount'), e.get('unittype'))]
        if kind == 'freehomecityunitshipped':
            pairs.append((e.get('amount2'), e.get('unittype2')))
        elif kind == 'freehomecityunitiftechobtainable':
            if not self.true(e.get('tech'), age):
                return
        elif kind in ('freehomecityunitiftechactive', 'freehomecityunitbytechactivecount'):
            if self.start.status_at(e.get('tech'), age) != 'active':
                return
        elif kind == 'freehomecityunitbyunitcount':
            each = self.who(e.get('counttype')) or self.enemy(e.get('counttype'))
            many = number(e.get('amount'), 0)
            group = round(1 / many) if 0 < many < 1 and abs(1 / many - round(1 / many)) < .02 else 1
            tell('', 'Sends %s %s for %s the player has: %s' % (n(many * group) if group == 1 else '1', self.unit(e.get('unittype')),
                                                                'each of these' if group == 1 else 'every %d of these' % group, each))
            return
        elif kind != 'freehomecityunit':
            self.loose.setdefault('effect "%s"' % e.get('subtype'), self.unit(e.get('unittype')))
            tell('', 'Sends %s under a condition' % self.unit(e.get('unittype')))
            return
        for amount, unit in pairs:
            if unit and number(amount, 0):
                sent[low(unit)] = sent.get(low(unit), 0) + number(amount)

    def _gives(self, kind, e, age, tell):
        text = '%s %s' % (n(number(e.get('amount'), 0)), resource(e.get('resource')))
        if kind == 'resource' or kind == 'resourceiftechobtainable' and self.true(e.get('tech'), age) \
                or kind == 'resourceiftechactive' and self.start.status_at(e.get('tech'), age) == 'active':
            tell('Gives', text)
        elif kind == 'resourcebyunitcount':
            tell('', 'Gives %s for each of these the player has: %s' % (text, self.who(e.get('unittype')) or self.enemy(e.get('unittype'))))
        elif 'iftech' not in kind:
            self.loose.setdefault('effect "%s"' % e.get('subtype'), text)

    def _status(self, e, age, seen, tell):
        name, status = low(e.text), low(e.get('status'))
        t = self.data.techs.get(name)
        if t is None or name in seen:
            return
        hidden = any(low(f.text) == 'shadow' for f in t.findall('flag'))
        if status == 'active':
            if self.start.status_at(name, age) == 'active':
                return
            if self.has_name(name) and not hidden:
                tell('Gives for free', self.tech(name))
            else:
                for line in self.lines(self.effects(name), age, tuple(seen) + (name,)):
                    tell('', line)
        elif status == 'obtainable':
            if hidden:
                when = self.when(name)
                for line in self.lines(self.effects(name), age, tuple(seen) + (name,)):
                    tell('', (when + ': ' + line[:1].lower() + line[1:]) if when else line)
            elif self.has_name(name):
                tell('Opens', self.tech(name))

    def when(self, tech, but=''):
        """the conditions of a hidden technology in plain words, without the one that is being told already"""
        t = self.data.techs[low(tech)]
        out, either = [], any(low(f.text) == 'orprereqs' for f in t.findall('flag'))
        if either and any(low(c.text) == low(but) for c in t.findall('prereqs/techstatus')):
            return ''
        for c in (list(t.find('prereqs')) if t.find('prereqs') is not None else ()):
            if c.tag == 'typecount':
                word = {'gte': 'at least ', 'lte': 'at most ', 'gt': 'more than ', 'lt': 'fewer than '}.get(low(c.get('operator')), '')
                out.append('the player has %s%s %s' % (word, c.get('count'), self.who(c.get('unit')) or self.enemy(c.get('unit'))))
            elif c.tag == 'techstatus' and low(c.text) in AGE_TECHS:
                out.append('Age %s is reached' % AGE_TECHS[low(c.text)])
            elif c.tag == 'techstatus':
                if low(c.get('status')) == 'active' and self.start.status_at(c.text, 0) != 'active' and low(c.text) != low(but):
                    out.append('%s is there' % self.tech(c.text))
            else:
                out.append('a condition of the match is met (%s)' % c.tag)
                self.loose.setdefault('condition "%s"' % c.tag, self.tech(tech))
        return 'When ' + join(out, last=' or ' if either else ' and ') if out else ''

    def _button(self, e, whom, tell):
        who = join([self.who(t) for t in whom])
        if not who:
            return
        if e.get('proto') or kind_of(e) == 'addtrain':
            tell('%s can also make' % capital(who), self.unit(e.get('proto') or e.get('unittype')))
        elif e.get('tech'):
            tell('%s can also research' % capital(who), self.tech(e.get('tech')))

    def _player(self, kind, e, tell):
        fixed = {'resethomecitycardcount': 'The card can be sent again', 'setonshipmentsenttech': 'Works after every shipment',
                 'sharedlos': 'The player sees what the enemies see', 'blockade': 'Stops the shipments of the enemies',
                 'setonbuildingdeathtech': 'Works when a building falls', 'setontechresearchedtech': 'Works after every technology'}
        if kind in fixed:
            tell('', fixed[kind])
        elif kind == 'transformunit':
            tell('', 'Turns %s into %s' % (self.unit(e.get('fromprotoid')), self.unit(e.get('toprotoid'))))
        elif kind == 'resourceexchange':
            tell('', 'Turns all stored %s into %s, ×%s' % (resource(e.get('fromresource')), resource(e.get('toresource')), n(number(e.get('multiplier'), 1))))
        elif kind == 'createpower':
            tell('', 'Uses the power %s' % pretty(e.get('protopower')))
        elif kind == 'market':
            tell('Market', '%s %s' % (pretty(e.get('component')).lower(), change(e)))
        elif kind == 'populationcap':
            tell('', 'Highest population %s' % change(e))
        elif kind == 'actionadd':
            tell('', '%s: new ability %s' % (self.unit(e.get('unittype')), pretty(e.get('action'))))
        elif kind == 'playerspecifictrainlimitperaction':
            tell('', 'Up to %s units in one training batch' % n(e.get('amount')))
        elif kind == 'powerrof':
            tell('', 'Waiting time of the power %s: %s' % (pretty(e.get('protopower')), change(e)))
        elif kind in ('upgradetraderoute', 'upgradealltraderoutes'):
            tell('', 'Improves the trade route to step %s' % n(e.get('amount')))
        elif kind == 'subcivalliancecostmultiplier':
            tell('', 'Alliances with natives: cost %s' % change(e))
        elif kind == 'tributepenalty':
            tell('', 'Tax on tributes: %s' % ('%+d%%' % round(number(e.get('amount'), 0) * 100)))
        else:
            self.loose.setdefault('effect "%s"' % (e.get('subtype') or e.get('type')), change(e))
            tell('', capital(('%s %s' % (pretty(e.get('subtype') or e.get('type')).lower(), change(e))).strip()))

    def _stat(self, kind, e, target, tech, age):
        """the change of one value; '' for nothing worth a word, None when the change is only for something this nation does not have"""
        ch, on = change(e), low(e.get('unittype'))
        if ch in ('+0%', '+0') and kind != 'actionenable':
            return ''
        member = next((self.start.unit(m, 4) for m in self.members(target)), None) if not tech else None
        if kind == 'actionenable':
            texts = [self.ability(self.start.unit(m, 4), e.get('action'), forced=True) for m in self.members(target)]
            text = next((x for x in texts if x), '')
            if number(e.get('amount'), 0) <= 0:
                return 'no longer: ' + text[:1].lower() + text[1:] if text else ''
            return text[:1].lower() + text[1:]
        if kind == 'tacticenable':
            if number(e.get('amount'), 0) <= 0 or not member:
                return ''
            does = []
            for t in member.tactics:
                if low(t.text) == low(e.get('tactic')):
                    for a in (low(x.text) for x in t.findall('action')):
                        x = member.actions.get(a)
                        if x is not None and low(x.findtext('type')) not in PASSIVE:
                            does.append(self._deed(member, a, x, low(x.findtext('type')), {k[1:]: v for k, v in member.all('rate').items() if k[0] == a}))
            does = [x[:1].lower() + x[1:] for x in does if x]
            return 'can be set to "%s" (%s)' % (self.stance_name(member, e.get('tactic')), '; '.join(does) if does else 'changes nothing')
        if kind == 'cost':
            return 'cost %s %s' % (resource(e.get('resource')), ch) if e.get('resource') and (low(e.get('relativity')) == 'absolute' or len(member.all('cost') if member else (1, 2)) > 1) else 'cost %s' % ch
        if kind in ('damage', 'maximumrange', 'rateoffire', 'damagearea'):
            word = 'damage' if kind == 'damage' else STAT[kind]
            logic = self._which(target, e.get('action')) if e.get('action') else ''
            if logic is None:
                return None
            return ('%s %s %s' % (logic, word, ch)).strip()
        if kind == 'damagebonus':
            logic = self._which(target, e.get('action')) if e.get('action') else ''
            return None if logic is None else ('%s bonus against %s %s' % (logic, self.enemy(on), ch)).strip()
        if kind in ('workrate', 'workratespecific', 'yield'):
            return self._rate(kind, e, on, ch, target)
        if kind == 'actionadd':
            return 'new ability %s' % pretty(e.get('action'))
        if kind == 'armorspecific':
            return 'armour against %s attacks %s' % (low(e.get('newtype') or e.get('armortype') or e.get('damagetype')), '%+d%%' % round(number(e.get('amount'), 0) * 100))
        if kind in STAT:
            return '%s %s' % (STAT[kind], ch)
        self.loose.setdefault('effect "%s"' % (e.get('subtype') or e.get('type')), self.who(target) or target)
        return ('%s %s' % (pretty(e.get('subtype') or e.get('type')).lower(), ch)).strip()

    def _which(self, target, action):
        """'', 'hand', 'ranged' or 'siege' for the attack an effect means; None when no unit of the nation has it"""
        units = [self.start.unit(m, 4) for m in self.members(target) if low(action) in self.start.unit(m, 4).actions]
        found = [self.logic(u, action) for u in units]
        if not found:
            return None
        if self.charge(units[0], action):
            return pretty(action).lower()    # an attack that has its own button
        return {'building': 'siege'}.get(found[0], found[0])

    def _rate(self, kind, e, on, ch, target):
        action = low(e.get('action'))
        units = [self.start.unit(m, 4) for m in self.members(target)]
        works = next((u.actions[action] for u in units if u.actions.get(action) is not None), None)
        sort = low(works.findtext('type')) if works is not None else ''
        if on in ('food', 'wood', 'gold', 'xp', 'trade', 'influence') or sort == 'autogather':
            if works is None:
                return None
            if ch.startswith('set to '):
                return 'makes %s %s per second' % (ch[7:], resource(on))
            return 'makes %s %s' % (resource(on), ch)
        if sort == 'heal' or action == 'heal':
            return 'heals %s %s' % (self.enemy(on), ch) if works is not None else None
        if action == 'build':
            return 'builds %s %s' % (self.source(on) or self.who(on) or self.enemy(on), ch) if self.members(on) or on in TYPES else None
        if sort in ('gather', '') or kind == 'yield':
            place = self.source(on)
            if not place or not units:
                return None
            word = 'gets out of' if kind == 'yield' else 'gathers from'
            return '%s %s%s %s' % (word, place, ' (%s)' % resource(e.get('resource')) if e.get('resource') else '', ch)
        if sort in PASSIVE or not works:
            return ''
        self.loose.setdefault('rate of the ability "%s"' % pretty(e.get('action')), self.who(target))
        return '%s %s' % (pretty(e.get('action')).lower(), ch)

    @staticmethod
    def _merge(texts):
        """'gathers from trees +20%', 'gathers from mines +20%' -> 'gathers +20% from trees and mines'"""
        out, slot = [], {}
        for t in texts:
            m = re.match(r'(gathers from|gets out of|makes|builds|cost) (.+) (set to [\d.]+|[+-][\d.]+%?|×[\d.]+)$', t)
            if not m:
                out.append(t)
                continue
            verb, on, ch = m.groups()
            if (verb, ch) not in slot:
                slot[verb, ch] = len(out)
                out.append((verb, ch, []))
            out[slot[verb, ch]][2].append(on)
        form = {'gathers from': 'gathers %s from %s', 'gets out of': 'gets %s out of %s', 'makes': 'makes %s %s', 'cost': 'cost %s (%s)',
                'builds': 'builds %s: %s'}
        return [t if isinstance(t, str) else form[t[0]] % (t[1], join(t[2])) for t in out]


NOTHING = 'Nothing for this nation: it changes only what this nation cannot get'
AGE_TECHS = {'colonialize': ROMAN[1], 'fortressize': ROMAN[2], 'industrialize': ROMAN[3], 'imperialize': ROMAN[4]}
__all__ = ['NOTHING', 'Words', 'Unit', 'capital', 'change', 'join', 'n', 'pretty', 'resource', 'slash', 'times']
