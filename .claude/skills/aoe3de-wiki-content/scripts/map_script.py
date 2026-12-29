"""What the script (.xs) and the description (.xml) of one random map say. Nothing here knows a map.

    m = MapScript(text)
    m.types, m.size(players), m.placed(), m.groupings(), m.routes(), m.natives(), m.gives(), m.orders()
    description(element)                          # the match rules and the numbers of the texts

A script is a program. Only the questions below are answered, and each one the careful way:
- Comments go first, with one expression that also knows strings, so that a `//` inside a string cuts nothing.
- A script often still defines objects of the map it was copied from. Only an object that it also places counts.
- A name can stand in a variable (`string fish = "FishSalmon";`), so every value the variable ever gets is followed.
- The size is worked out by running the assignments and conditions up to `rmSetMapSize`.
"""
import collections
import math
import re

QUIET = re.compile(r'"[^"\n]*"|//[^\n]*|/\*.*?\*/', re.S)
STATUS = {'0': 'unobtainable', '1': 'obtainable', '2': 'active'}


def without_comments(text):
    return QUIET.sub(lambda m: m[0] if m[0][0] == '"' else ' ', text)


class MapScript:
    def __init__(self, text):
        self.text = without_comments(text)
        self.values = collections.defaultdict(list)                        # variable -> every string it is ever given
        for name, value in re.findall(r'(\w+)\s*=\s*"([^"\n]*)"', self.text):
            self.values[name].append(value)
        self.types = list(dict.fromkeys(x.lower() for x in re.findall(r'rmSetMapType\(\s*"([^"]+)"', self.text)))

    def _named(self, argument):
        """the strings an argument can be: a string, or everything its variable gets"""
        argument = argument.strip()
        return [argument[1:-1]] if argument[:1] == '"' else self.values.get(argument, [])

    # ---- what stands on the map ----
    def natives(self):
        """the civs of the native settlements, in the order of the script"""
        found = [x for a in re.findall(r'rmSetSubCiv\(\s*[^,]+,\s*("[^"]*"|\w+)', self.text) for x in self._named(a)]
        return list(dict.fromkeys(x.lower() for x in found))

    def placed(self):
        """the units that the script defines and places"""
        shown = set(re.findall(r'rmPlaceObjectDef\w*\(\s*(\w+)', self.text))
        made = {v for v, _ in re.findall(r'(\w+)\s*=\s*rmCreate\w*ObjectDef\(([^;]*)\)', self.text)}
        for _, arguments in re.findall(r'\b(?!rm)([a-z]\w*)\(([^;]*)\)', self.text):   # handed to a function of the script, which places it
            shown |= made & set(re.findall(r'\w+', arguments))
        found = [x for v, what in re.findall(r'rmAddObjectDefItem\(\s*(\w+)\s*,\s*("[^"]*"|\w+)', self.text) if v in shown for x in self._named(what)]
        found += re.findall(r'rmPlaceObjectDef\w*\(\s*rmCreate\w*\(\s*"([^"]*)"', self.text)
        return {x.lower() for x in found}

    def groupings(self):
        """[(file name, True when the script adds something to the name, for example a number it picks)]"""
        return [(re.split(r'[\\/]+', name)[-1].lower(), bool(more))
                for name, more in re.findall(r'rmCreateGrouping\([^;"]*"[^"]*"[^,;]*,\s*"([^"]*)"\s*(\+)?', self.text)]

    def routes(self):
        """the looks of the trade routes, as the script names them (`dirt`, `water_trail`, `trainrail`)"""
        return list(dict.fromkeys(x for a in re.findall(r'rmBuildTradeRoute\(\s*\w+\s*,\s*("[^"]*"|\w+)', self.text) for x in self._named(a)))

    def size(self, players):
        """(metres, metres) with this number of players, or None when the script does not say or chance decides"""
        low, high = _Run(self.text, players, min).size(), _Run(self.text, players, max).size()
        return low if low == high else None

    # ---- triggers ----
    def triggers(self):
        """[(conditions, effects)]: each of them {name, parameter: the argument as it stands in the script}"""
        if not hasattr(self, '_triggers'):
            self._triggers, now = [], None
            call = re.compile(r'rm(CreateTrigger|SwitchToTrigger|AddTriggerCondition|AddTriggerEffect|SetTriggerConditionParam\w*|SetTriggerEffectParam\w*)\s*\(')
            for m in call.finditer(self.text):
                what, arguments = m[1], _arguments(self.text, m.end())
                if what in ('CreateTrigger', 'SwitchToTrigger'):
                    self._triggers.append(([], []))
                    now = None
                elif what in ('AddTriggerCondition', 'AddTriggerEffect') and arguments and self._triggers:
                    now = dict(name=''.join(self._named(arguments[0])[:1]))
                    if self.chances(m.start()):
                        now[' if'] = self.chances(m.start())
                    self._triggers[-1][what == 'AddTriggerEffect'].append(now)
                elif now is not None and len(arguments) > 1:
                    now[arguments[0].strip('"').lower()] = arguments[1]
        return self._triggers

    def chances(self, at):
        """the `if` blocks around a place in the script, from the outside in: what is in there does not happen in every match"""
        if not hasattr(self, '_blocks'):
            self._blocks, open_, last, begin = [], [], '', 0
            for m in re.finditer(r'"[^"\n]*"|[{};]', self.text):
                if m[0] == '{':
                    head = ' '.join(self.text[begin:m.start()].split())
                    when = re.sub(r'^(?:else\s*)?if\s*\((.*)\)$', r'\1', head) if re.match(r'(?:else\s*)?if\b', head) else 'not ' + last if head == 'else' else ''
                    open_.append((m.start(), when))
                elif m[0] == '}' and open_:
                    start, last = open_.pop()
                    if last:
                        self._blocks.append((start, m.start(), last))
                if m[0] in '{};':
                    begin = m.end()
            self._blocks.sort()
        return [when for start, end, when in self._blocks if start < at < end]

    def orders(self):
        """[(unit, technology)]: some buttons train a stand-in; a trigger waits for it and gives the technology that sends the real ship"""
        return [(c['unittype'].strip('"').lower(), _tech(e['techid'])) for conditions, deeds in self.triggers() for c in conditions if '"' in c.get('unittype', '')
                for e in deeds if _tech(e.get('techid'))]

    def gives(self, effects=None):
        """[{tech, status, after}] for every technology the triggers set. `after` names the technologies a player must have (empty: from
        the start); a name with `not ` before it must be missing. effects: {name of a trigger effect: [(technology, status)]} for effects
        that carry the names themselves (`trigger_effects`). `sometimes` holds the conditions in the script around it, when there are any."""
        out = []
        for conditions, deeds in self.triggers():
            after = [t for c in conditions for t in [_tech(c.get('techid'))] if t and (c.get('status', '"2"').strip('"') == '2' or 'research' in c['name'].lower())]
            for e in deeds:
                status, start = STATUS.get(e.get('status', '').strip('"')), len(out)
                if status and _tech(e.get('techid')):
                    out.append(dict(tech=_tech(e['techid']), status=status, after=after))
                elif status and e.get('techcondition'):
                    known = _tech(e['techcondition'])
                    out += [dict(tech=t, status=status, after=after + [x]) for t, x in ((_tech(e.get('tech1id')), known), (_tech(e.get('tech2id')), 'not ' + known)) if t]
                out += [dict(tech=t, status=s, after=after) for t, s in (effects or {}).get(e['name'].lower(), ())]
                for x in out[start:] if ' if' in e else ():
                    x['sometimes'] = e[' if']
        return [x for i, x in enumerate(out) if x not in out[:i]]


def _arguments(text, at):
    """the arguments of a call that starts at `at`, split at its own commas"""
    out, depth, start = [], 1, at
    for m in re.compile(r'"[^"\n]*"|[(),;]').finditer(text, at):
        c = m[0]
        if c == '(':
            depth += 1
        elif c == ')' or c == ';':
            depth -= 1
        if (c == ',' and depth == 1) or depth == 0 or c == ';':
            out.append(text[start:m.start()].strip())
            start = m.end()
        if depth == 0 or c == ';':
            break
    return out


def _tech(value):
    """`"cTechName"` or `rmGetTechID("Name")` -> name in lower case"""
    m = re.search(r'cTech(\w+)|rmGetTechID\(\s*"(\w+)"', value or '')
    return (m[1] or m[2]).lower() if m else None


def trigger_effects(root):
    """{effect of data/trigger/triggerdata.xml: [(technology, status)]} for the effects that name technologies in their own code"""
    out = {}
    for e in root.iter('effect') if root is not None else ():
        code = ' '.join(c.text or '' for c in e.findall('command'))
        found = [(t.lower(), s.lower()) for t, s in re.findall(r'trTechSetStatus\([^;]*?cTech(?!Status)(\w+)\s*,\s*cTechStatus(\w+)', code)]
        if e.get('name') and found:
            out[e.get('name').lower()] = list(dict.fromkeys(found))
    return out


def description(root):
    """the match rules of a map and the numbers of its texts, from the <mapinfo> of its .xml"""
    info = root if root.tag == 'mapinfo' else next(root.iter('mapinfo'))
    rules = lambda tag: {s.get('type'): s.get('state') for e in info.iter(tag.lower()) for s in e.iter('setting') if s.get('type')}
    return dict(name=info.get('displaynameid'), about=info.get('details'), loading=info.get('loaddetails'),
                pictures=dict(icon=info.get('imagepath'), loading=info.get('loadbackground'), screens=[x for x in ((s.text or '').strip() for s in info.iter('loadss')) if x]),
                filters=[(f.text or '').strip() for f in info.iter('filter') if (f.text or '').strip()],
                rules={k: v for k, v in rules('enforcedSettings').items() if v})


class _Done(Exception):
    pass


class _Run:
    """Runs what a script assigns and asks before it sets the size. Loops are left out, functions of the game give 0, chance gives one end."""

    def __init__(self, text, players, pick):
        main = re.search(r'void\s+main\s*\([^)]*\)\s*\{', text)
        self.tokens = re.findall(r'"[^"\n]*"|[{};()]|[^{};()"]+', text[main.end():]) if main else []
        self.at, self.found = 0, None
        self.env = dict(cNumberNonGaiaPlayers=players, cNumberPlayers=players + 1, cNumberTeams=2, sqrt=lambda x: math.sqrt(max(x, 0)),
                        rmRandInt=lambda a, b: pick(a, b), rmRandFloat=lambda a, b: pick(a, b), true=True, false=False)
        for name, value in re.findall(r'^(?:extern\s+|const\s+)*(?:int|float)\s+(\w+)\s*=\s*([\w.]+)\s*;', text[:main.start()] if main else '', re.M):
            self.env[name] = self._value(value)

    def size(self):
        try:
            while self.at < len(self.tokens):
                self._statement(True)
        except (_Done, IndexError, RecursionError):
            pass
        return tuple(round(x) for x in self.found) if self.found and len(self.found) == 2 and all(self.found) else None

    def _value(self, text):
        text = re.sub(r'\b(int|float|bool|string|vector)\b', '', text).replace('&&', ' and ').replace('||', ' or ').replace('\\', '/')

        class Names(dict):
            def __missing__(self, name):
                return (lambda *a: 0) if re.match(r'(rm|xs|kb|tr)[A-Z]', name) else 0
        try:
            return eval(' '.join(text.split()), {'__builtins__': {}}, Names(self.env))   # noqa: S307 - our own mod's script, no builtins
        except Exception:                                                               # noqa: BLE001 - a sentence this small language does not know
            return 0

    def _blank(self):
        while self.at < len(self.tokens) and not self.tokens[self.at].strip():
            self.at += 1

    def _brackets(self):
        out, depth = '', 0
        while True:
            t = self.tokens[self.at]
            depth += (t == '(') - (t == ')')
            out += t
            self.at += 1
            if not depth:
                return out

    def _statement(self, run):
        self._blank()
        word = self.tokens[self.at].strip()
        if word == '{':
            self.at += 1
            self._blank()
            while self.tokens[self.at] != '}':
                self._statement(run)
                self._blank()
            self.at += 1
            return
        if word == '}':                                                     # the end of main
            raise _Done
        m = re.search(r'(?:^|\s)(if|while|for)$', word)
        if m:
            self.at += 1
            yes = m[1] == 'if' and bool(self._value(self._brackets()))
            self._statement(run and yes)
            self._blank()
            if m[1] == 'if' and self.at < len(self.tokens) and re.match(r'\s*else\b', self.tokens[self.at]):
                self.tokens[self.at] = re.sub(r'^\s*else\b', ' ', self.tokens[self.at], count=1)
                self._statement(run and not yes)
            return
        text = ''
        while self.tokens[self.at] != ';':
            if self.tokens[self.at] in '{}':                                # the head of a switch, or something this language does not know
                return
            if self.tokens[self.at] == '(':
                text += self._brackets()
            else:
                text += self.tokens[self.at]
                self.at += 1
        self.at += 1
        if not run:
            return
        m = re.search(r'\brmSetMapSize\((.*)\)\s*$', text, re.S)
        if m:
            self.found = self._value('(' + m[1] + ',)')
            raise _Done
        m = re.match(r'\s*(?:(?:extern|const|static)\s+)*(int|float|bool|string)?\s*(\w+)\s*=(?!=)(.*)$', text, re.S)
        if m:
            value = self._value(m[3])
            self.env[m[2]] = int(value) if m[1] == 'int' and isinstance(value, float) else value
