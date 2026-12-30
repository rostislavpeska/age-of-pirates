#!/usr/bin/env python3
"""Keep the website of an AoE3 DE mod up to date: changelog posts, videos and live streams, game facts, checks.

    python website.py --content <folder> init --name "Age of Pirates"
    python website.py --content <folder> round [--version 7.4 --released 2027-01-31]
    python website.py --content <folder> changelog --version 7.4 --released 2027-01-31
    python website.py --content <folder> videos [update | add <link>... | import <list.json>]
    python website.py --content <folder> videos looked <link>... alone|apart|together --seen "..." [--leaders "A, B"] [--shows zpname,zpother]
    python website.py --content <folder> channel [list | add <url> | accept <key> | reject <key> | consent <key> yes|no]
    python website.py --content <folder> facts
    python website.py --content <folder> check [--links N]
    python website.py --content <folder> export --out <folder of the public files>
    python website.py --content <folder> held [list | add <key> | lift <key> | scan <folder of the finished site>]

It writes content files that know no template and no host; nothing is put online. `--dry-run` writes nothing.
The content folder can also stand in the environment variable AOP_WEBSITE_CONTENT. One run at a time works on it.
Exit: 0 done; 2 done and something needs a person; 1 failed.
"""
import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import common  # noqa: E402
import held  # noqa: E402
import played  # noqa: E402
import posts  # noqa: E402
import videos  # noqa: E402
from common import FORMAT, Content, Lock, Problem, Report, day, read_json, today, write_json  # noqa: E402



def repo_of(here):
    """the mod repository the skill is installed in (<repo>/.claude/skills/<skill>/scripts), else None: the skill folder
    on its own, as a build server takes it"""
    parents = here.parents
    return parents[3] if len(parents) > 3 and parents[1].name == 'skills' and parents[2].name == '.claude' else None


REPO = repo_of(HERE)
FACTS = HERE.parents[1] / 'aoe3de-wiki-content' / 'scripts' / 'wiki_data.py'
CONTENT_FILES = ('site.json', 'channels.json', 'videos.json', 'addresses.json')
IGNORED = ('facts/', '*.part', '.lock')
TEST_MARKS = r'AOP-TEST|\bzz ?TEST|\bZP TEST\b|lorem ipsum|(?-i:\bTODO\b|\bFIXME\b)|\bexample\.(?:com|org)\b'
# a drive letter, a network path of either slash (not the // of a web address), a file: address, a user's or a
# system folder
LOCAL_PATH = re.compile(r'(?<![A-Za-z])[A-Za-z]:(?:\\|/(?!/))|\\\\[\w.-]+\\|(?<![:\w/])//[\w.-]+/|(?i:\bfile:/)'
                        r'|\\Users\\|/Users/|/home/[a-z]'
                        r'|(?<![\w.:/-])(?:~|/(?:tmp|var|etc|opt|mnt|usr|root|srv|private|media|Volumes))/[\w.-]')
HANDLE = re.compile(r'@[\w.-]*\w')          # an e-mail address is held back too: a person decides
LINK = re.compile(r'\]\((https?://[^)\s]+)\)|(?<!\()(https?://[^\s)*]+)')


def init(folder, name, report):
    content = Content(folder)
    there = [f for f in CONTENT_FILES if (content.root / f).exists()]
    if any((content.root / 'posts').glob('*.json')):
        there.append('posts')
    if there:
        raise Problem('%s already holds content (%s); init never overwrites it' % (content.root, ', '.join(there)))
    if not name.strip():
        raise Problem('--name wants the name of the mod')
    pattern = r'\s+(?:the\s+)?'.join(re.escape(w) for w in name.split())
    write_json(content.root / 'site.json', {
        'format': FORMAT,
        'mod': {'name': name, 'names': [pattern]},
        'videos': {'feeds': True},
        'other_mods': [],               # patterns that name other mods: a video with one of them needs a close look
        'facts': {'mods': ['.'], 'nations': [], 'hand': None, 'out': 'facts/facts.json'},
        'first_version': None,          # the numbers of the site begin here: an older update has only its name and day
        'first_channels': [],           # keys of the channels that stand first; the others follow from A to Z
        'people': {'agreed': [], 'not_agreed': []},
    })
    write_json(content.root / 'channels.json', {'format': FORMAT, 'channels': [], 'proposed': [], 'rejected': []})
    write_json(content.root / 'videos.json', {'format': FORMAT, 'videos': []})
    write_json(content.root / 'addresses.json', {'format': FORMAT, 'addresses': [], 'pins': {}})
    if not common.DRY:
        (content.root / 'posts').mkdir(exist_ok=True)
        ignore = content.root / '.gitignore'
        old = ignore.read_text(encoding='utf-8') if ignore.is_file() else ''
        need = [line for line in IGNORED if line not in old.split()]
        if need:
            head = old + ('\n' if old and not old.endswith('\n') else '')
            ignore.write_text(head + '# the facts file names things of the original game: never public\n' + '\n'.join(need) + '\n',
                              encoding='utf-8', newline='\n')
    report.new.append('empty content folder %s for %s; add channels with `channel add <url>`' % (content.root, name))


def facts_file(content, site, given=None):
    """where the facts of this site lie (site.json facts.out), unless one is named"""
    return Path(given).resolve() if given else (content.root / ((site.get('facts') or {}).get('out') or 'facts/facts.json')).resolve()


def read_facts(path):
    return read_list(path) if path.is_file() else None


def facts(content, mod, report):
    """the game facts, written by the skill aoe3de-wiki-content"""
    cfg = content.site().get('facts') or {}
    command = [sys.executable, str(FACTS)]
    for part in cfg.get('mods') or ['.']:
        command += ['--mod', str((Path(mod) / part).resolve())]
    for nation in cfg.get('nations') or []:
        command += ['--nation', nation]
    if cfg.get('hand'):
        command += ['--hand', str(content.root / cfg['hand'])]
    out = facts_file(content, content.site())
    for public in (Path(mod).resolve(), REPO):
        if public and public in out.parents:
            raise Problem('site.json facts.out: the facts file never goes into the public mod repository')
    run = lambda more: subprocess.run(command + more, capture_output=True, text=True, encoding='utf-8', errors='replace')

    def failed(r):
        if r.returncode == 2 and 'not on this machine' in r.stderr:
            report.person.append('facts: the original game is not on this machine; the old facts stay')
        else:
            report.fail.append('facts: %s' % ' '.join((r.stderr or r.stdout).strip().splitlines()[-1:]))
    existed = out.is_file()
    if existed:
        r = run(['--check', str(out)])
        if r.returncode == 0:
            report.note.append('facts: up to date')
            return
        if r.returncode != 1:
            return failed(r)
        quiet = held.Held.of(content)
        lines = [line for line in r.stdout.strip().splitlines()[1:] if not quiet.found(line)]
        report.changed += ['facts %s' % line for line in lines[:15]]
        if len(lines) > 15:
            report.changed.append('facts: and %d more changes' % (len(lines) - 15))
    if common.DRY:
        return
    out.parent.mkdir(parents=True, exist_ok=True)
    part = out.with_name('facts.json.part')
    r = run(['--out', str(part)])
    if r.returncode != 0:
        return failed(r)
    os.replace(part, out)
    lines = r.stdout.strip().splitlines()
    (report.note if existed else report.new).append('facts written: %s' % (lines[0] if lines else out))
    questions = [line for line in lines if line.startswith('look at:')]
    if questions:
        report.note.append('facts: %d questions for a person, run `wiki_data.py` to read them' % len(questions))


def objections(site, text):
    """why this string may not go out, as (kind, words); a `handle` is cleared once its owner agreed"""
    marks = re.compile('|'.join([TEST_MARKS] + site.get('test_marks', [])), re.I)
    people = site.get('people') or {}
    out = []
    both = text + '\n' + posts.visible(text)          # as written (with its link addresses) and as a reader sees it
    if marks.search(both):
        out.append(('mark', 'test content'))
    if LOCAL_PATH.search(both):
        out.append(('path', 'a path of a computer'))
    out += [('person', 'a person who did not agree: %s' % name) for name in people.get('not_agreed', [])
            if re.search(r'(?<!\w)%s(?!\w)' % re.escape(name), both, re.I)]
    agreed = [h.lower() for h in people.get('agreed', [])]
    out += [('handle', h) for h in dict.fromkeys(HANDLE.findall(both)) if h.lower() not in agreed]
    return out


def channel_order(site, rows):
    """the channels of `first_channels` in that order, then the others from A to Z"""
    first = site.get('first_channels') or []
    return sorted(rows, key=lambda c: (first.index(c['key']) if c['key'] in first else len(first), c['name'].casefold()))


def check_posts(site, all_posts, report, strict=False):
    """what the posts say; `strict` is for the public files, where an open question stops the export"""
    begin = posts.first_version(site)
    for name, post in all_posts.items():
        numbers = posts.old_numbers(begin, name, post['version'], post['title'], post['body']) if begin else []
        if numbers:
            report.fail.append('%s carries %s: the numbers begin with %s, an older update has only its name and day'
                               % (name, ', '.join(numbers), begin))
        addresses = [name, *posts.addresses(post['body'])]                     # they go public too
        for text in [post['title'], *post['maps'], *posts.texts(post['body']),
                     *addresses, *(a.replace('-', ' ') for a in addresses)]:
            for kind, why in objections(site, text):
                if kind == 'handle':
                    (report.fail if strict else report.person).append(
                        '%s names %s: add it to people.agreed in site.json once that person agreed' % (name, why))
                else:
                    report.fail.append('%s in %s: "%s"' % (why, name, text[:90]))


def video_strings(v, maker):
    """everything a reader would see of one video"""
    yield maker
    for key in videos.FIELDS:
        value = v.get(key)
        for text in value if isinstance(value, list) else [value]:
            if isinstance(text, str):
                yield text


def video_doubts(site, v, maker):
    return list(dict.fromkeys(why for text in video_strings(v, maker) for _, why in objections(site, text)))


def public_post(p):
    """the fields of a post that go out"""
    row = {k: p[k] for k in ('format', *posts.PINNED)}
    if type(p.get('order')) is int:                     # which of two posts of one day is the later
        row['order'] = p['order']
    return row


def video_row(v, maker):
    """the public row of a video, built field by field: what is not named here never goes out"""
    row = {'youtube': v['youtube'], 'url': videos.WATCH + v['youtube']}
    row.update({k: v[k] for k, fits in videos.FIELDS.items() if k in v and fits(v[k])})
    row.update(channel=maker['name'], channel_url=maker.get('url'))
    return row


def guard(quiet, docs, report):
    hits = [hit for name, doc in docs.items() for hit in quiet.guard(name, doc)]
    report.fail += ['held back and still in the public files: %s' % hit for hit in hits[:20]]
    if len(hits) > 20:
        report.fail.append('held back and still in the public files: %d more places' % (len(hits) - 20))
    return hits


def integrity(content, report):
    """nothing lost, no address changed, every post as this tool wrote it"""
    channels, listed, ledger = content.channels(), content.videos()['videos'], content.ledger()
    all_posts, have = content.posts(), set()
    for name, post in list(all_posts.items()):
        missing = [k for k in posts.PINNED if k not in post]
        if missing:
            report.fail.append('posts/%s.json has no %s' % (name, ', '.join(missing)))
            del all_posts[name]
            have.add('post:' + name)
            continue
        version = post['version']
        odd = name.startswith('version-') if version is None else name != posts.address(str(version))
        if post['address'] != name or odd:
            report.fail.append('posts/%s.json calls itself %s, version %s' % (name, post['address'], post['version']))
        if not day(post['released']) or post['released'] > today():
            report.fail.append('%s has no release date that has passed: %r' % (name, post['released']))
        if not all(isinstance(m, str) and posts.MAP_ID.match(m) for m in post['maps']):
            report.fail.append('%s: maps holds something else than map ids' % name)
        found = posts.addresses(post['body'])
        if len(found) != len(set(found)):
            report.fail.append('%s: two headings share an address' % name)
        have |= {'post:' + name} | {'post:%s#%s' % (name, a) for a in found}
        pin = ledger.get('pins', {}).get(name)
        if not pin:
            report.fail.append('%s was not posted by this tool (addresses.json holds no pin of it)' % name)
        elif pin != posts.post_hash(post):
            report.fail.append('%s: the post was changed outside this tool' % name)
    ids = [v['youtube'] for v in listed]
    keys = [c['key'] for c in channels['channels']]
    have |= {'video:' + i for i in ids} | {'channel:' + k for k in keys}
    report.fail += ['lost: %s was published once and is not there any more' % a for a in ledger['addresses']
                    if a not in have and not a.startswith('held:')]
    report.fail += held.damaged(held.load(content), ledger['addresses'])
    report.fail += ['listed twice: %s' % i for i in sorted({i for i in ids if ids.count(i) > 1})]
    report.fail += ['%s: the channel %s is not in channels.json' % (v['url'], v['channel']) for v in listed if v['channel'] not in keys]
    return channels, listed, ledger, all_posts, have


def check(content, report):
    """nothing lost, no address changed, no test content, no name without a yes"""
    site = content.site()
    channels, listed, ledger, all_posts, have = integrity(content, report)
    report.person += ['%s is not in addresses.json: was it added by hand?' % a for a in sorted(have - set(ledger['addresses']))]
    quiet, makers = held.Held.of(content), {c['key']: c for c in channels['channels']}
    if quiet.entries and not report.fail:             # the guard: what would go out must hold nothing of the list
        docs = {'posts/%s.json' % name: quiet.post(public_post(p)) for name, p in all_posts.items()}
        docs['videos.json'] = [video_row(v, makers[v['channel']]) for v in listed if not quiet.video(v)]
        found = read_facts(facts_file(content, site))
        if found:
            docs['facts.json'] = quiet.facts(found)
        guard(quiet, docs, report)
    listed = [v for v in listed if not quiet.video(v)]                # held back is no question for a person
    all_posts = {name: quiet.post(p) for name, p in all_posts.items()}
    for v in listed:
        if not (v.get('published') or v.get('year')):
            report.person.append('%s has no date' % v['url'])
        if v.get('live') is None:
            report.person.append('%s: not known whether it was live; `videos add %s` asks YouTube' % (v['url'], v['url']))
    played.waiting(listed, report)
    check_posts(site, all_posts, report)
    keys = [c['key'] for c in channels['channels']]
    report.person += ['site.json first_channels names %s, which is no channel' % k
                      for k in site.get('first_channels') or [] if k not in keys and listed]
    report.person += ['%s: YouTube names another channel (%s): check whose it is' % (v['url'], v['other_maker'])
                      for v in listed if v.get('other_maker')]
    for v in listed:
        doubts = video_doubts(site, v, makers.get(v['channel'], {}).get('name', ''))
        if doubts:
            report.person.append('%s will not be exported: %s' % (v['url'], ', '.join(doubts)))
    unasked = [c['name'] for c in channels['channels'] if c.get('agreed') is None and any(v['channel'] == c['key'] for v in listed)]
    if unasked:
        report.person.append('not asked yet whether they may be named, so the export leaves their videos out: %s '
                             '(`channel consent <key> yes|no`)' % ', '.join(unasked))
    waiting = [c['key'] for c in channels['proposed']
               if not c.get('videos') or not all(quiet.video(dict(x, youtube=x['id'])) for x in c['videos'])]
    if waiting:
        report.person.append('proposed channels wait: %s (`channel accept <key>` or `reject`)' % ', '.join(waiting))


def check_links_of_posts(content, net, report, limit):
    """the links inside the posts, the longest unasked first; the days are kept in links.json"""
    found, quiet = {}, held.Held.of(content)
    for name, post in content.posts().items():
        for text in posts.texts(quiet.post(post)['body']):
            for marked, bare in LINK.findall(text):
                found.setdefault(marked or bare, name)
    if not found:
        return
    state = read_json(content.root / 'links.json', {'format': FORMAT, 'checked': {}})
    asked = fine = 0
    for url in sorted(found, key=lambda u: state['checked'].get(u, ''))[:limit]:
        state['checked'][url] = today()           # noted first: a link that answers 429 must not stand first for ever
        try:
            status, _ = net.get(url)
        except videos.TooMany:
            report.person.append('links in posts: "too many requests" at %s, the rest waits for another run' % url)
            break
        asked += 1
        if 200 <= status < 400:
            fine += 1
        else:
            report.person.append('%s: the link %s does not answer (%s)' % (found[url], url, status or 'no connection'))
    write_json(content.root / 'links.json', state)
    report.note.append('links in posts: %d of %d asked answer, %d not asked this time' % (fine, asked, len(found) - asked))


def export(content, mod, folder, report, given_facts=None):
    """the public files: released posts, videos only of makers who agreed, and the facts; nothing of the held back list.
    Written only when the posts and the guard pass"""
    out = Path(folder).resolve()
    for forbidden in (content.root.resolve(), mod, REPO):
        if forbidden and (out == forbidden or forbidden in out.parents):
            raise Problem('the export goes outside the content folder and the mod')
    site = content.site()
    channels, listed, _, all_posts, _ = integrity(content, report)
    quiet = held.Held.of(content)
    public = {}
    if not report.fail:
        public = {name: quiet.post(public_post(p)) for name, p in all_posts.items()}
        check_posts(site, public, report, strict=True)
    if report.fail:
        report.fail.append('nothing was exported')
        return
    by_key = {c['key']: c for c in channels['channels']}
    shown, left, doubted, seen = [], Counter(), [], set()
    for v in listed:
        maker = by_key[v['channel']]
        if quiet.video(v):
            continue
        elif maker.get('agreed') is not True:
            left['the maker was not asked or said no'] += 1
        elif v.get('gone'):
            left['gone'] += 1
        elif played.answer(v) is None:
            left['nobody looked yet which mods are on'] += 1
        elif played.answer(v) == 'together':
            left['another mod is on in the same game'] += 1
        elif v.get('other_maker'):
            left['YouTube names another channel than the list'] += 1
        elif type(v.get('live')) is not bool:
            left['live or not is unknown'] += 1
        elif not re.fullmatch(r'[\w-]{11}', str(v['youtube'])) or not str(maker.get('url')).startswith('https://www.youtube.com/'):
            left['not a YouTube video and channel'] += 1
        else:
            row = video_row(v, maker)
            doubts = video_doubts(site, row, maker['name'])
            if doubts:
                doubted.append('%s is left out of the export: %s' % (row['url'], ', '.join(doubts)))
            else:
                shown.append(row)
                seen.add(maker['key'])
    report.note += ['%d videos left out: %s' % (n, why) for why, n in left.items()]
    report.person += doubted
    docs = {'posts/%s.json' % name: doc for name, doc in public.items()}
    docs['videos.json'] = {'format': FORMAT, 'videos': shown}                     # the one list: the site's search reads it
    docs['channels.json'] = {'format': FORMAT, 'channels': [
        {'name': c['name'], 'url': c['url'], 'language': c.get('language')}
        for c in channel_order(site, [by_key[k] for k in seen])]}
    facts_path = facts_file(content, site, given_facts)
    found = read_facts(facts_path)
    if found:
        docs['facts.json'] = quiet.facts(found)
    elif given_facts:
        raise Problem('there is no facts file %s' % facts_path)
    else:
        report.note.append('no facts file at %s: the export holds no facts.json' % facts_path)
    if guard(quiet, docs, report):
        report.fail.append('nothing was exported')
        return
    for name, doc in docs.items():
        write_json(out / name, doc)
    if not found and not common.DRY:
        (out / 'facts.json').unlink(missing_ok=True)      # one of an earlier export must not be built from
    report.new.append('public files in %s: %d posts, %d videos%s' % (out, len(public), len(shown), ', the facts' if found else ''))


def scan(content, folder, given_facts, report):
    """the finished site, before it goes live: nothing of the held back list in a file or a file name"""
    if not Path(folder).is_dir():
        raise Problem('held scan needs the folder of the finished site, not %s' % folder)
    quiet = held.Held.of(content)
    facts_path = facts_file(content, content.site(), given_facts)
    if given_facts and not facts_path.is_file():
        raise Problem('there is no facts file %s' % facts_path)
    files, hits = quiet.scan(folder, read_facts(facts_path))
    if not files:
        raise Problem('there is no file in %s' % folder)
    report.fail += ['held back and in the finished site: %s' % hit for hit in hits[:20]]
    if len(hits) > 20:
        report.fail.append('held back and in the finished site: %d more places' % (len(hits) - 20))
    report.note.append('%d files looked at, %d places of the held back list' % (files, len(hits)))


def held_command(args, content, report):
    if args.action == 'list':
        held.listing(content, facts_file(content, content.site(), args.facts), report)
    elif not args.value:
        raise Problem('held %s needs a %s' % (args.action, 'folder' if args.action == 'scan' else 'key'))
    elif args.action == 'scan':
        scan(content, args.value, args.facts, report)
    elif args.action == 'add':
        values = {kind: getattr(args, kind) for kind in held.LISTS}
        held.add(content, args.value, args.name, args.reason, args.by, args.owner_word, values, report)
        check(content, report)
    else:
        held.lift(content, args.value, args.by, args.owner_word, report)
        check(content, report)


def round_(content, mod, args, net, report):
    """the whole round, in the order a release needs it"""
    found = posts.sources(mod)
    have = content.posts()
    if args.released and not args.version:
        raise Problem('--released needs --version')
    if args.version and args.version not in found:
        raise Problem('there is no docs/changelog_v%s.md in %s' % (args.version, mod))
    for version in found:
        named = version == args.version
        if named or posts.address(version) in have:
            posts.post(content, mod, version, report, released=args.released if named else None, maps=args.maps if named else None)
        else:
            report.note.append('docs/changelog_v%s.md is not posted: not released, or not posted yet' % version)
    for name, post in have.items():
        if post.get('source') and post['version'] not in found:
            report.note.append('%s: its changelog file is gone, the post stays' % name)
    if not args.no_videos:
        videos.update(content, net, report)
    if not args.no_facts:
        facts(content, mod, report)
    if args.links and not args.no_videos:
        videos.check_links(content, net, args.links, report)
        check_links_of_posts(content, net, report, args.links)
    check(content, report)


def map_ids(text):
    ids = [m.strip() for m in text.split(',') if m.strip()]
    wrong = [m for m in ids if not posts.MAP_ID.match(m)]
    if wrong:
        raise argparse.ArgumentTypeError('--maps wants map ids such as zpname, not: %s' % ', '.join(wrong))
    return ids


def keep_pair(text):
    old, sign, new = text.partition('=')
    if not sign or not old.lstrip('#') or not new.lstrip('#'):
        raise argparse.ArgumentTypeError('--keep wants OLD=NEW, not %r' % text)
    return old.lstrip('#'), new.lstrip('#')


def parser():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--content', help='the content folder of the website (else AOP_WEBSITE_CONTENT)')
    p.add_argument('--mod', default=REPO and str(REPO), help='the mod folder with docs/ and data/ (default: this repository)')
    p.add_argument('--dry-run', action='store_true', help='read and report, write nothing')
    sub = p.add_subparsers(dest='command', required=True)
    sub.add_parser('init').add_argument('--name', required=True, help='the name of the mod, as a video title writes it')
    r = sub.add_parser('round')
    r.add_argument('--version')
    r.add_argument('--released', help='the day the owner released it, YYYY-MM-DD')
    r.add_argument('--maps', type=map_ids, help='ids of the new maps, comma separated')
    r.add_argument('--no-videos', action='store_true')
    r.add_argument('--no-facts', action='store_true')
    r.add_argument('--links', type=int, default=20, help='how many links to ask about (0: none)')
    c = sub.add_parser('changelog')
    c.add_argument('--version')
    c.add_argument('--import', dest='history', metavar='LIST', help='once: the posts from before the changelog files (JSON)')
    c.add_argument('--released')
    c.add_argument('--maps', type=map_ids)
    c.add_argument('--update', action='store_true', help='take the changed text of a posted version; addresses stay')
    c.add_argument('--keep', type=keep_pair, action='append', default=[], help='OLD=NEW: the heading that would get #NEW keeps #OLD')
    v = sub.add_parser('videos')
    v.add_argument('action', nargs='?', default='update', choices=['update', 'add', 'import', 'looked'])
    v.add_argument('values', nargs='*', help='add: links; import: the file; looked: links, then alone, apart or together')
    v.add_argument('--seen', help='looked: what was seen, and at which moments of the video')
    v.add_argument('--leaders', default=[], type=lambda text: [x.strip() for x in text.split(',') if x.strip()],
                   help='looked: the leaders of the computer in the score list, comma separated: compared with the game and the mod')
    v.add_argument('--shows', default=[], type=lambda text: [x.strip() for x in text.split(',') if x.strip()],
                   help='looked: the ids of the maps and natives in it (and of units the title names), comma separated')
    h = sub.add_parser('channel')
    h.add_argument('action', nargs='?', default='list', choices=['list', 'add', 'accept', 'reject', 'consent', 'hear'])
    h.add_argument('value', nargs='?')
    h.add_argument('answer', nargs='?', choices=['yes', 'no'])
    h.add_argument('--language', help='en, es, ko, zxx (without words): what is spoken, not what the title says')
    h.add_argument('--name')
    sub.add_parser('facts')
    sub.add_parser('check').add_argument('--links', type=int, default=0)
    e = sub.add_parser('export')
    e.add_argument('--out', required=True)
    e.add_argument('--facts', help='the facts file to filter (default: site.json facts.out)')
    k = sub.add_parser('held', help='what the owner decided not to publish')
    k.add_argument('action', nargs='?', default='list', choices=['list', 'add', 'lift', 'scan'])
    k.add_argument('value', nargs='?', help='add, lift: the key of the entry; scan: the folder of the finished site')
    k.add_argument('--name')
    k.add_argument('--reason')
    k.add_argument('--by', help='who decided')
    k.add_argument('--owner-word', help='the sentence the owner said, quoted: add and lift work on nothing else')
    for kind in held.LISTS:
        k.add_argument('--' + kind, default=[], type=lambda text: [x.strip() for x in text.split(',') if x.strip()],
                       help='comma separated')
    k.add_argument('--facts')
    return p


def content_folder(given):
    given = given or os.environ.get('AOP_WEBSITE_CONTENT')
    if not given:
        raise Problem('say where the content of the website lives: --content <folder> (or AOP_WEBSITE_CONTENT)')
    return Path(given)


def read_list(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except (OSError, ValueError) as e:
        raise Problem('the list %s cannot be read: %s' % (path, e))


def command(args, content, mod, net, report):
    if mod is None and args.command in ('round', 'changelog', 'facts'):
        raise Problem('say where the mod is: --mod <folder>')
    if args.command == 'round':
        round_(content, mod, args, net, report)
    elif args.command == 'changelog':
        if args.history:
            posts.import_posts(content, mod, read_list(args.history), report)
        elif args.version:
            posts.post(content, mod, args.version, report, released=args.released, update=args.update, keep=dict(args.keep), maps=args.maps)
        else:
            raise Problem('changelog needs --version or --import')
        check(content, report)
    elif args.command == 'videos':
        if args.action == 'update':
            videos.update(content, net, report)
        elif not args.values:
            raise Problem('videos %s needs %s' % (args.action, 'a file' if args.action == 'import' else 'links'))
        elif args.action == 'add':
            videos.add(content, net, args.values, report)
        elif args.action == 'looked':
            if len(args.values) < 2:
                raise Problem('videos looked <link>... alone|apart|together --seen "..."')
            videos.looked(content, args.values[:-1], args.values[-1], args.seen, args.leaders, mod, report,
                          args.shows, read_facts(facts_file(content, content.site())))
        else:
            videos.import_list(content, read_list(args.values[0]), report)
    elif args.command == 'channel':
        if args.action != 'list' and not args.value:
            raise Problem('channel %s needs a %s' % (args.action, 'link' if args.action == 'add' else 'key'))
        if args.action == 'consent' and not args.answer:
            raise Problem('channel consent <key> yes|no')
        videos.channel(content, args.action, report, args.value, net, args.language, args.name, args.answer)
    elif args.command == 'facts':
        facts(content, mod, report)
    elif args.command == 'check':
        if args.links:
            videos.check_links(content, net, args.links, report)
            check_links_of_posts(content, net, report, args.links)
        check(content, report)
    elif args.command == 'export':
        export(content, mod, args.out, report, args.facts)
    elif args.command == 'held':
        held_command(args, content, report)


def run(args, net, report):
    folder = content_folder(args.content).resolve()
    mod = Path(args.mod).resolve() if args.mod else None
    for outside in (mod, REPO):
        if outside and (folder == outside or outside in folder.parents):
            raise Problem('the content folder stays outside the mod: the mod repository is public and the folder ships nowhere')
    if args.command == 'init':
        with Lock(folder):
            return init(folder, args.name, report)
    content = Content(folder)
    content.site()                              # a wrong folder is said before anything is made in it
    if args.command in ('channel', 'held') and args.action in ('list', 'scan'):
        command(args, content, mod, net, report)
    else:
        with Lock(folder):
            command(args, content, mod, net, report)
    held.Held.of(content).note(report)


def main(argv=None, net=None):
    for stream in (sys.stdout, sys.stderr):
        stream.reconfigure(encoding='utf-8', errors='replace')
    args = parser().parse_args(argv)
    common.DRY = args.dry_run
    report = Report()
    try:
        run(args, net or videos.Net(), report)
    except Problem as e:
        report.fail.append(str(e))
    except videos.TooMany:
        report.person.append('YouTube said "too many requests": run again later')
    except (OSError, ValueError, KeyError, TypeError, AttributeError, re.error) as e:
        report.fail.append('stopped on something unexpected in the files or the input: %s: %s' % (type(e).__name__, e))
    finally:
        common.DRY = False
    print(report.text())
    if args.dry_run:
        print('(dry run: nothing was written)')
    return report.code()


if __name__ == '__main__':
    sys.exit(main())
