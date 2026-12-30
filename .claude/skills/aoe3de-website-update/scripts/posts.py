"""`docs/changelog_v<version>.md` -> `posts/<address>.json`.

A post appears only with the release date a person gives. Its address (`version-7-3`) and the address of each heading stay
for ever: a posted text changes only on `--update`, and an address that would disappear stops the update until a person
says which heading keeps it (`--keep old=new`). What a post says is pinned in addresses.json: a file changed or removed by
hand stops the next change.
"""
import hashlib
import json
import re
import unicodedata
from pathlib import Path

from common import FORMAT, Problem, day, today, write_json

VERSION_FILE = re.compile(r'^changelog_v(\d+(?:\.\d+)*)\.md$')   # never the shortened `_portal` text
UNFINISHED = re.compile(r'\b(?:draft|unreleased)\b', re.I)      # in the title
DRAFT = re.compile(r'^\W*(?:draft|unreleased)\b', re.I)          # a heading or paragraph that starts so
DRAFT_ITEM = re.compile(r'^\W*(?:draft|unreleased)\s*(?:$|[:\u2013\u2014-])', re.I)   # "Draft animals" is no mark
SLUG = re.compile(r'[a-z0-9]+(?:-[a-z0-9]+)*')
NUMBER = re.compile(r'(?<![\d.])(\d{1,2}(?:\.\d{1,2})+)(?![\d%x]|\.\d)')      # "6.7", not "1.5x" or "2.5%"
NUMBER_IN_ADDRESS = re.compile(r'(?:^(?:version-|update-|patch-|v-?)?|-(?:version|update|patch|v)-?)(\d{1,2})-(\d{1,2})(?=-|$)')
BRACKETED = re.compile(r'[(\[]\s*(?:draft|unreleased)\s*[)\]]', re.I)         # "(unreleased)" anywhere
MAP_ID = re.compile(r'^[A-Za-z0-9_-]+$')
PINNED = ('address', 'version', 'title', 'released', 'language', 'maps', 'body')   # what a post says
UNSEEN = re.compile(r'not (?:yet )?(?:confirmed|seen|tried|tested)|untested|beta testing|to be confirmed', re.I)
UNSUPPORTED = re.compile(r'^\s*(?:```|~~~|\||>|!\[|<[a-z!/]|\d+[.)]\s)', re.I)


def sources(mod):
    """version -> changelog file of the mod"""
    out = {}
    for path in (Path(mod) / 'docs').glob('changelog_v*.md'):
        found = VERSION_FILE.match(path.name)
        if found:
            out[found[1]] = path
    return dict(sorted(out.items(), key=lambda kv: tuple(int(x) for x in kv[0].split('.'))))


def address(version):
    return 'version-' + version.replace('.', '-')


def slug(text):
    plain = unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode().lower().replace("'", '')
    return re.sub(r'[^a-z0-9]+', '-', plain).strip('-') or 'part'


def clean(text):
    return re.sub(r'\s+', ' ', text).strip()


def parse(text, name='changelog'):
    """Markdown -> (title, blocks). Blocks: heading {level, text}, paragraph {text}, list {items: [{text, items}]}."""
    title, blocks, para, stack = None, [], [], []

    def end_para():
        if para:
            line = clean(' '.join(para))
            if re.fullmatch(r'\*[^*].*[^*]\*', line):
                line = line[1:-1]
            blocks.append({'type': 'paragraph', 'text': line})
            para.clear()

    for number, line in enumerate(text.split('\n'), 1):
        line = line.rstrip()
        if not line.strip():
            end_para()
            continue
        if re.fullmatch(r'\s*(?:-{3,}|\*{3,}|_{3,})', line):
            end_para()
            stack.clear()
            continue
        if UNSUPPORTED.match(line):
            raise Problem('%s line %d: the content form does not carry this Markdown: %s' % (name, number, line.strip()[:60]))
        head = re.match(r'(#{1,6})\s+(.*)', line)
        item = re.match(r'( *)[-*+]\s+(.*)', line)
        if head:
            end_para()
            stack.clear()
            words = clean(head[2].replace('**', '')).rstrip(':').strip()
            if len(head[1]) == 1:
                if title:
                    raise Problem('%s line %d: a second title' % (name, number))
                title = words
            else:
                blocks.append({'type': 'heading', 'level': len(head[1]), 'text': words})
        elif item:
            end_para()
            indent, entry = len(item[1]), {'text': clean(item[2])}
            if not stack:
                blocks.append({'type': 'list', 'items': []})
                stack.append((indent, blocks[-1]['items']))
            while len(stack) > 1 and indent < stack[-1][0]:
                stack.pop()
            if indent > stack[-1][0] and stack[-1][1]:
                stack.append((indent, stack[-1][1][-1].setdefault('items', [])))
            stack[-1][1].append(entry)
        elif stack and line.startswith(' '):      # a wrapped bullet
            last = stack[-1][1][-1]
            last['text'] = clean(last['text'] + ' ' + line)
        else:
            stack.clear()
            para.append(line.strip())
    end_para()
    return title, blocks


def headings(body):
    """(block, (texts of the headings above it..., own text)) for every heading"""
    chain = {}
    for block in body:
        if block['type'] == 'heading':
            chain = {level: text for level, text in chain.items() if level < block['level']}
            chain[block['level']] = block['text']
            yield block, tuple(chain[level] for level in sorted(chain))


def addresses(body):
    return [a for block, _ in headings(body) for a in [block['anchor']] + block.get('also', [])]


def section(body, i):
    """what stands under the heading body[i], without addresses: what that heading is about"""
    level = body[i]['level']
    out = []
    for block in body[i + 1:]:
        if block['type'] == 'heading' and block['level'] <= level:
            break
        out.append({k: v for k, v in block.items() if k not in ('anchor', 'also')})
    return json.dumps(out, ensure_ascii=False, sort_keys=True)


def outline(body):
    """(heading block, chain of heading texts, its section) for every heading"""
    at = {id(block): i for i, block in enumerate(body)}
    return [(block, chain, section(body, at[id(block)])) for block, chain in headings(body)]


def pair(new, before):
    """index in new -> old heading block. The same words under the same name are the same section wherever it moved; a
    changed section pairs only when it is the one and only of its name. Anything else is left for a person."""
    matched, used = {}, set()
    for key in (lambda chain: chain, lambda chain: chain[-1]):   # first under the same headings, then by its own words
        for value in {key(chain) for _, chain, _ in before}:
            a = [h for h in before if key(h[1]) == value and id(h[0]) not in used]
            b = [i for i in range(len(new)) if i not in matched and key(new[i][1]) == value]
            for i in list(b):
                same = next((h for h in a if h[2] == new[i][2]), None)
                if same:
                    matched[i] = same[0]
                    used.add(id(same[0]))
                    a.remove(same)
                    b.remove(i)
            if len(a) == 1 and len(b) == 1:
                matched[b[0]] = a[0][0]
                used.add(id(a[0][0]))
    return matched


def anchor(body, old=None, keep=None):
    """give every heading its address. With an old body every old address survives, or the update stops."""
    keep = dict(keep or {})
    new = outline(body)
    taken = set(addresses(old or []))
    matched = pair(new, outline(old or []))
    used = set(taken)
    for i, (block, _, _) in enumerate(new):
        if i in matched:
            block['anchor'] = matched[i]['anchor']
            if matched[i].get('also'):
                block['also'] = list(matched[i]['also'])
        else:
            base = slug(block['text'])
            name, n = base, 2
            while name in used:
                name, n = '%s-%d' % (base, n), n + 1
            block['anchor'] = name
        used.add(block['anchor'])
    carried = set(addresses(body))
    fresh = {block['anchor']: block for i, (block, _, _) in enumerate(new) if i not in matched}
    every = {block['anchor']: block for block, _, _ in new}
    lost = [a for a in addresses(old or []) if a not in carried and a not in keep]
    if lost:
        raise Problem('these addresses would disappear: %s. Say which heading keeps each: --keep OLD=NEW, NEW one of: %s'
                      % (', '.join('#' + a for a in lost), ', '.join('#' + a for a in every)))
    for was, to in keep.items():
        if was not in taken:
            raise Problem('--keep %s=%s: the post never had #%s' % (was, to, was))
        if was in carried:
            continue
        block = fresh.pop(to, None)
        if block is not None:                     # a renamed heading keeps its address
            block['anchor'] = was
            every[to] = block
        elif to in every:
            every[to].setdefault('also', []).append(was)
        else:
            raise Problem('--keep %s=%s: no heading would get #%s' % (was, to, to))
        carried.add(was)
    final = addresses(body)
    if len(final) != len(set(final)):
        raise Problem('two headings would share an address: %s' % ', '.join(sorted({a for a in final if final.count(a) > 1})))
    return body


def post_hash(doc):
    said = {k: doc.get(k) for k in PINNED}
    return hashlib.sha256(json.dumps(said, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


def visible(text):
    """the words a reader sees: a link as its words, no emphasis marks"""
    return re.sub(r'[*`~]', '', re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', text))


def first_version(site):
    """the version the numbers of the site begin with (site.json `first_version`), else None"""
    first = site.get('first_version')
    if first is None or isinstance(first, str) and re.fullmatch(r'\d+(\.\d+)*', first):
        return first
    raise Problem('site.json: first_version is a version as a string, "7.2", not %r' % first)


def before(version, first):
    return tuple(int(x) for x in version.split('.')) < tuple(int(x) for x in first.split('.'))


def old_numbers(first, name, version, title, body):
    """what carries a number from before the numbers begin: an older update has only its name and day"""
    if version is not None:
        return ['version %s' % version] if before(str(version), first) else []
    found = [n for text in [title, *[block['text'] for block, _ in headings(body)]] for n in NUMBER.findall(visible(text))]
    found += ['%s.%s' % pair for pair in NUMBER_IN_ADDRESS.findall(name)]
    return list(dict.fromkeys(n for n in found if before(n, first)))


def draft_line(title, body):
    """the line that says the changelog is not finished, else None"""
    if UNFINISHED.search(title) or UNFINISHED.search(visible(title).replace('_', ' ')):
        return title

    def marked(text, start):
        plain = visible(text).replace('_', '')
        return start.match(plain) or BRACKETED.search(plain)
    for block in body:
        if block['type'] in ('heading', 'paragraph') and marked(block['text'], DRAFT):
            return block['text']
        stack = list(block.get('items', []))
        while stack:
            item = stack.pop(0)
            if marked(item['text'], DRAFT_ITEM):
                return item['text']
            stack = item.get('items', []) + stack
    return None


def texts(body):
    """every visible string of a body"""
    for block in body:
        if 'text' in block:
            yield block['text']
        stack = list(block.get('items', []))
        while stack:
            item = stack.pop(0)
            yield item['text']
            stack = item.get('items', []) + stack


def read_source(path):
    return Path(path).read_text(encoding='utf-8-sig').replace('\r\n', '\n')


def post(content, mod, version, report, released=None, update=False, keep=None, maps=None):
    """write or check the post of one version; nothing is written without a release date"""
    found = sources(mod)
    name = address(version)
    existing = content.posts().get(name)
    path = found.get(version)
    if path is None:
        if existing:
            report.note.append('%s is posted; its file docs/changelog_v%s.md is gone, the post stays' % (name, version))
            return
        raise Problem('there is no docs/changelog_v%s.md in %s' % (version, mod))
    first = first_version(content.site())
    if first and before(version, first):
        raise Problem('the numbers of this site begin with %s: version %s has no post under its number; an older update comes '
                      'in with `changelog --import` under its name and day' % (first, version))
    text = read_source(path)
    source = hashlib.sha256(text.encode()).hexdigest()
    pin = content.ledger().get('pins', {}).get(name)
    if existing and pin and post_hash(existing) != pin:
        raise Problem('posts/%s.json was changed outside this tool: restore it (the site\'s git) before changing the post' % name)
    if existing:
        if released and released != existing['released']:
            if not update:
                raise Problem('%s is posted as released on %s, not %s; --update changes the date' % (name, existing['released'], released))
        same_text = existing.get('source_sha256') == source
        new_maps = maps is not None and maps != existing.get('maps', [])
        if same_text and not keep and not new_maps and released in (None, existing['released']):
            report.note.append('%s: already posted, its text is unchanged' % name)
            return
        if not update:
            report.person.append('the text of version %s changed since it was posted (%s); `changelog --version %s --update` takes '
                                 'the new text, addresses stay' % (version, name, version))
            return
    elif not released:
        report.note.append('docs/changelog_v%s.md is not posted: a version appears only with the date the owner released it '
                           '(`--released YYYY-MM-DD`)' % version)
        return
    released = released or existing['released']
    if not day(released):
        raise Problem('--released wants a date as 2026-11-07, not %r' % released)
    if day(released) > day(today()):
        raise Problem('%s is in the future: a version appears only after it is released' % released)
    title, body = parse(text, path.name)
    if not title or not re.search(r'(?<![\d.])%s(?![\d.]*\d)' % re.escape(version), title):
        raise Problem('%s: the title (first `# ...` line) must name version %s, it says %r' % (path.name, version, title))
    unfinished = draft_line(title, body)
    if unfinished:
        raise Problem('%s still says it is a draft ("%s"); remove that when the version is released' % (path.name, unfinished[:60]))
    if not body:
        raise Problem('%s has a title and nothing else' % path.name)
    anchor(body, existing['body'] if existing else None, keep)
    doc = {'format': FORMAT, 'address': name, 'version': version, 'title': title, 'released': released, 'language': 'en',
           'source': 'docs/' + path.name, 'source_sha256': source,
           'maps': maps if maps is not None else (existing or {}).get('maps', []), 'body': body}
    if not existing and pin and post_hash(doc) != pin:
        raise Problem('%s was posted before and posts/%s.json is gone: restore that file (the site\'s git) before posting changed '
                      'text' % (name, name))
    write_json(content.root / 'posts' / (name + '.json'), doc)
    content.issue(['post:' + name] + ['post:%s#%s' % (name, a) for a in addresses(body)], {name: post_hash(doc)})
    line = 'post %s: "%s", released %s, %d headings' % (name, title, released, len(list(headings(body))))
    (report.changed if existing else report.new).append(line)
    for sentence in texts(body):
        if UNSEEN.search(sentence):
            report.person.append('%s will show a line that is not confirmed: "%s"' % (name, sentence[:110]))


def only(value, need, may=()):
    """a dict with the needed keys and no key that is not named: what is not checked never goes public"""
    return isinstance(value, dict) and set(need) <= set(value) <= set(need) | set(may)


def words(value):
    return isinstance(value, str) and bool(value.strip())


def good_items(items):
    return isinstance(items, list) and bool(items) and all(
        only(i, ['text'], ['items']) and words(i['text']) and ('items' not in i or good_items(i['items'])) for i in items)


def good_block(b):
    kind = b.get('type') if isinstance(b, dict) else None
    if kind == 'heading':
        return (only(b, ['type', 'level', 'text'], ['anchor', 'also']) and words(b['text']) and b['level'] in range(2, 7)
                and all(isinstance(a, str) and SLUG.fullmatch(a) for a in [b.get('anchor', 'a'), *b.get('also', [])]))
    if kind == 'paragraph':
        return only(b, ['type', 'text']) and words(b['text'])
    return kind == 'list' and only(b, ['type', 'items']) and good_items(b['items'])


def old_post(row, from_files, first=None):
    """one entry of a history list -> the content file of that post"""
    if not only(row, ['address', 'title', 'released', 'body'], ['version', 'maps', 'language', 'order']):
        raise Problem('wants address, title, released, body and at most version, maps, language, order')
    name, version, released, body = row['address'], row.get('version'), row['released'], row['body']
    if not (isinstance(name, str) and SLUG.fullmatch(name)):
        raise Problem('the address is lower-case words joined by hyphens, not %r' % name)
    if version is None and name.startswith('version-'):
        raise Problem('an address starting "version-" wants its version')
    if version is not None:
        if not (isinstance(version, str) and re.fullmatch(r'\d+(\.\d+)*', version)):
            raise Problem('a version is written as a string, "6.1", not %r' % version)
        if name != address(version):
            raise Problem('version %s has the address %s' % (version, address(version)))
    if version in from_files:
        raise Problem('version %s is posted from docs/changelog_v%s.md (`changelog --version %s`)' % (version, version, version))
    if not (words(row['title']) and day(released) and day(released) <= day(today())):
        raise Problem('wants a title and a release day that has passed, as 2024-03-22')
    maps, language = row.get('maps', []), row.get('language', 'en')
    if not (isinstance(maps, list) and all(isinstance(m, str) and MAP_ID.match(m) for m in maps)):
        raise Problem('maps holds something else than map ids')
    if not (isinstance(language, str) and re.fullmatch(r'[a-z]{2,3}', language)):
        raise Problem('language wants a code as en')
    if not (isinstance(body, list) and body and all(good_block(b) for b in body)):
        raise Problem('the body is not in the content form (heading, paragraph, list)')
    marks = [('anchor' in block) for block, _ in headings(body)]
    if marks and not any(marks):
        anchor(body)
    elif not all(marks):
        raise Problem('give every heading an anchor, or none')
    if len(addresses(body)) != len(set(addresses(body))):
        raise Problem('two headings share an address')
    if draft_line(row['title'], body):
        raise Problem('it still says it is a draft')
    numbers = old_numbers(first, name, version, row['title'], body) if first else []
    if numbers:
        raise Problem('the numbers of this site begin with %s: an older update has only its name and day (title, headings, '
                      'address), not %s' % (first, ', '.join(numbers)))
    doc = {'format': FORMAT, 'address': name, 'version': version, 'title': row['title'], 'released': released,
           'language': language, 'maps': maps, 'body': body}
    if isinstance(row.get('order'), int):
        doc['order'] = row['order']
    return doc


def import_posts(content, mod, rows, report):
    """the posts from before the mod kept changelog files, once. All are checked first; a post that is there stays."""
    if not isinstance(rows, list):
        raise Problem('the history is a list of posts')
    have, pins, from_files = content.posts(), content.ledger().get('pins', {}), sources(mod)
    first = first_version(content.site())
    new, seen = [], set()
    for n, row in enumerate(rows, 1):
        name = str(row.get('address')) if isinstance(row, dict) else '?'
        if name in seen:
            raise Problem('entry %d: %s is listed twice; nothing was imported' % (n, name))
        seen.add(name)
        if name in have:
            report.note.append('%s is already posted and stays as it is' % name)
            continue
        try:
            doc = old_post(row, from_files, first)
            if pins.get(name) not in (None, post_hash(doc)):
                raise Problem('it was posted before with other words and its file is gone: restore that file')
        except Problem as e:
            raise Problem('entry %d (%s): %s; nothing was imported' % (n, name, e))
        new.append(doc)
    for doc in new:
        name = doc['address']
        write_json(content.root / 'posts' / (name + '.json'), doc)
        content.issue(['post:' + name] + ['post:%s#%s' % (name, a) for a in addresses(doc['body'])], {name: post_hash(doc)})
        for sentence in texts(doc['body']):
            if UNSEEN.search(sentence):
                report.person.append('%s will show a line that is not confirmed: "%s"' % (name, sentence[:110]))
    if new:
        days = sorted(d['released'] for d in new)
        report.new.append('imported %d posts released from %s to %s' % (len(new), days[0], days[-1]))

