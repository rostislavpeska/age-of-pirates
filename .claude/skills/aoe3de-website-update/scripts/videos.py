"""Videos and live streams about the mod, from the known channels and from links a person brings.

Only links and facts are kept, nothing is downloaded. The known channels are read through YouTube's public feeds: one of all
uploads, one of the live streams (YouTube's own split, playlist `UULV...`). Each feed holds the newest 15, so a run every
week or so misses nothing; a gap is reported. Where those lists cannot tell whether a video was live, the page of the video
is asked for YouTube's own mark. Requests are few and slow, and the first "too many requests" ends the run. A new channel
is never added by the tool: it waits under `proposed` for a person.
"""
import html
import http.client
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from collections import Counter

import held
import played
from common import Problem, day, today

FEED = 'https://www.youtube.com/feeds/videos.xml?'
WATCH = 'https://www.youtube.com/watch?v='
OEMBED = 'https://www.youtube.com/oembed?format=json&url='
NS = {'a': 'http://www.w3.org/2005/Atom', 'yt': 'http://www.youtube.com/xml/schemas/2015', 'media': 'http://search.yahoo.com/mrss/'}
WINDOW = 15          # what a feed holds
REMEMBER = 60        # ids kept per channel and feed, to see a gap
SPOKEN = 3       # how many videos of a new channel are asked what YouTube hears
PAGES = 20           # video pages asked per channel and run at most, for the live mark
ABSENT = 'absent'    # YouTube has no such list (404): it says nothing about any video

DURATION = re.compile(r'\d{1,3}:\d\d(?::\d\d)?')
WORD = re.compile(r'[a-z0-9-]{1,30}')
IDENT = re.compile(r'[A-Za-z0-9_-]{1,60}')
LANGUAGE = re.compile(r'[a-z]{2,3}(?:-[A-Za-z0-9]{2,4})?')


def _fits(pattern):
    return lambda x: isinstance(x, str) and bool(pattern.fullmatch(x))


# what a video may carry besides its id and maker, and what each field must look like; nothing else is ever exported
FIELDS = {
    'title': lambda x: isinstance(x, str),
    'name': lambda x: isinstance(x, str),
    'long': _fits(DURATION),
    'part': _fits(WORD),
    'of': lambda x: isinstance(x, list) and all(isinstance(i, str) and IDENT.fullmatch(i) for i in x),
    'year': lambda x: type(x) is int and 2000 <= x <= 2100,
    'published': lambda x: day(x) is not None,
    'language': _fits(LANGUAGE),
    'live': lambda x: type(x) is bool,
}


class TooMany(Exception):
    """YouTube answered 429: no more requests in this run"""


class Net:
    """one request at a time, never faster than `delay`, and none after a 429"""

    def __init__(self, delay=3.0):
        self.delay, self.last, self.stopped = delay, 0.0, False
        # no cookies: nothing is accepted on YouTube's behalf, and a page stored cookies would turn into its consent screen
        self.opener = urllib.request.build_opener()
        self.opener.addheaders = [('User-Agent', 'website-update/1.0'), ('Accept-Language', 'en')]

    def get(self, url):
        """(status, text); status 0 when nothing answered"""
        if self.stopped:
            raise TooMany()
        time.sleep(max(0.0, self.last + self.delay - time.monotonic()))
        url = urllib.parse.quote(url, safe=":/?&=%#@+,;!$'()*-._~")     # a channel address may hold any letters
        try:
            with self.opener.open(url, timeout=30) as answer:
                return answer.status, answer.read().decode('utf-8', 'replace')
        except urllib.error.HTTPError as e:
            if e.code == 429:
                self.stopped = True
                raise TooMany()
            return e.code, ''
        except (OSError, ValueError, http.client.HTTPException):
            return 0, ''
        finally:
            self.last = time.monotonic()


def video_id(text):
    """the 11 characters of a video from a link or the id itself"""
    text = text.strip()
    if re.fullmatch(r'[\w-]{11}', text):
        return text
    url = urllib.parse.urlparse(text if '//' in text else 'https://' + text)
    host = (url.hostname or '').removeprefix('www.').removeprefix('m.')
    if host == 'youtu.be':
        found = url.path[1:]
    elif host in ('youtube.com', 'youtube-nocookie.com'):
        part = re.match(r'/(?:shorts|live|embed|v)/([^/]+)', url.path)
        found = part[1] if part else urllib.parse.parse_qs(url.query).get('v', [''])[0]
    else:
        found = ''
    if not re.fullmatch(r'[\w-]{11}', found):
        raise Problem('not a YouTube video link: %s' % text)
    return found


def parse_feed(text, channel_id):
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        raise Problem('the answer is not a feed')
    if root.tag != '{%s}feed' % NS['a']:
        raise Problem('the answer is not a feed')
    out = []
    for entry in root.findall('a:entry', NS):
        found = entry.findtext('yt:videoId', '', NS)
        if not re.fullmatch(r'[\w-]{11}', found) or entry.findtext('yt:channelId', '', NS) != channel_id:
            raise Problem('the feed holds something else than videos of this channel')
        out.append({'id': found, 'title': entry.findtext('a:title', '', NS).strip(),
                    'published': entry.findtext('a:published', '', NS),
                    'description': entry.findtext('media:group/media:description', '', NS) or '',
                    'author': entry.findtext('a:author/a:name', '', NS)})
    return out


def names_mod(site, entry):
    words = entry['title'] + '\n' + entry.get('description', '')
    return any(re.search(p, words, re.I) for p in site['mod']['names'])


def feed(net, query, channel_id):
    """the entries, ABSENT for a list YouTube does not have, None when it could not be read"""
    status, text = net.get(FEED + query)
    if status == 404:
        return ABSENT
    if status != 200:
        return None
    try:
        return parse_feed(text, channel_id)
    except Problem:
        return None


def live_mark(entry, lives):
    """True, False, or None when the list of live streams cannot tell"""
    if lives is None or lives == ABSENT:
        return None
    if any(x['id'] == entry['id'] for x in lives):
        return True
    if len(lives) < WINDOW or entry['published'] >= min(x['published'] for x in lives):
        return False
    return None      # older than the newest 15 live streams: it may be one of the older ones


def watch_mark(net, found):
    """YouTube's own mark on the page of the video: True, False, or None when the page does not say"""
    _, page = net.get(WATCH + found)
    hit = re.search(r'"isLiveContent":(true|false)', page)
    return None if not hit else hit[1] == 'true'


def oembed(net, url):
    """(200, facts) when YouTube answers for the video; else (status or "no proper answer", None)"""
    status, text = net.get(OEMBED + urllib.parse.quote(url, safe=''))
    if status != 200:
        return status, None
    try:
        meta = json.loads(text)
    except ValueError:
        meta = None
    if not isinstance(meta, dict) or not all(isinstance(meta.get(k), str) and meta[k] for k in ('title', 'author_name', 'author_url')):
        return 'no proper answer', None
    return 200, meta


def original_audio(page):
    """the language of the original audio where YouTube offers more than one (its own dubs), else nothing"""
    tracks = []
    for text in re.findall(r'"audioTrack":(\{[^{}]*\})', page):
        try:
            tracks.append(json.loads(text))
        except ValueError:
            pass
    dubbed = any(t.get('isAutoDubbed') for t in tracks)
    return {str(t.get('id', '')).split('.')[0].split('-')[0] for t in tracks
            if str(t.get('displayName', '')).endswith(' original') or dubbed and not t.get('isAutoDubbed')} - {''}


def heard_on(page):
    """what YouTube hears on the page of a video: the original audio it names, else the languages of its automatic
    captions; None when the page does not say"""
    if '"videoDetails"' not in page:
        return None
    original = original_audio(page)
    if original:                  # a dubbed video has captions for every dub too
        return original
    at = page.find('"captionTracks":')
    if at < 0:
        return set()
    try:
        tracks, _ = json.JSONDecoder().raw_decode(page, at + len('"captionTracks":'))
        return {str(t.get('languageCode', '')).split('-')[0] for t in tracks if t.get('kind') == 'asr'} - {''}
    except (ValueError, TypeError, AttributeError):
        return None


def hear(net, ids, report):
    """what YouTube hears on the newest videos of a channel: {'es': 2, 'none': 1}. A hint: it can mishear"""
    count = Counter()
    for found in ids[:SPOKEN]:
        try:
            status, page = net.get(WATCH + found)
        except TooMany:
            report.person.append('YouTube said "too many requests": the language was not checked on every video')
            break
        spoken = heard_on(page) if status == 200 else None
        if spoken is not None:
            count.update(spoken or ['none'])
    return dict(count)


def said(heard):
    if not heard:
        return 'YouTube did not say what it hears'
    return 'YouTube hears ' + ', '.join('%s on %d' % ('no speech' if k == 'none' else k, n)
                                        for k, n in sorted(heard.items(), key=lambda kv: (-kv[1], kv[0]))) + ' of its newest videos'


def give_language(net, row, ids, language, report):
    """the language of a new channel: a person says it, after what YouTube hears; never the titles"""
    if language and not re.fullmatch(r'[a-z]{2,3}', language):
        raise Problem('--language wants a code as en, es, ko or zxx (without words), not %r' % language)
    heard = hear(net, ids, report)
    if not language:
        raise Problem('say the language of %s with --language (en, es, ko, zxx = without words). %s. Listen to one video; '
                      'never go by the title' % (row['name'], said(heard)))
    row['language'] = language
    if not heard:
        report.person.append('the language of %s is not checked: %s (`channel hear %s` later)' % (row['name'], said(heard), row['key']))
        return
    row['heard'] = heard
    if not (language in heard or language == 'zxx' and 'none' in heard):
        report.person.append('you say %s for %s, but %s: listen to one video' % (language, row['name'], said(heard)))


def merged(new, old):
    return list(dict.fromkeys(new + old))[:REMEMBER]


def read_channel(net, site, channel, known, report):
    """the videos of one channel that are about the mod or already listed, with their live mark"""
    cid = channel['id']
    status, text = net.get(FEED + 'channel_id=' + cid)
    if status != 200:
        report.person.append('the feed of %s did not answer (%s): its new videos are not read' % (channel['name'], status or 'no connection'))
        return []
    try:
        uploads = parse_feed(text, cid)
    except Problem as e:
        report.person.append('the feed of %s changed its shape (%s): YouTube may have changed its feeds' % (channel['name'], e))
        return []
    lives = feed(net, 'playlist_id=UULV' + cid[2:], cid)
    if lives == [] and channel.get('seen_live'):
        lives = None                                  # it had live streams before: an empty answer proves nothing
    if lives is None:
        report.person.append('the list of live streams of %s did not answer: new videos of it wait for the live mark' % channel['name'])
    streams = lives if isinstance(lives, list) else []
    found = {x['id']: x for x in uploads}
    for x in streams:
        found.setdefault(x['id'], x)
    longer = None                                     # the list of long videos that were not live, read only when needed
    gap = channel.get('seen') and len(uploads) >= WINDOW and not {x['id'] for x in uploads} & set(channel['seen'])
    if gap:
        longer = feed(net, 'playlist_id=UULF' + cid[2:], cid)
        for x in longer if isinstance(longer, list) else []:
            found.setdefault(x['id'], x)
        report.person.append('%s published more than the feed holds since the last run: older videos may be missed, look at %s'
                             % (channel['name'], channel['url']))
    if channel.get('seen_live') and len(streams) >= WINDOW and not {x['id'] for x in streams} & set(channel['seen_live']):
        report.person.append('%s broadcast more than 15 live streams since the last run: some may be missed' % channel['name'])
    author = next((x['author'] for x in uploads if x['author']), '')
    if author and author != channel['name']:
        report.note.append('the channel %s now calls itself "%s"; the name on the site stays until you change channels.json' % (channel['name'], author))
    out, pages = [], 0
    for x in found.values():
        if x['id'] not in known and not names_mod(site, x):
            continue
        x['live'] = live_mark(x, lives)
        if x['live'] is None and lives is not None and (x['id'] not in known or known[x['id']].get('live') is None):
            if longer is None:
                longer = feed(net, 'playlist_id=UULF' + cid[2:], cid)
            if isinstance(longer, list) and any(v['id'] == x['id'] for v in longer):
                x['live'] = False
            elif pages < PAGES:
                pages += 1
                x['live'] = watch_mark(net, x['id'])
        out.append(x)
    channel['seen'] = merged([x['id'] for x in uploads], channel.get('seen', []))
    if streams:
        channel['seen_live'] = merged([x['id'] for x in streams], channel.get('seen_live', []))
    return out


def label(v):
    """what a reader sees: the short name a person wrote, else YouTube's title"""
    return v.get('name') or v.get('title') or v['youtube']


def entry_of(found, channel, live, site):
    row = {'youtube': found['id'], 'url': WATCH + found['id'], 'title': found['title'], 'channel': channel['key'],
           'published': found['published'][:10] or None, 'language': channel.get('language'), 'live': live, 'added': today()}
    named = found.get('names_mods') or played.hint(site, found['title'], found.get('description'))
    return dict(row, names_mods=named) if named else row


def update(content, net, report):
    """read every known channel and add what is new about the mod"""
    site, channels, videos = content.site(), content.channels(), content.videos()
    if not site.get('videos', {}).get('feeds', True):
        report.note.append('reading the feeds is switched off in site.json (videos.feeds): bring links with `videos add`')
        return
    known = {v['youtube']: v for v in videos['videos']}
    before = set(known)
    names = {c['key']: c['name'] for c in channels['channels']}
    quiet = held.Held.of(content)
    read = 0
    for channel in channels['channels']:
        try:
            found = read_channel(net, site, channel, known, report)
        except TooMany:
            report.person.append('YouTube said "too many requests" after %d of %d channels: run again later' % (read, len(channels['channels'])))
            break
        read += 1
        for x in found:
            old = known.get(x['id'])
            if old is None:
                new = entry_of(x, channel, x['live'], site)
                videos['videos'].append(new)                      # kept, so that lifting brings it back
                known[x['id']] = new
                if quiet.video(new):                              # judged by what the export reads
                    continue
                report.new.append('%s: "%s" by %s (%s)' % ('live stream' if x['live'] else 'video', x['title'], names[channel['key']], new['published']))
                if x['live'] is None:
                    report.person.append('%s: not known whether it was live; `videos add %s` asks YouTube again' % (x['title'], new['url']))
                continue
            if x['title'] and x['title'] != old.get('title'):
                if old.get('title') and not quiet.video(old):
                    report.changed.append('title of %s: "%s" -> "%s"' % (old['url'], old['title'], x['title']))
                old['title'] = x['title']
            if x['live'] is not None and old.get('live') is None or x['live'] is True and old.get('live') is False:
                if not quiet.video(old):
                    report.changed.append('"%s" is %s' % (label(old), 'a live stream' if x['live'] else 'a video'))
                old['live'] = x['live']
            if x['published'] and not old.get('published'):
                old['published'] = x['published'][:10]
                old.pop('year', None)
    played.waiting([v for v in videos['videos'] if v['youtube'] not in before and not quiet.video(v)], report)
    content.save_videos(videos)
    content.save_channels(channels)


def look_up(net, found):
    """title and maker (oEmbed), then channel id, day and live mark from the page of the video (`isLiveContent`)"""
    status, meta = oembed(net, WATCH + found)
    if status != 200:
        raise Problem('YouTube does not answer for the video %s (%s): gone, private, or not a video' % (found, status))
    _, page = net.get(WATCH + found)

    def first(pattern):
        hit = re.search(pattern, page)
        return hit[1] if hit else None
    live, words = first(r'"isLiveContent":(true|false)'), first(r'"shortDescription":("(?:[^"\\]|\\.)*")')
    try:
        words = json.loads(words or '""')
    except ValueError:
        words = ''
    return {'id': found, 'title': meta['title'], 'author': meta['author_name'], 'author_url': meta['author_url'],
            'channel_id': first(r'"channelId":"(UC[\w-]{22})"'), 'published': first(r'"publishDate":"(\d{4}-\d\d-\d\d)') or '', 'description': words,
            'live': None if live is None else live == 'true'}


def channel_of(rows, cid):
    """the row of this maker. YouTube's channel id decides: a shared address or name never stands in for another id"""
    return next((row for row in rows if cid and row.get('id') == cid), None)


def add(content, net, links, report):
    """videos a person brings: a known channel gets them, a new channel is only proposed"""
    site, channels, videos, quiet = content.site(), content.channels(), content.videos(), held.Held.of(content)
    known = {v['youtube']: v for v in videos['videos']}
    before = set(known)
    for link in links:
        try:
            found = video_id(link)
            old = known.get(found)
            if old and old.get('live') is not None:
                report.note.append('already listed: %s' % old['url'])
                continue
            x = look_up(net, found)
        except TooMany:
            report.person.append('YouTube said "too many requests": run again later')
            break
        except Problem as e:
            report.fail.append(str(e))            # the other links are still read
            continue
        if old:
            listed = next((c for c in channels['channels'] if c['key'] == old['channel']), {})
            if x['channel_id'] != listed.get('id'):          # its maker's yes must not cover another channel's video
                report.person.append('%s is listed under %s, but YouTube does not give it that channel\'s id: check whose it is; '
                                     'nothing was changed' % (old['url'], listed.get('name', old['channel'])))
            elif x['live'] is not None:
                old['live'] = x['live']
                report.changed.append('"%s" is %s' % (label(old), 'a live stream' if x['live'] else 'a video'))
            continue
        if not x['channel_id']:
            report.person.append('%s: YouTube did not say which channel it is from: not added' % link)
            continue
        channel = channel_of(channels['channels'], x['channel_id'])
        if channel_of(channels['rejected'], x['channel_id']):
            report.note.append('%s is by a channel you rejected (%s): not added' % (x['title'], x['author']))
        elif channel:
            new = entry_of(x, channel, x['live'], site)
            videos['videos'].append(new)
            known[found] = new
            if quiet.video(new):
                continue
            report.new.append('%s: "%s" by %s' % ('live stream' if x['live'] else 'video', x['title'], channel['name']))
            if x['live'] is None:
                report.person.append('%s: YouTube did not say whether it was live' % new['url'])
        elif quiet.video(dict(x, youtube=found)):
            continue                                  # held back: no channel is proposed for it
        else:
            same = next((c for c in channels['channels'] if c.get('url') == x['author_url']), None)
            if same:
                report.person.append('%s has the address of the known channel %s but another YouTube id: check who it is'
                                     % (x['author_url'], same['name']))
            row = channel_of(channels['proposed'], x['channel_id'])
            if not row:
                row = {'key': new_key(channels, x['author']), 'name': x['author'], 'id': x['channel_id'], 'url': x['author_url'],
                       'found': today(), 'videos': []}
                channels['proposed'].append(row)
            if found not in [v['id'] for v in row['videos']]:
                named = played.hint(site, x['title'], x['description'])
                row['videos'].append(dict({k: x[k] for k in ('id', 'title', 'published', 'live')}, **({'names_mods': named} if named else {})))
            report.person.append('new channel %s (%s), found with "%s": `channel accept %s` or `channel reject %s`'
                                 % (x['author'], x['author_url'], x['title'], row['key'], row['key']))
    played.waiting([v for v in videos['videos'] if v['youtube'] not in before and not quiet.video(v)], report)
    content.save_videos(videos)
    content.save_channels(channels)


def new_key(channels, name):
    base = re.sub(r'[^\w]+', '-', name.lower()).strip('-_') or 'channel'
    used = {c['key'] for group in ('channels', 'proposed', 'rejected') for c in channels[group]}
    key, n = base, 2
    while key in used:
        key, n = '%s-%d' % (base, n), n + 1
    return key


def find_channel(rows, value):
    """the channel of a key, else of a name that only one channel has: a shared name never picks one of two"""
    exact = next((c for c in rows if c['key'] == value), None)
    if exact:
        return exact
    named = [c for c in rows if c['name'] == value]
    if len(named) > 1:
        raise Problem('two channels are called %s: use the key (see `channel list`)' % value)
    return named[0] if named else None


def import_list(content, rows, report):
    """a plain list from somewhere else: [{youtube, channel, title or name, published or year, live, language, ...}].
    The fields of FIELDS are taken, each in its form; other keys are dropped and named. The list's own live mark is taken
    as it stands (true or false, not a word)."""
    if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows):
        raise Problem('the list is a JSON array of objects')
    site, channels, videos = content.site(), content.channels(), content.videos()
    for row in rows:                                  # an unclear name stops the whole list before anything is taken
        find_channel(channels['channels'], row.get('channel'))
    known = {v['youtube']: v for v in videos['videos']}
    count = {'added': 0, 'same': 0, 'different': 0, 'invalid': 0, 'unknown channel': 0, 'held back': 0}
    quiet = held.Held.of(content)
    unknown, dropped, bad = set(), set(), []
    for number, row in enumerate(rows, 1):
        try:
            found = video_id(str(row.get('youtube') or row.get('url') or ''))
        except Problem:
            found = None
        taken = {k: v for k, v in row.items() if k in FIELDS and v not in (None, '', [])}
        wrong = sorted(k for k, v in taken.items() if not FIELDS[k](v))
        if row.get('play') is not None:                                      # what somebody saw, with the proof
            if played.fits(row['play']):
                taken['play'] = {k: row['play'][k] for k in ('mods', 'seen', 'day') if k in row['play']}
            else:
                wrong.append('play')
        dropped |= set(row) - set(FIELDS) - {'play', 'youtube', 'url', 'channel', 'added', 'checked'}
        if not found or wrong or not (taken.get('title') or taken.get('name')):
            count['invalid'] += 1
            bad.append('entry %d: %s' % (number, 'wrong form of %s' % ', '.join(wrong) if wrong else 'no video link' if not found
                                         else 'no title or name'))
            continue
        channel = find_channel(channels['channels'], row.get('channel'))
        if not channel:
            count['unknown channel'] += 1
            unknown.add(str(row.get('channel')))
            continue
        new = dict(taken, youtube=found, url=WATCH + found, channel=channel['key'],
                   language=taken.get('language') or channel.get('language'), live=taken.get('live'), added=today())
        named = played.hint(site, taken.get('title'), taken.get('name'))
        if named:
            new['names_mods'] = named
        old = known.get(found)
        if old is None:
            videos['videos'].append(new)
            known[found] = new
            count['held back' if quiet.video(new) else 'added'] += 1
        elif (label(old), old['channel'], old.get('live')) == (label(new), new['channel'], new['live']):
            count['same'] += 1
            if new.get('play') and not played.answer(old):
                old['play'] = new['play']
                report.changed.append('%s: %s' % (old['url'], played.ANSWERS[played.answer(old)]))
            elif new.get('play') and played.answer(old) != played.answer(new):
                report.person.append('%s: the list says "%s", written down is "%s": nothing was changed, `videos looked` decides'
                                     % (old['url'], played.answer(new), played.answer(old)))
        else:
            count['different'] += 1
            report.note.append('kept as it is: %s "%s" (the list says "%s")' % (old['url'], label(old), label(new)))
    content.save_videos(videos)
    rest = ', '.join('%d %s' % (n, k) for k, n in count.items() if n and k != 'added')
    line = 'imported %d of %d entries%s' % (count['added'], len(rows), ' (%s)' % rest if rest else '')
    (report.new if count['added'] else report.note).append(line)
    report.person += ['not imported, %s' % why for why in bad[:5]]
    if len(bad) > 5:
        report.person.append('and %d more entries not imported' % (len(bad) - 5))
    if dropped:
        report.note.append('keys of the list that are not taken: %s' % ', '.join(sorted(dropped)))
    if unknown:
        report.person.append('channels of the list that are not known yet (add them with `channel add`): %s' % ', '.join(sorted(unknown)))


def looked(content, links, mods, seen, leaders, mod, report, shows=(), facts=None):
    """what somebody saw: this mod alone, others before or after it, or another one in the same game"""
    videos = content.videos()
    known = {v['youtube']: v for v in videos['videos']}
    ids = [video_id(link) for link in links]
    strange = [i for i in ids if i not in known]
    if strange:
        raise Problem('not in the list: %s (`videos add` first)' % ', '.join(strange))
    shows = played.pages(list(shows), facts)
    if not FIELDS['of'](shows):
        raise Problem('--shows wants ids such as zpaustralia, comma separated')
    played.looked([known[i] for i in ids], mods, seen, leaders, mod, report, shows)
    content.save_videos(videos)


def resolve(net, url):
    """the id and name of a channel from its page"""
    if not re.match(r'https://(?:www\.)?youtube\.com/(?:@|channel/|c/|user/)', url):
        raise Problem('a channel address starts https://www.youtube.com/@name (or /channel/UC...): %s' % url)
    direct = re.search(r'/channel/(UC[\w-]{22})', url)
    status, page = net.get(url)
    if status != 200:
        raise Problem('the channel page does not answer (%s): %s' % (status, url))
    cid = direct[1] if direct else (re.search(r'"externalId":"(UC[\w-]{22})"', page) or [None, None])[1]
    if not cid:
        raise Problem('no channel id on the page: %s' % url)
    name = re.search(r'<meta property="og:title" content="([^"]*)"', page)
    return cid, (html.unescape(name[1]) if name else url.rstrip('/').rsplit('/', 1)[-1].lstrip('@'))


def channel(content, action, report, value=None, net=None, language=None, name=None, answer=None):
    """the list of channels: list, add (a person names one), accept or reject (a proposed one), consent (the maker was asked)"""
    channels = content.channels()
    pick = lambda group: find_channel(channels[group], value)
    if action == 'list':
        for group, word in (('channels', 'known'), ('proposed', 'proposed'), ('rejected', 'rejected')):
            for c in channels[group]:
                agreed = {True: 'agreed', False: 'said no', None: 'not asked'}[c.get('agreed')]
                report.note.append('%s: %s [%s] %s%s' % (word, c['name'], c['key'], c.get('url', ''), ', ' + agreed if group == 'channels' else ''))
        return
    if action == 'add':
        cid, found = resolve(net, value)
        if any(c.get('id') == cid for c in channels['channels']):
            report.note.append('that channel is already known')
            return
        row = {'key': new_key(channels, name or found), 'name': name or found, 'id': cid, 'url': value,
               'agreed': None, 'added': today()}
        ids = []
        if content.site().get('videos', {}).get('feeds', True):
            listed = feed(net, 'channel_id=' + cid, cid)
            ids = [x['id'] for x in listed] if isinstance(listed, list) else []
        give_language(net, row, ids, language, report)
        for group in ('proposed', 'rejected'):
            channels[group] = [c for c in channels[group] if c.get('id') != cid]
        channels['channels'].append(row)
        report.new.append('channel %s [%s]' % (row['name'], row['key']))
    elif action == 'accept':
        row = pick('proposed')
        if not row or not row.get('id'):
            raise Problem('no proposed channel %r with a channel id (see `channel list`)' % value)
        give_language(net, row, [v['id'] for v in row.get('videos', [])], language, report)
        channels['proposed'].remove(row)
        found = row.pop('videos', [])
        row.pop('found', None)
        row.update(agreed=None, added=today())
        channels['channels'].append(row)
        videos = content.videos()
        have = {v['youtube'] for v in videos['videos']}
        videos['videos'] += [entry_of(x, row, x['live'], content.site()) for x in found if x['id'] not in have]
        content.save_videos(videos)
        report.new.append('channel %s [%s] with %d videos' % (row['name'], row['key'], len(found)))
    elif action == 'reject':
        row = pick('proposed')
        if not row:
            raise Problem('no proposed channel %r' % value)
        channels['proposed'].remove(row)
        channels['rejected'].append({k: row.get(k) for k in ('key', 'name', 'id', 'url')})
        report.changed.append('channel %s is rejected and will not be proposed again' % row['name'])
    elif action == 'hear':
        row = pick('channels')
        if not row:
            raise Problem('no known channel %r' % value)
        videos = content.videos()
        mine = [v for v in videos['videos'] if v['channel'] == row['key']]
        if language:
            old = row.get('language')
            give_language(net, row, [v['youtube'] for v in mine], language, report)
            for v in mine:
                if v.get('language') in (None, old):
                    v['language'] = language
            content.save_videos(videos)
            report.changed.append('%s speaks %s' % (row['name'], language))
        else:
            report.note.append('%s is listed as %s; %s' % (row['name'], row.get('language') or 'no language',
                                                          said(hear(net, [v['youtube'] for v in mine], report))))
            return
    elif action == 'consent':
        row = pick('channels')
        if not row:
            raise Problem('no known channel %r' % value)
        row['agreed'] = {'yes': True, 'no': False}[answer]
        report.changed.append('%s %s' % (row['name'], 'agreed to be named' if row['agreed'] else 'said no: nothing of it goes out'))
    content.save_channels(channels)


def check_links(content, net, limit, report):
    """ask YouTube about the videos that were asked longest ago; two failures on two days make a video `gone`"""
    videos, quiet = content.videos(), held.Held.of(content)
    makers = {c['key']: c for c in content.channels()['channels']}
    rows = sorted((v for v in videos['videos'] if not quiet.video(v)), key=lambda v: v.get('checked') or '')[:limit]
    fine = 0
    for v in rows:
        try:
            status, meta = oembed(net, v['url'])
        except TooMany:
            report.person.append('YouTube said "too many requests" during the link check: run again later')
            break
        if status == 200:
            maker = makers.get(v['channel'], {})
            there, here = meta['author_url'].lower().rstrip('/'), str(maker.get('url', '')).lower().rstrip('/')
            if '/@' in there and '/@' in here and there != here:
                v['other_maker'] = meta['author_url']          # not exported, and nothing else about it changes
                v['checked'] = today()
                report.person.append('%s: YouTube names %s as its channel, the list says %s: it is not exported until that is '
                                     'clear (a channel with a new address: put it into channels.json)'
                                     % (v['url'], meta['author_url'], maker.get('name', v['channel'])))
                continue
            v.pop('other_maker', None)
            fine += 1
            v['checked'] = today()
            v.pop('failed', None)
            if v.pop('gone', None):
                report.changed.append('"%s" answers again' % label(v))
        elif status in (400, 404):
            v['checked'] = today()
            if v.get('failed') and v['failed'] < today():
                if not v.get('gone'):
                    v['gone'] = today()
                    report.changed.append('"%s" is gone from YouTube (%s); it stays listed and is left out of the export' % (label(v), v['url']))
            else:
                v.setdefault('failed', today())
                report.person.append('%s did not answer (%s); it is asked again on a later day' % (v['url'], status))
        else:
            report.person.append('%s could not be checked (%s): private, embedding off, or no proper answer'
                                 % (v['url'], status or 'no connection'))
    content.save_videos(videos)
    report.note.append('video links: %d of %d asked answer, %d not asked this time' % (fine, len(rows), len(videos['videos']) - len(rows)))
