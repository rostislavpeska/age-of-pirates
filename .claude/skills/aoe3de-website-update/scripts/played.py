"""Which mods are on in a video. One that shows this mod together with another one in the same game is never published:
its mistakes come from the mix, and a reader takes them for ours. Two mods one after the other are fine.

A title cannot decide it: some name both mods and play them one after the other, some name only this mod and play both at
once. So every video waits until somebody looked at the games in it and wrote down what was seen. The score list settles
it: a leader of the computer who is neither in the texts of the game nor in those of the mod comes from another mod.
"""
import re
import subprocess
import sys
from pathlib import Path

from common import Problem, today

ANSWERS = {'alone': 'only this mod', 'apart': 'other mods too, one after the other', 'together': 'another mod in the same game'}
BARTOOL = Path(__file__).resolve().parents[2] / 'aoe3de-bar-archives' / 'scripts' / 'bartool.py'
GAME_TEXTS = 'Data/strings/English/stringtabley.xml.XMB'
SHOWN = 10          # waiting videos named one by one in a report


def fits(value):
    return (isinstance(value, dict) and value.get('mods') in ANSWERS and isinstance(value.get('seen'), str)
            and bool(value['seen'].strip()))


def answer(v):
    """alone, apart or together; None when nobody looked"""
    return v['play']['mods'] if fits(v.get('play')) else None


def hint(site, *texts):
    """the other mods that the title or the description names: a reason to look closely, never an answer"""
    found = [m[0] for p in site.get('other_mods') or [] for t in texts for m in [re.search(p, t or '', re.I)] if m]
    return ', '.join(dict.fromkeys(found))


def waiting(rows, report):
    """one line for the videos nobody looked at yet"""
    rows = [v for v in rows if answer(v) is None and not v.get('gone')]
    if rows:
        named = ['%s%s' % (v['url'], ' (names %s)' % v['names_mods'] if v.get('names_mods') else '') for v in rows[:SHOWN]]
        report.person.append('%d not shown until somebody looked which mods are on (`videos looked <link> alone|apart|together '
                             '--seen "..."`): %s%s' % (len(rows), ', '.join(named), ' and more' if len(rows) > SHOWN else ''))


def texts(mod):
    """the texts of the game and of the mod in English, or None without the game"""
    try:
        r = subprocess.run([sys.executable, str(BARTOOL), 'cat', GAME_TEXTS], capture_output=True, timeout=300)
    except (OSError, subprocess.SubprocessError):
        return None
    if r.returncode or not r.stdout:
        return None
    files = sorted((Path(mod) / 'data' / 'strings' / 'english').glob('*.xml')) if mod else []
    return '\n'.join([r.stdout.decode('utf-8', 'replace')] + [f.read_text(encoding='utf-8-sig', errors='replace') for f in files])


def strangers(leaders, known):
    """the leaders that no text knows. Only whole texts count: a name inside another word or sentence is no leader"""
    said = {re.sub(r'\s+', ' ', t).strip().casefold() for t in re.findall(r'>([^<>]+)<', known)}
    return [n for n in leaders if re.sub(r'\s+', ' ', n).strip().casefold() not in said]


def pages(shows, facts):
    """the ids of what a video shows, as the facts file writes them, without the kind in front. Without that file as given"""
    if not facts:
        return shows
    there = {t['id'].split(':', 1)[-1].casefold(): t['id'].split(':', 1)[-1] for t in facts.get('things', [])}
    wrong = [s for s in shows if s.split(':', 1)[-1].casefold() not in there]
    if wrong:
        raise Problem('the mod has nothing with the id %s: look it up in the facts file' % ', '.join(wrong))
    return list(dict.fromkeys(there[s.split(':', 1)[-1].casefold()] for s in shows))


def looked(rows, mods, seen, leaders, mod, report, shows=()):
    """write down what somebody saw in these videos"""
    if mods not in ANSWERS:
        raise Problem('say one of %s' % ', '.join('%s (%s)' % kv for kv in ANSWERS.items()))
    if not (seen or '').strip():
        raise Problem('--seen says what was seen, and at which moments: without it nobody can check the answer later')
    if leaders:
        known = texts(mod)
        if known is None:
            report.person.append('the leaders were not compared: the original game is not on this machine')
        else:
            foreign = strangers(leaders, known)
            if foreign and mods != 'together':
                raise Problem('neither the game nor this mod knows %s: another mod is on in that game, the answer is '
                              '"together". A person who plays is no leader: leave the name out' % ', '.join(foreign))
            if not foreign and mods == 'together':
                report.note.append('all these leaders belong to the game or to this mod: --seen must name another proof')
    for v in rows:
        before = answer(v)
        v['play'] = {'mods': mods, 'seen': seen.strip(), 'day': today()}
        if shows and list(shows) != v.get('of'):
            v['of'] = list(shows)
            report.changed.append('%s shows %s' % (v['url'], ', '.join(shows)))
        if before != mods:
            report.changed.append('%s: %s%s' % (v['url'], ANSWERS[mods], ', never shown' if mods == 'together' else ''))
