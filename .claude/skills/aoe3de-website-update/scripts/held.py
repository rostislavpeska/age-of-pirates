"""What the site's owner decided not to publish: `held_back.json` in the content folder.

The content keeps everything. The public files are made without what is listed, and a guard stops them when something of
the list is still there. Held back is a decision, not a gap: it is never reported as missing, new or waiting for a person.
"""
import fnmatch
import json
import re
import unicodedata
from pathlib import Path

from common import FORMAT, Problem, read_json, today, visible, write_json

FILE = 'held_back.json'
IDS = ('maps', 'natives', 'units', 'technologies')
LISTS = IDS + ('pictures', 'videos', 'words')
PREFIX = {'map': 'maps', 'civ': 'natives', 'unit': 'units', 'tech': 'technologies'}     # the ids of the facts file
TEXT_FILES = ('.html', '.htm', '.json', '.js', '.mjs', '.css', '.xml', '.txt', '.svg', '.md', '.webmanifest', '.map', '')
NAME_OF_A_VIDEO = ('channel', 'other_maker', 'added', 'checked', 'names_mods')                      # not what a reader sees
DROP = object()


def fold(text):
    plain = unicodedata.normalize('NFKD', text)
    return ''.join(c for c in plain if not unicodedata.combining(c)).casefold()


def pattern(text):
    """an id, where `*` stands for any rest of a name"""
    return re.escape(text).replace(r'\*', r'[A-Za-z0-9_]*')


def load(content):
    return read_json(content.root / FILE, {'format': FORMAT, 'entries': []})


class Held:
    def __init__(self, doc):
        self.entries = [e for e in doc.get('entries', []) if not e.get('lifted')]
        every = {kind: [x for e in self.entries for x in e.get(kind, [])] for kind in LISTS}
        self.words = [fold(w) for w in every['words']]
        self.whole = {kind: re.compile('|'.join(map(pattern, every[kind])), re.I) if every[kind] else None for kind in IDS}
        inside = [pattern(x) for kind in IDS for x in every[kind]]
        self.inside = re.compile(r'(?<![A-Za-z0-9_])(?:%s)(?![A-Za-z0-9_])' % '|'.join(inside), re.I) if inside else None
        self.videos = set(every['videos'])
        self.in_video = re.compile(r'(?<![\w-])(?:%s)(?![\w-])' % '|'.join(map(re.escape, self.videos)), re.A) if self.videos else None
        self.pictures = [p.replace('\\', '/').lower() for p in every['pictures']]

    @classmethod
    def of(cls, content):
        return cls(load(content))

    def note(self, report):
        """said once, as information"""
        line = 'held back by decision: %d' % len(self.entries)
        if self.entries and line not in report.note:
            report.note.append(line)

    # ------------------------------------------------------------ what is held

    def found(self, text):
        """the word or id of the list that stands in a text, else None"""
        seen = fold(visible(text))
        hit = next((w for w in self.words if w in seen or w in fold(text)), None)
        if hit:
            return hit
        for expression in (self.inside, self.in_video):
            match = expression and expression.search(text)
            if match:
                return match[0]
        return None

    def thing(self, value, kind=None):
        """is this string the id of a held thing: `zpname`, or `unit:zpname` as the facts write it"""
        head, sign, name = value.partition(':')
        if sign and head in PREFIX:
            kinds, value = [PREFIX[head]], name
        else:
            kinds = [kind] if kind else IDS
        return any(self.whole[k] and self.whole[k].fullmatch(value) for k in kinds)

    def picture(self, path):
        path = path.replace('\\', '/').lower()
        return self.found(path) is not None or any(fnmatch.fnmatch(path, p) or fnmatch.fnmatch(path, '*/' + p)
                                                   for p in self.pictures)

    # ------------------------------------------------------------ the public view

    def video(self, v):
        if v['youtube'] in self.videos:
            return True
        texts = [x for k, value in v.items() if k not in NAME_OF_A_VIDEO
                 for x in (value if isinstance(value, list) else [value]) if isinstance(x, str)]
        return any(self.found(t) for t in texts)

    def post(self, post):
        """the post without held map ids, list items, paragraphs and heading sections; what is left keeps its address"""
        if not self.entries:
            return post
        return dict(post, maps=[m for m in post['maps'] if not self.thing(m, 'maps')], body=self.body(post['body']))

    def body(self, blocks):
        kept, skip = [], None
        for i, block in enumerate(blocks):
            if skip is not None and not (block['type'] == 'heading' and block['level'] <= skip):
                continue
            skip = None
            if block['type'] == 'heading':
                if self.found(block['text']):
                    skip = block['level']
                    continue
                after = blocks[i + 1] if i + 1 < len(blocks) else None
                had = bool(after) and (after['type'] != 'heading' or after['level'] > block['level'])
                kept.append((block, had))
            elif block['type'] == 'list':
                items = self.items(block['items'])
                if items:
                    kept.append((dict(block, items=items), False))
            elif not self.found(block['text']):
                kept.append((block, False))
        for i in range(len(kept) - 1, -1, -1):          # a heading whose whole content was held back goes too
            block, had = kept[i]
            if block['type'] == 'heading' and had:
                after = kept[i + 1][0] if i + 1 < len(kept) else None
                if not after or after['type'] == 'heading' and after['level'] <= block['level']:
                    del kept[i]
        return [block for block, _ in kept]

    def items(self, items):
        out = []
        for item in items:
            if self.found(item['text']):
                continue
            below = self.items(item.get('items', []))
            out.append(dict({k: v for k, v in item.items() if k != 'items'}, **({'items': below} if below else {})))
        return out

    def facts(self, doc):
        """the facts file without the held things, what belongs to them, every link to them and their ids in other lists.
        What they share with something else stays."""
        if not self.entries:
            return doc
        things = doc.get('things', [])
        gone = {t['id'] for t in things if self.thing(t['id'])}
        while True:                                                # what a held thing owns goes with it
            more = {t['id'] for t in things if t['id'] not in gone and t.get('owner') in gone}
            if not more:
                break
            gone |= more

        def held(value):
            return value in gone or self.thing(value) if isinstance(value, str) and ' ' not in value else False

        def sentence(key, value):
            return key != 'name' and isinstance(value, str) and ' ' in value and self.found(value) is not None

        def a_picture(value):
            return isinstance(value, dict) and isinstance(value.get('file'), str) and self.picture(value['file'])

        def about(value):
            """an entry of a list that is a link to, or a piece of, a held thing"""
            return isinstance(value, dict) and (any(held(x) for x in value.values()) or a_picture(value))

        def walk(value, key):
            if isinstance(value, list):
                out = [walk(x, key) for x in value if not (held(x) or about(x) or sentence(key, x))]
                return [x for x in out if x is not DROP]
            if not isinstance(value, dict):
                return value
            out = {}
            for k, x in value.items():
                if held(k) or held(x) or sentence(k, x) or a_picture(x):
                    continue
                y = walk(x, k)
                if y is DROP:
                    continue
                if k == 'maps' and x and not y:                   # it was only about held maps
                    return DROP
                out[k] = y
            return out

        kept = [walk(t, 'things') for t in things if t['id'] not in gone]
        rest = walk({k: v for k, v in doc.items() if k != 'things'}, '')
        return dict(rest, things=[t for t in kept if t is not DROP])

    # ------------------------------------------------------------ the guard

    def guard(self, name, doc):
        """'where: what' for everything of the list that still stands in a public file"""
        hits = []

        def walk(value, where):
            if isinstance(value, dict):
                for k, x in value.items():
                    check(k, where)
                    walk(x, '%s.%s' % (where, k))
            elif isinstance(value, list):
                for i, x in enumerate(value):
                    walk(x, '%s[%d]' % (where, i))
            elif isinstance(value, str):
                check(value, where)

        def check(text, where):
            what = self.found(text)
            if what:
                hits.append('%s%s: "%s"' % (name, where, what))

        if self.entries:
            walk(doc, '')
        return hits

    def scan(self, folder, facts=None):
        """the finished site: names of all files and the text of the text files; -> (files looked at, hits)"""
        only_held = set()
        if facts and self.entries:                       # pictures that only held things show
            names = lambda doc: {f.rsplit('/', 1)[-1].lower() for f in picture_files(doc)}
            only_held = names(facts) - names(self.facts(facts))
        files, hits = 0, []
        for path in sorted(Path(folder).rglob('*')):
            if not path.is_file() or '.git' in path.parts:
                continue
            files += 1
            rel = path.relative_to(folder).as_posix()
            what = self.found(rel) or (self.entries and (self.picture(rel) or path.name.lower() in only_held) and 'a picture')
            if what:
                hits.append('%s (the file name): "%s"' % (rel, what))
            if self.entries and path.suffix.lower() in TEXT_FILES:
                what = self.found(path.read_text(encoding='utf-8', errors='replace'))
                if what:
                    hits.append('%s: "%s"' % (rel, what))
        return files, hits


def picture_files(value):
    if isinstance(value, dict):
        if isinstance(value.get('file'), str):
            yield value['file']
        for x in value.values():
            yield from picture_files(x)
    elif isinstance(value, list):
        for x in value:
            yield from picture_files(x)


# ---------------------------------------------------------------- the list itself

def pins(entry):
    """what the address ledger remembers of an entry, so that it is never edited down or deleted by hand"""
    return ['held:%s:%s:%s' % (entry['key'], kind, x) for kind in LISTS for x in entry.get(kind, [])]


def damaged(doc, ledger_addresses):
    """messages for an entry that was deleted, cut down or lifted other than by `held lift`"""
    entries = {e.get('key'): e for e in doc.get('entries', [])}
    out = []
    for item in ledger_addresses:
        parts = item.split(':', 3)
        if parts[0] == 'held' and len(parts) == 4 and parts[2] in LISTS:
            entry = entries.get(parts[1])
            if not entry or parts[3] not in entry.get(parts[2], []):
                out.append('held_back.json: the entry %s no longer holds %s "%s": an entry is never deleted or cut down, '
                           'only lifted with `held lift` on the owner\'s word' % (parts[1], parts[2], parts[3]))
    out += ['held_back.json: the entry %s was not lifted with `held lift`' % key for key, e in entries.items()
            if e.get('lifted') and 'held:%s:lifted:%d' % (key, len(e.get('decisions', []))) not in ledger_addresses]
    return out


def decision(did, by, owner_word):
    if not by or not by.strip() or not owner_word or len(owner_word.strip()) < 5:
        raise Problem('%s needs --by <who decided> and --owner-word "<the sentence the owner said>": only the owner '
                      'decides what is held back' % ('held add' if did == 'added' else 'held lift'))
    return {'did': did, 'day': today(), 'by': by.strip(), 'owner_word': owner_word.strip()}


def add(content, key, name, reason, by, owner_word, values, report):
    """a new entry, or more for one; holding back more is the only change besides lifting"""
    if not re.fullmatch(r'[a-z0-9]+(?:-[a-z0-9]+)*', key or ''):
        raise Problem('held add wants a key such as two-words, not %r' % key)
    decided = decision('added', by, owner_word)
    for kind, given in values.items():
        for x in given:
            if kind in IDS and not (re.fullmatch(r'[A-Za-z0-9_*]+', x) and len(x.replace('*', '')) >= 3):
                raise Problem('--%s wants ids (with * for any rest), not %r' % (kind, x))
            if kind == 'videos' and not re.fullmatch(r'[\w-]{11}', x):
                raise Problem('--videos wants the 11 characters of a video, not %r' % x)
            if kind in ('words', 'pictures') and len(x.replace('*', '').strip()) < 3:
                raise Problem('--%s: %r is too short to be held back' % (kind, x))
    doc = load(content)
    entry = next((e for e in doc['entries'] if e['key'] == key), None)
    if not entry:
        if not reason or not any(values.values()):
            raise Problem('a new entry needs --reason and at least one of --%s' % ', --'.join(LISTS))
        entry = dict({'key': key, 'name': name or key, 'reason': reason, 'lifted': None, 'decisions': []},
                     **{kind: [] for kind in LISTS})
        doc['entries'].append(entry)
    for kind, given in values.items():
        entry[kind] = list(dict.fromkeys(entry.get(kind, []) + given))
    entry.update(lifted=None, decisions=entry['decisions'] + [decided])
    write_json(content.root / FILE, doc)
    content.issue(pins(entry))
    report.changed.append('%s is held back' % entry['name'])


def lift(content, key, by, owner_word, report):
    decided = decision('lifted', by, owner_word)
    doc = load(content)
    entry = next((e for e in doc['entries'] if e['key'] == key and not e.get('lifted')), None)
    if not entry:
        raise Problem('nothing is held back under %r (see `held list`)' % key)
    entry['decisions'].append(decided)
    entry['lifted'] = decided['day']
    write_json(content.root / FILE, doc)
    content.issue(['held:%s:lifted:%d' % (key, len(entry['decisions']))])
    report.changed.append('%s is published again with the next export' % entry['name'])


def listing(content, facts_path, report):
    doc = load(content)
    if not doc['entries']:
        report.note.append('nothing is held back')
    for e in doc['entries']:
        last = (e.get('decisions') or [{}])[-1]
        report.note.append('%s [%s] %s, %s, %s: %s' % (e.get('name'), e['key'], 'lifted' if e.get('lifted') else 'held back',
                                                       last.get('day'), last.get('by'),
                                                       '; '.join('%s %s' % (k, ', '.join(e[k])) for k in LISTS if e.get(k))))
    if doc['entries'] and Path(facts_path).is_file():
        facts = json.loads(Path(facts_path).read_text(encoding='utf-8-sig'))
        left = Held(doc).facts(facts)
        out = sorted({t['id'] for t in facts.get('things', [])} - {t['id'] for t in left.get('things', [])})
        report.note.append('out of the facts: %d things and %d links%s' % (
            len(out), len(facts.get('links', [])) - len(left.get('links', [])), ': ' + ', '.join(out) if out else ''))
