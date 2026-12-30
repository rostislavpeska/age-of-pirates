"""The website content: posts whose addresses never change, videos from invented feeds, the export without unasked names.

No network and no game: a small invented mod and a stand-in for YouTube.

    python -m pytest .claude/skills/aoe3de-website-update/tests -q
"""
import json
import subprocess
import sys
import urllib.error
import urllib.parse
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'
sys.dont_write_bytecode = True
sys.path.insert(0, str(SCRIPTS))

import common  # noqa: E402
import played  # noqa: E402
import posts  # noqa: E402
import videos  # noqa: E402
import website  # noqa: E402

CHANGELOG = """# Version 1.0: Ships

The first release.

## Maps
- **Island** — a map.
  - with a harbour
- Another.

### Map updates
- Water.

## Natives
### Map updates
- People.

## Bugfixes
- Fixed one.
"""
UC = 'UC' + 'a' * 22
CHANNEL_URL = 'https://www.youtube.com/@Sailor'
ALONE = {'mods': 'alone', 'seen': '10:00 and 40:00: Queen Amina, Napoleon'}


@pytest.fixture
def mod(tmp_path):
    folder = tmp_path / 'mod'
    (folder / 'docs').mkdir(parents=True)
    write(folder, '1.0', CHANGELOG)
    return folder


@pytest.fixture
def site(tmp_path, mod):
    folder = tmp_path / 'site'
    run(folder, mod, 'init', '--name', 'Age of Pirates')
    return folder


def write(mod, version, text):
    (mod / 'docs' / ('changelog_v%s.md' % version)).write_text(text, encoding='utf-8')


def run(folder, mod, *args, net=None):
    return website.main(['--content', str(folder), '--mod', str(mod)] + list(args), net=net or Tube())


def load(folder, name):
    return json.loads((folder / name).read_text(encoding='utf-8'))


def anchors(folder, name='version-1-0'):
    return posts.addresses(load(folder, 'posts/%s.json' % name)['body'])


def release(site, mod, *more):
    return run(site, mod, 'changelog', '--version', '1.0', '--released', '2020-01-02', *more)


class Tube:
    """stands in for YouTube: what is not listed does not exist"""

    def __init__(self):
        self.pages, self.calls = {}, []

    def get(self, url):
        self.calls.append(url)
        for part, answer in self.pages.items():
            if part in url:
                if answer == 429:
                    raise videos.TooMany()
                return answer
        return 404, ''

    def feed(self, key, entries, cid=UC):
        body = ''.join('<entry><yt:videoId>%s</yt:videoId><yt:channelId>%s</yt:channelId><title>%s</title>'
                       '<author><name>Sailor</name></author><published>%sT10:00:00+00:00</published>'
                       '<media:group><media:description>%s</media:description></media:group></entry>'
                       % (i, cid, title, day, words) for i, title, day, words in entries)
        self.pages[key] = 200, ('<feed xmlns="http://www.w3.org/2005/Atom" xmlns:yt="http://www.youtube.com/xml/schemas/2015" '
                                'xmlns:media="http://search.yahoo.com/mrss/">%s</feed>' % body)

    def channel(self, uploads, lives=None, cid=UC):
        self.feed('channel_id=' + cid, uploads, cid)
        if lives is not None:
            self.feed('playlist_id=UULV' + cid[2:], lives, cid)


def vid(n):
    return ('v%d' % n).ljust(11, 'x')


def entry(n, title='Age of Pirates: a battle', day='2020-01-01', words=''):
    return vid(n), title, day, words


def known_channel(site, mod, tube):
    tube.pages[CHANNEL_URL] = 200, '"externalId":"%s" <meta property="og:title" content="Sailor">' % UC
    tube.channel([entry(0)])
    tube.pages['watch?v=' + vid(0)] = 200, spoken('en')
    assert run(site, mod, 'channel', 'add', CHANNEL_URL, '--language', 'en', net=tube) == 0
    del tube.pages['channel_id=' + UC], tube.pages['watch?v=' + vid(0)]


def spoken(*languages):
    """the page of a video, with the automatic captions YouTube made from what it hears"""
    return '"videoDetails":{} "captionTracks":%s' % json.dumps([{'languageCode': code, 'kind': 'asr'} for code in languages])


# ---------------------------------------------------------------- posts

def test_a_version_appears_only_with_the_release_date(site, mod):
    assert run(site, mod, 'changelog', '--version', '1.0') == 0
    assert not list((site / 'posts').glob('*.json'))
    assert release(site, mod) == 0
    post = load(site, 'posts/version-1-0.json')
    assert (post['address'], post['title'], post['released']) == ('version-1-0', 'Version 1.0: Ships', '2020-01-02')
    assert anchors(site) == ['maps', 'map-updates', 'natives', 'map-updates-2', 'bugfixes']
    bullets = [b for b in post['body'] if b['type'] == 'list'][0]['items']
    assert bullets[0] == {'text': '**Island** — a map.', 'items': [{'text': 'with a harbour'}]}


@pytest.mark.parametrize('text, day', [
    (CHANGELOG.replace('The first release.', 'Draft, title is open.'), '2020-01-02'),
    (CHANGELOG.replace('Version 1.0', 'Version 1.1'), '2020-01-02'),
    (CHANGELOG, '2999-01-01'),
    (CHANGELOG, 'yesterday'),
    (CHANGELOG + '\n| a | table |\n', '2020-01-02'),
])
def test_drafts_wrong_titles_and_wrong_dates_are_refused(site, mod, text, day):
    write(mod, '1.0', text)
    assert run(site, mod, 'changelog', '--version', '1.0', '--released', day) == 1
    assert not list((site / 'posts').glob('*.json'))


def test_a_changed_text_waits_for_update_and_keeps_every_address(site, mod):
    release(site, mod)
    write(mod, '1.0', CHANGELOG.replace('- Fixed one.', '- Fixed two.\n\n## Sound\n- A voice.'))
    assert run(site, mod, 'changelog', '--version', '1.0') == 2
    assert 'Fixed one' in json.dumps(load(site, 'posts/version-1-0.json'))
    assert run(site, mod, 'changelog', '--version', '1.0', '--update') == 0
    assert anchors(site) == ['maps', 'map-updates', 'natives', 'map-updates-2', 'bugfixes', 'sound']


def test_a_renamed_heading_keeps_its_address_only_when_a_person_says_so(site, mod):
    release(site, mod)
    write(mod, '1.0', CHANGELOG.replace('## Bugfixes', '## Fixes'))
    assert run(site, mod, 'changelog', '--version', '1.0', '--update') == 1
    assert run(site, mod, 'changelog', '--version', '1.0', '--update', '--keep', 'bugfixes=fixes') == 0
    assert anchors(site)[-1] == 'bugfixes'
    assert load(site, 'posts/version-1-0.json')['body'][-2]['text'] == 'Fixes'


TWINS = CHANGELOG.replace('- People.', '- People.\n\n### Map updates\n- Forts.')


def under(site, words):
    """address of each heading `words` -> the first bullet under it"""
    body = load(site, 'posts/version-1-0.json')['body']
    return {b['anchor']: body[i + 1]['items'][0]['text'] for i, b in enumerate(body) if b.get('text') == words}


def test_equal_headings_keep_their_address_by_what_stands_under_them(site, mod):
    write(mod, '1.0', TWINS)
    release(site, mod)
    assert under(site, 'Map updates') == {'map-updates': 'Water.', 'map-updates-2': 'People.', 'map-updates-3': 'Forts.'}
    swapped = TWINS.replace('- People.', '- X.').replace('- Forts.', '- People.').replace('- X.', '- Forts.')
    write(mod, '1.0', swapped.replace('### Map updates\n- Water.', '### Map updates\n- New.\n\n### Map updates\n- Water.'))
    assert run(site, mod, 'changelog', '--version', '1.0', '--update') == 0
    assert under(site, 'Map updates') == {'map-updates': 'Water.', 'map-updates-4': 'New.', 'map-updates-2': 'People.',
                                          'map-updates-3': 'Forts.'}


def test_two_equal_headings_that_both_changed_wait_for_a_person(site, mod):
    write(mod, '1.0', TWINS)
    release(site, mod)
    write(mod, '1.0', TWINS.replace('- People.', '- Folk.').replace('- Forts.', '- Towers.'))
    assert run(site, mod, 'changelog', '--version', '1.0', '--update') == 1
    assert under(site, 'Map updates')['map-updates-2'] == 'People.'


def test_a_removed_heading_still_leads_somewhere(site, mod):
    release(site, mod)
    write(mod, '1.0', CHANGELOG.replace('## Bugfixes\n', ''))
    assert run(site, mod, 'changelog', '--version', '1.0', '--update') == 1
    assert run(site, mod, 'changelog', '--version', '1.0', '--update', '--keep', 'bugfixes=natives') == 0
    natives = [b for b in load(site, 'posts/version-1-0.json')['body'] if b.get('text') == 'Natives'][0]
    assert natives['also'] == ['bugfixes']


def test_the_round_posts_only_the_named_version_and_keeps_old_posts(site, mod):
    release(site, mod)
    write(mod, '1.1', CHANGELOG.replace('1.0', '1.1'))
    write(mod, '1.0', CHANGELOG + '\nMore.\n')
    before = load(site, 'posts/version-1-0.json')
    assert run(site, mod, 'round', '--no-facts') == 2           # the changed old text waits
    assert load(site, 'posts/version-1-0.json') == before
    assert not (site / 'posts' / 'version-1-1.json').exists()
    run(site, mod, 'round', '--version', '1.1', '--released', '2020-02-02', '--no-facts')
    assert (site / 'posts' / 'version-1-1.json').exists()


def test_dry_run_writes_nothing_and_content_stays_outside_the_mod(site, mod):
    assert run(site, mod, '--dry-run', 'changelog', '--version', '1.0', '--released', '2020-01-02') == 0
    assert not list((site / 'posts').glob('*.json')) and not common.DRY
    assert run(mod / 'content', mod, 'init', '--name', 'x') == 1
    assert run(site, mod, 'init', '--name', 'x') == 1


# ---------------------------------------------------------------- videos

def test_only_videos_about_the_mod_with_youtubes_live_mark(site, mod):
    tube = Tube()
    known_channel(site, mod, tube)
    tube.channel([entry(1), entry(2, 'Another game'), entry(3, 'Lobbies', words='playing age of the pirates'), entry(4, 'Age of Pirates cast')],
                 lives=[entry(4, 'Age of Pirates cast')])
    assert run(site, mod, 'videos', net=tube) == 2                          # somebody must look at the new ones
    rows = {v['youtube']: v for v in load(site, 'videos.json')['videos']}
    assert set(rows) == {vid(1), vid(3), vid(4)}
    assert (rows[vid(1)]['live'], rows[vid(4)]['live']) == (False, True)
    assert rows[vid(1)]['channel'] == 'sailor' and rows[vid(1)]['language'] == 'en' and rows[vid(1)]['published'] == '2020-01-01'
    before = load(site, 'videos.json')
    assert run(site, mod, 'videos', net=tube) == 0 and load(site, 'videos.json') == before


def test_without_a_list_of_live_streams_youtubes_own_mark_is_asked(site, mod):
    tube = Tube()
    known_channel(site, mod, tube)
    tube.channel([entry(1), entry(2), entry(3)])                  # YouTube has no list of live streams (404)
    tube.feed('playlist_id=UULF', [entry(1)])                     # 1 stands in the list of videos that were not live
    tube.pages['watch?v=' + vid(2)] = 200, '"isLiveContent":true'
    assert run(site, mod, 'videos', net=tube) == 2                # nothing says what 3 was: a person is told
    assert {v['youtube']: v['live'] for v in load(site, 'videos.json')['videos']} == {vid(1): False, vid(2): True, vid(3): None}


def test_a_broken_list_of_live_streams_holds_the_mark_back(site, mod):
    tube = Tube()
    known_channel(site, mod, tube)
    tube.channel([entry(2)])
    tube.pages['playlist_id=UULV'] = 500, ''
    assert run(site, mod, 'videos', net=tube) == 2
    assert load(site, 'videos.json')['videos'][0]['live'] is None


def test_a_full_feed_without_a_known_video_is_a_gap(site, mod, capsys):
    tube = Tube()
    known_channel(site, mod, tube)
    tube.channel([entry(1)], lives=[])
    run(site, mod, 'videos', net=tube)
    tube.channel([entry(n, 'Another game') for n in range(100, 115)], lives=[])
    tube.feed('playlist_id=UULF', [entry(50)])
    assert run(site, mod, 'videos', net=tube) == 2
    assert 'older videos may be missed' in capsys.readouterr().out
    assert vid(50) in [v['youtube'] for v in load(site, 'videos.json')['videos']]


def test_a_title_change_is_reported_and_nothing_is_ever_removed(site, mod, capsys):
    tube = Tube()
    known_channel(site, mod, tube)
    tube.channel([entry(1)], lives=[])
    run(site, mod, 'videos', net=tube)
    tube.channel([entry(1, 'Age of Pirates: a better name')], lives=[])
    run(site, mod, 'videos', net=tube)
    assert 'title of' in capsys.readouterr().out
    tube.channel([], lives=[])
    run(site, mod, 'videos', net=tube)
    assert [v['title'] for v in load(site, 'videos.json')['videos']] == ['Age of Pirates: a better name']


def test_too_many_requests_stops_the_reading(site, mod):
    tube = Tube()
    known_channel(site, mod, tube)
    tube.pages['channel_id='] = 429
    assert run(site, mod, 'videos', net=tube) == 2
    assert load(site, 'videos.json')['videos'] == []


def test_the_real_reader_never_asks_again_after_429(monkeypatch):
    net = videos.Net(delay=0)

    def refuse(url, timeout):
        raise urllib.error.HTTPError(url, 429, 'slow down', {}, None)
    monkeypatch.setattr(net.opener, 'open', refuse)
    with pytest.raises(videos.TooMany):
        net.get('https://www.youtube.com/a')
    monkeypatch.setattr(net.opener, 'open', lambda url, timeout: pytest.fail('asked again'))
    with pytest.raises(videos.TooMany):
        net.get('https://www.youtube.com/b')


def pasted(tube, n, author='Newcomer', cid='UC' + 'b' * 22, live='true'):
    link = 'https://youtu.be/' + vid(n)
    tube.pages['oembed?format=json&url=' + urllib.parse.quote(videos.WATCH + vid(n), safe='')] = 200, json.dumps(
        {'title': 'Age of Pirates %d' % n, 'author_name': author, 'author_url': 'https://www.youtube.com/@' + author})
    tube.pages['watch?v=' + vid(n)] = 200, '"channelId":"%s" "publishDate":"2020-01-05" "isLiveContent":%s' % (cid, live)
    return link


def test_a_new_channel_is_proposed_not_added(site, mod):
    tube = Tube()
    assert run(site, mod, 'videos', 'add', pasted(tube, 7), net=tube) == 2
    assert load(site, 'videos.json')['videos'] == [] and load(site, 'channels.json')['channels'] == []
    tube.pages['watch?v=' + vid(7)] = 200, spoken('cs')
    assert run(site, mod, 'channel', 'accept', 'newcomer', '--language', 'cs', net=tube) == 0
    row = load(site, 'videos.json')['videos'][0]
    assert (row['channel'], row['live'], row['language'], row['published']) == ('newcomer', True, 'cs', '2020-01-05')


def test_a_rejected_channel_stays_out(site, mod):
    tube = Tube()
    run(site, mod, 'videos', 'add', pasted(tube, 7), net=tube)
    run(site, mod, 'channel', 'reject', 'newcomer', net=tube)
    assert run(site, mod, 'videos', 'add', pasted(tube, 8), net=tube) == 0
    assert load(site, 'channels.json')['proposed'] == [] and load(site, 'videos.json')['videos'] == []


def test_import_counts_every_entry_and_repeats_without_change(site, mod, tmp_path, capsys):
    tube = Tube()
    known_channel(site, mod, tube)
    rows = [{'youtube': vid(1), 'title': 'Age of Pirates old', 'channel': 'Sailor', 'year': 2024, 'live': False},
            {'youtube': vid(2), 'title': 'x', 'channel': 'Nobody', 'live': False}, {'title': 'no link'}]
    listed = tmp_path / 'list.json'
    listed.write_text(json.dumps(rows), encoding='utf-8')
    assert run(site, mod, 'videos', 'import', str(listed)) == 2
    assert 'imported 1 of 3' in capsys.readouterr().out
    before = load(site, 'videos.json')
    run(site, mod, 'videos', 'import', str(listed))
    assert load(site, 'videos.json') == before and before['videos'][0]['year'] == 2024


def test_a_video_is_gone_only_after_two_failures_on_two_days(site, mod, monkeypatch):
    tube = Tube()
    known_channel(site, mod, tube)
    tube.channel([entry(1)], lives=[])
    run(site, mod, 'videos', net=tube)
    row = lambda: load(site, 'videos.json')['videos'][0]
    run(site, mod, 'check', '--links', '5', net=tube)
    run(site, mod, 'check', '--links', '5', net=tube)
    assert 'gone' not in row() and row()['failed']
    monkeypatch.setattr(videos, 'today', lambda: '2999-01-01')
    run(site, mod, 'check', '--links', '5', net=tube)
    assert row()['gone'] == '2999-01-01'


# ---------------------------------------------------------------- checks and export

def test_lost_and_hand_changed_content_fails_the_check(site, mod):
    release(site, mod)
    assert run(site, mod, 'check') == 0
    path = site / 'posts' / 'version-1-0.json'
    text = path.read_text(encoding='utf-8')
    path.write_text(text.replace('Fixed one.', 'Fixed none.'), encoding='utf-8')
    assert run(site, mod, 'check') == 1
    path.unlink()
    assert run(site, mod, 'check') == 1


def test_only_agreed_makers_reach_the_public_files(site, mod, tmp_path):
    tube = Tube()
    release(site, mod)
    known_channel(site, mod, tube)
    tube.channel([entry(1)], lives=[])
    run(site, mod, 'videos', net=tube)
    assert run(site, mod, 'export', '--out', str(tmp_path / 'a')) == 0
    assert load(tmp_path / 'a', 'videos.json')['videos'] == []
    run(site, mod, 'channel', 'consent', 'sailor', 'yes')
    look(site, mod, 'alone', vid(1))
    run(site, mod, 'export', '--out', str(tmp_path / 'b'))
    assert load(tmp_path / 'b', 'videos.json')['videos'][0]['channel'] == 'Sailor'
    assert 'source' not in load(tmp_path / 'b', 'posts/version-1-0.json')
    run(site, mod, 'channel', 'consent', 'sailor', 'no')
    run(site, mod, 'export', '--out', str(tmp_path / 'b'))
    assert load(tmp_path / 'b', 'videos.json')['videos'] == []
    assert run(site, mod, 'export', '--out', str(site / 'public')) == 1


@pytest.mark.parametrize('line', ['- zzTEST unit.', '- AOP-TEST-ONLY hook.', '- Thanks Jane Doe.'])
def test_test_content_and_names_without_a_yes_are_never_exported(site, mod, tmp_path, line):
    doc = load(site, 'site.json')
    doc['people']['not_agreed'] = ['Jane Doe']
    (site / 'site.json').write_text(json.dumps(doc), encoding='utf-8')
    write(mod, '1.0', CHANGELOG + line + '\n')
    release(site, mod)
    assert run(site, mod, 'export', '--out', str(tmp_path / 'out')) == 1
    assert not (tmp_path / 'out').exists()


def test_a_handle_needs_a_person(site, mod):
    write(mod, '1.0', CHANGELOG + '- Thanks @somebody.\n')
    assert release(site, mod) == 2


# ---------------------------------------------------------------- what a review broke

def agreed_channel(site, mod, tube):
    known_channel(site, mod, tube)
    run(site, mod, 'channel', 'consent', 'sailor', 'yes')


def look(site, mod, mods, *ids, seen='10:00 and 40:00: Queen Amina, Napoleon', more=()):
    return run(site, mod, 'videos', 'looked', *ids, mods, '--seen', seen, *more)


def public(site, mod, out):
    return run(site, mod, 'export', '--out', str(out))


def test_a_second_run_waits_so_a_no_is_never_written_over(site, mod):
    tube = Tube()
    agreed_channel(site, mod, tube)
    codes = []

    class During(Tube):
        def get(self, url):
            if not codes:                                        # a "no" arrives while the feeds are read
                codes.append(run(site, mod, 'channel', 'consent', 'sailor', 'no'))
            return super().get(url)
    reading = During()
    reading.channel([entry(1)], lives=[])
    assert run(site, mod, 'videos', net=reading) == 2 and codes == [1]
    assert not (site / '.lock').exists()
    assert run(site, mod, 'channel', 'consent', 'sailor', 'no') == 0
    assert load(site, 'channels.json')['channels'][0]['agreed'] is False


@pytest.mark.parametrize('field, value', [('released', '2999-01-01'), ('title', 'Version 1.0: Other'), ('maps', ['zpother'])])
def test_a_post_changed_by_hand_is_not_checked_off_or_exported(site, mod, tmp_path, field, value):
    release(site, mod)
    path = site / 'posts' / 'version-1-0.json'
    path.write_text(json.dumps(dict(load(site, 'posts/version-1-0.json'), **{field: value})), encoding='utf-8')
    assert run(site, mod, 'check') == 1
    assert public(site, mod, tmp_path / 'out') == 1 and not (tmp_path / 'out').exists()
    assert run(site, mod, 'changelog', '--version', '1.0', '--update') == 1


def test_a_shared_address_never_lends_another_maker_a_yes(site, mod, tmp_path):
    tube = Tube()
    agreed_channel(site, mod, tube)
    assert run(site, mod, 'videos', 'add', pasted(tube, 2, author='Sailor', cid='UC' + 'z' * 22), net=tube) == 2
    assert load(site, 'videos.json')['videos'] == []
    assert [c['id'] for c in load(site, 'channels.json')['proposed']] == ['UC' + 'z' * 22]
    link = pasted(tube, 3)
    tube.pages['watch?v=' + vid(3)] = 200, '"isLiveContent":true'          # no channel id on the page
    assert run(site, mod, 'videos', 'add', link, net=tube) == 2 and load(site, 'videos.json')['videos'] == []


def test_a_second_look_at_a_video_never_crosses_to_another_maker(site, mod, tmp_path, capsys):
    tube = Tube()
    agreed_channel(site, mod, tube)
    listed = tmp_path / 'list.json'
    listed.write_text(json.dumps([{'youtube': vid(2), 'title': 'Age of Pirates', 'channel': 'Sailor', 'year': 2024}]), encoding='utf-8')
    run(site, mod, 'videos', 'import', str(listed))
    assert run(site, mod, 'videos', 'add', pasted(tube, 2, author='Other', cid='UC' + 'z' * 22), net=tube) == 2
    assert load(site, 'videos.json')['videos'][0]['live'] is None
    capsys.readouterr()
    assert run(site, mod, 'check', '--links', '1', net=tube) == 2
    assert 'check whose it is' in capsys.readouterr().out


def test_a_shared_name_never_picks_a_channel(site, mod, tmp_path):
    tube = Tube()
    known_channel(site, mod, tube)                                              # key `sailor`, name `Sailor`
    doc = load(site, 'channels.json')
    doc['channels'].append(dict(doc['channels'][0], key='other', name='sailor', id='UC' + 'q' * 22, agreed=True))
    doc['channels'].append(dict(doc['channels'][0], key='third', name='sailor', id='UC' + 'r' * 22))
    (site / 'channels.json').write_text(json.dumps(doc), encoding='utf-8')
    listed = tmp_path / 'list.json'
    listed.write_text(json.dumps([{'youtube': vid(1), 'title': 't', 'channel': 'sailor', 'year': 2024, 'live': False}]), encoding='utf-8')
    run(site, mod, 'videos', 'import', str(listed))
    assert load(site, 'videos.json')['videos'][0]['channel'] == 'sailor'          # the key, not the name of the others
    doc['channels'][0]['key'] = 'first'
    (site / 'channels.json').write_text(json.dumps(doc), encoding='utf-8')
    assert run(site, mod, 'channel', 'consent', 'sailor', 'yes') == 1


def test_a_video_of_another_maker_is_held_back_and_not_revived(site, mod, tmp_path):
    tube = Tube()
    agreed_channel(site, mod, tube)
    tube.channel([entry(1)], lives=[])
    run(site, mod, 'videos', net=tube)
    doc = load(site, 'videos.json')
    doc['videos'][0]['gone'] = '2020-01-01'
    (site / 'videos.json').write_text(json.dumps(doc), encoding='utf-8')
    pasted(tube, 1, author='Someone')
    assert run(site, mod, 'check', '--links', '1', net=tube) == 2
    row = load(site, 'videos.json')['videos'][0]
    assert row['gone'] == '2020-01-01' and row['other_maker']
    del row['gone']
    (site / 'videos.json').write_text(json.dumps({'format': 1, 'videos': [row]}), encoding='utf-8')
    public(site, mod, tmp_path / 'out')
    assert load(tmp_path / 'out', 'videos.json')['videos'] == []


def test_init_never_writes_over_content_or_into_a_repository(site, mod, tmp_path, monkeypatch):
    tube = Tube()
    known_channel(site, mod, tube)
    (site / 'site.json').unlink()
    before = load(site, 'channels.json')
    assert run(site, mod, 'init', '--name', 'x') == 1 and load(site, 'channels.json') == before
    monkeypatch.setattr(website, 'REPO', tmp_path / 'repo')
    assert run(tmp_path / 'repo' / 'content', mod, 'init', '--name', 'x') == 1
    fresh = tmp_path / 'fresh'
    fresh.mkdir()
    (fresh / '.gitignore').write_text('node_modules/\n', encoding='utf-8')
    assert run(fresh, mod, 'init', '--name', 'x') == 0
    assert (fresh / '.gitignore').read_text(encoding='utf-8').split()[0] == 'node_modules/'
    assert run(tmp_path / 'empty', mod, 'init', '--name', ' ') == 1


@pytest.mark.parametrize('line', ['- Thanks @somebody.', '- Put it in C:\\Users\\user\\mods.', '- TODO', '- See D:/notes/list.',
                                  '- On \\\\box\\share.', '- On //box/share.',
                                  '- Credit: .@Sailor', '- See /tmp/private/build.log', '- See file:///tmp/a.txt'])
def test_open_names_and_paths_stop_the_export_of_posts(site, mod, tmp_path, line):
    write(mod, '1.0', CHANGELOG + line + '\n')
    release(site, mod)
    assert public(site, mod, tmp_path / 'out') == 1 and not (tmp_path / 'out').exists()


def test_maps_are_ids_and_keep_is_a_pair(site, mod):
    for wrong in (['--maps', 'Jane Doe'], ['--maps', 'C:\\x'], ['--keep', 'maps']):
        with pytest.raises(SystemExit):
            release(site, mod, *wrong)
    assert not list((site / 'posts').glob('*.json'))


def test_only_named_fields_leave_and_a_doubtful_video_stays_behind(site, mod, tmp_path):
    tube = Tube()
    agreed_channel(site, mod, tube)
    rows = [{'youtube': vid(1), 'title': 'Age of Pirates: todo el mapa', 'channel': 'Sailor', 'year': 2024, 'live': False, 'play': ALONE,
             'meta': {'private': 'C:\\Users\\x'}},
            {'youtube': vid(2), 'title': 'with @Stranger', 'channel': 'Sailor', 'year': 2024, 'live': False, 'play': ALONE},
            {'youtube': vid(3), 'title': 'words for marks', 'channel': 'Sailor', 'year': 2024, 'live': 'false'},
            {'youtube': vid(4), 'title': 'a path', 'channel': 'Sailor', 'year': 2024, 'live': False, 'part': 'C:\\x'}]
    listed = tmp_path / 'list.json'
    listed.write_text(json.dumps(rows), encoding='utf-8')
    assert run(site, mod, 'videos', 'import', str(listed)) == 2
    assert sorted(v['youtube'] for v in load(site, 'videos.json')['videos']) == [vid(1), vid(2)]
    assert public(site, mod, tmp_path / 'out') == 2
    out = load(tmp_path / 'out', 'videos.json')['videos']
    assert [v['youtube'] for v in out] == [vid(1)] and not {'meta', 'play', 'names_mods'} & set(out[0])


@pytest.mark.parametrize('text', [
    CHANGELOG + '\n## Draft\n- Not out.\n',
    CHANGELOG + '\n## Unreleased\n- Not out.\n',
    CHANGELOG + '- Draft: not out.\n',
    CHANGELOG + '\nDraft of the next part.\n',
    CHANGELOG + '- Unreleased: next.\n',
    CHANGELOG.replace('# Version 1.0: Ships', '# Version 1.0 Unreleased'),
    CHANGELOG + '- **Draft**: not out.\n',
    CHANGELOG + '- _Unreleased_: next.\n',
    CHANGELOG + '\n## Balance (Unreleased)\n- Tuned.\n',
])
def test_a_draft_mark_anywhere_stops_the_post(site, mod, text):
    write(mod, '1.0', text)
    assert release(site, mod) == 1 and not list((site / 'posts').glob('*.json'))


def test_a_name_split_by_emphasis_is_found_and_a_web_address_is_no_path():
    people = {'people': {'not_agreed': ['Jane Doe']}}
    for text in ['Thanks Jane **Doe**', 'Thanks Jane [Doe](https://a.invalid)']:
        assert [kind for kind, _ in website.objections(people, text)] == ['person']
    assert website.objections({}, 'See https://a.invalid/tmp/x, https://a.invalid/var/y and/or balance/etc/z') == []


def history(tmp_path, *rows):
    path = tmp_path / 'history.json'
    path.write_text(json.dumps(list(rows)), encoding='utf-8')
    return str(path)


def old(address='big-update', **more):
    return dict({'address': address, 'title': 'Big update', 'released': '2023-05-06',
                 'body': [{'type': 'heading', 'level': 2, 'text': 'Maps'}, {'type': 'list', 'items': [{'text': 'One more.'}]}]}, **more)


def test_the_older_posts_come_in_once_and_stay(site, mod, tmp_path, capsys):
    both = history(tmp_path, old(order=0), old('other-update', order=1, maps=['zpnew']))
    assert run(site, mod, 'changelog', '--import', both) == 0
    post = load(site, 'posts/big-update.json')
    assert post['version'] is None and post['body'][0]['anchor'] == 'maps'
    assert run(site, mod, 'changelog', '--import', history(tmp_path, old(title='Other words'))) == 0
    assert load(site, 'posts/big-update.json')['title'] == 'Big update'
    capsys.readouterr()
    assert run(site, mod, 'round', '--no-videos', '--no-facts') == 0
    assert 'gone' not in capsys.readouterr().out
    assert public(site, mod, tmp_path / 'out') == 0
    assert load(tmp_path / 'out', 'posts/other-update.json')['order'] == 1


@pytest.mark.parametrize('bad', [
    old(body=[{'type': 'paragraph', 'text': 'Fine.', 'private': 'note'}]),
    old(body=[{'type': 'list', 'items': [{'text': 'Draft: not out.'}]}]),
    old(released='2999-01-01'), old('version-6-1'), old('Big Update'), old(maps=['Jane Doe']),
    old('version-1-0', version='1.0'), old('version-1-0', version=1.0), old(title='Release (Dr**af**t)'),
    old(body=[{'type': 'heading', 'level': 2, 'text': 'A', 'anchor': 'a'}, {'type': 'heading', 'level': 2, 'text': 'B'}]),
])
def test_a_history_with_one_wrong_entry_brings_nothing(site, mod, tmp_path, bad):
    write(mod, '1.0', CHANGELOG)
    assert run(site, mod, 'changelog', '--import', history(tmp_path, old('good-update'), bad)) == 1
    assert not list((site / 'posts').glob('*.json'))


@pytest.mark.parametrize('anchor', ['aop-test', 'jane-doe'])
def test_an_address_is_checked_like_any_other_word(site, mod, tmp_path, anchor):
    doc = load(site, 'site.json')
    doc['people']['not_agreed'] = ['Jane Doe']
    (site / 'site.json').write_text(json.dumps(doc), encoding='utf-8')
    body = [{'type': 'heading', 'level': 2, 'text': 'Maps', 'anchor': anchor}]
    assert run(site, mod, 'changelog', '--import', history(tmp_path, old(body=body))) != 0
    assert public(site, mod, tmp_path / 'out') == 1 and not (tmp_path / 'out').exists()


def setting(site, **values):
    doc = load(site, 'site.json')
    doc.update(values)
    (site / 'site.json').write_text(json.dumps(doc), encoding='utf-8')


@pytest.mark.parametrize('bad', [
    old(title='Version 6.7'), old(title='Patch **6**.7'), old('patch-6-7'), old('old-one', version='6.7'),
    old(body=[{'type': 'heading', 'level': 2, 'text': 'Bugfixes 6.6'}, {'type': 'paragraph', 'text': 'One.'}]),
])
def test_an_update_from_before_the_numbers_has_only_name_and_day(site, mod, tmp_path, bad):
    setting(site, first_version='7.2')
    assert run(site, mod, 'changelog', '--import', history(tmp_path, bad)) == 1
    assert not list((site / 'posts').glob('*.json'))


def test_numbers_begin_where_the_site_says(site, mod, tmp_path, capsys):
    setting(site, first_version='7.2')
    fine = old(title='Historical Maps vol.2 of 2024', body=[{'type': 'heading', 'level': 2, 'text': 'Damage +1.5%'},
                                                           {'type': 'paragraph', 'text': 'As since 6.7.'}])
    assert run(site, mod, 'changelog', '--import', history(tmp_path, fine)) == 0
    assert release(site, mod) == 1 and 'numbers of this site begin with 7.2' in capsys.readouterr().out
    write(mod, '7.3', CHANGELOG.replace('Version 1.0', 'Version 7.3'))
    assert run(site, mod, 'changelog', '--version', '7.3', '--released', '2024-01-01') == 0
    setting(site, first_version='8.0')
    assert run(site, mod, 'check') == 1


def test_the_export_lists_the_channels_in_the_order_of_the_site(site, mod, tmp_path):
    tube = Tube()
    known_channel(site, mod, tube)
    doc = load(site, 'channels.json')
    one = dict(doc['channels'][0], agreed=True)
    doc['channels'] = doc['channels'] + [dict(one, key=key, name=name, id='UC' + key[0] * 22, language=lang)
                       for key, name, lang in [('b', 'beta', 'es'), ('z', 'Zeta', 'en'), ('a', 'Alpha', 'zxx'), ('n', 'Nobody', 'ko')]]
    (site / 'channels.json').write_text(json.dumps(doc), encoding='utf-8')
    listed = tmp_path / 'list.json'
    listed.write_text(json.dumps([{'youtube': vid(n), 'title': 'Age of Pirates %d' % n, 'channel': key, 'year': 2024, 'live': False, 'play': ALONE}
                                  for n, key in enumerate('bza', 1)]), encoding='utf-8')
    run(site, mod, 'videos', 'import', str(listed))
    setting(site, first_channels=['z'])
    assert public(site, mod, tmp_path / 'out') == 0 and public(site, mod, tmp_path / 'again') == 0
    out = load(tmp_path / 'out', 'channels.json')['channels']
    assert [(c['name'], c['language']) for c in out] == [('Zeta', 'en'), ('Alpha', 'zxx'), ('beta', 'es')]
    for path in (tmp_path / 'out').rglob('*.json'):                             # the same content gives the same bytes
        assert path.read_bytes() == (tmp_path / 'again' / path.relative_to(tmp_path / 'out')).read_bytes()


def test_the_language_of_a_new_channel_is_what_youtube_hears(site, mod, capsys):
    tube = Tube()
    tube.pages[CHANNEL_URL] = 200, '"externalId":"%s" <meta property="og:title" content="Sailor">' % UC
    tube.channel([entry(1, 'Age of Pirates en español'), entry(2)])
    tube.pages['watch?v=' + vid(1)] = 200, spoken('en-US', 'en')
    tube.pages['watch?v=' + vid(2)] = 200, spoken()
    assert run(site, mod, 'channel', 'add', CHANNEL_URL, net=tube) == 1
    assert 'YouTube hears en on 1, no speech on 1' in capsys.readouterr().out and not load(site, 'channels.json')['channels']
    assert run(site, mod, 'channel', 'add', CHANNEL_URL, '--language', 'es', net=tube) == 2
    row = load(site, 'channels.json')['channels'][0]
    assert (row['language'], row['heard']) == ('es', {'en': 1, 'none': 1}) and 'listen to one video' in capsys.readouterr().out
    run(site, mod, 'videos', net=tube)
    assert run(site, mod, 'channel', 'hear', 'sailor', '--language', 'en', net=tube) == 0
    assert {v['language'] for v in load(site, 'videos.json')['videos']} == {'en'}
    assert run(site, mod, 'channel', 'hear', 'sailor', '--language', 'English', net=tube) == 1
    assert videos.heard_on('consent page') is None


def test_a_dubbed_video_counts_only_its_original_audio():
    audio = ''.join('"audioTrack":%s ' % json.dumps(t) for t in [
        {'displayName': 'Arabic', 'id': 'ar.10', 'isAutoDubbed': True},
        {'displayName': 'English (US)', 'id': 'en-US.10', 'isAutoDubbed': True},
        {'displayName': 'Spanish (US) original', 'id': 'es-US.4'}])
    assert videos.heard_on(audio + spoken('ar', 'en-US', 'es')) == {'es'}
    assert videos.heard_on(spoken('ko')) == {'ko'}


def test_the_export_runs_from_the_skill_folder_alone(site, mod, tmp_path):
    release(site, mod)
    scripts = Path(website.__file__).parent
    alone = tmp_path / 'build' / 'skill' / 'scripts'
    alone.mkdir(parents=True)
    for source in scripts.glob('*.py'):
        (alone / source.name).write_bytes(source.read_bytes())
    done = subprocess.run([sys.executable, '-B', str(alone / 'website.py'), '--content', str(site), 'export', '--out',
                           str(tmp_path / 'public')], capture_output=True, text=True, encoding='utf-8')
    assert done.returncode == 0, done.stdout + done.stderr
    assert load(tmp_path / 'public', 'posts/version-1-0.json')['title'] == 'Version 1.0: Ships'
    assert website.repo_of(alone) is None and website.repo_of(scripts) == scripts.parents[3]


def test_the_facts_never_go_into_the_mod(site, mod, capsys):
    setting(site, facts={'mods': ['.'], 'out': '../mod/facts.json'})
    assert run(site, mod, 'facts') == 1
    assert 'never goes into the public mod' in capsys.readouterr().out


def test_the_word_draft_in_a_sentence_is_no_draft_mark(site, mod):
    write(mod, '1.0', CHANGELOG + '- Draft animals are faster.\n')
    assert release(site, mod) == 0


def test_a_removed_post_returns_only_as_it_was(site, mod):
    release(site, mod)
    (site / 'posts' / 'version-1-0.json').unlink()
    write(mod, '1.0', CHANGELOG.replace('Water.', 'Land.'))
    assert release(site, mod) == 1 and not list((site / 'posts').glob('*.json'))
    write(mod, '1.0', CHANGELOG)
    assert release(site, mod) == 0 and run(site, mod, 'check') == 0


def test_an_odd_answer_neither_revives_a_video_nor_crashes(site, mod, tmp_path, monkeypatch):
    tube = Tube()
    agreed_channel(site, mod, tube)
    tube.channel([entry(1)], lives=[])
    run(site, mod, 'videos', net=tube)
    run(site, mod, 'check', '--links', '5', net=tube)
    monkeypatch.setattr(videos, 'today', lambda: '2999-01-01')
    run(site, mod, 'check', '--links', '5', net=tube)
    tube.pages['oembed'] = 200, '<html>Before you continue</html>'
    assert run(site, mod, 'check', '--links', '5', net=tube) == 2
    assert load(site, 'videos.json')['videos'][0]['gone']
    assert run(site, mod, 'videos', 'add', 'https://youtu.be/' + vid(9), net=tube) == 1


def test_one_bad_link_does_not_lose_the_others(site, mod):
    tube = Tube()
    agreed_channel(site, mod, tube)
    good = pasted(tube, 5, author='Sailor', cid=UC)
    assert run(site, mod, 'videos', 'add', good, 'https://youtu.be/' + vid(6), net=tube) == 1
    assert [v['youtube'] for v in load(site, 'videos.json')['videos']] == [vid(5)]


def test_every_link_of_the_posts_gets_its_turn(site, mod):
    write(mod, '1.0', CHANGELOG + '- [a](https://a.invalid/x) and https://b.invalid/y\n')
    release(site, mod)
    tube = Tube()
    tube.pages['//a.invalid'] = 200, ''
    assert run(site, mod, 'check', '--links', '1', net=tube) == 0
    assert run(site, mod, 'check', '--links', '1', net=tube) == 2
    assert tube.calls == ['https://a.invalid/x', 'https://b.invalid/y']


def test_a_link_that_answers_429_does_not_stand_first_for_ever(site, mod):
    write(mod, '1.0', CHANGELOG + '- https://a.invalid/x and https://b.invalid/y\n')
    release(site, mod)
    tube = Tube()
    tube.pages['//a.invalid'] = 429
    tube.pages['//b.invalid'] = 200, ''
    run(site, mod, 'check', '--links', '1', net=tube)
    assert run(site, mod, 'check', '--links', '1', net=tube) == 0
    assert tube.calls == ['https://a.invalid/x', 'https://b.invalid/y']


def test_too_many_requests_still_leaves_the_round_checked(site, mod, capsys):
    tube = Tube()
    release(site, mod)
    known_channel(site, mod, tube)
    tube.pages['channel_id='] = 429
    tube.pages['oembed'] = 429
    assert run(site, mod, 'round', '--no-facts', net=tube) == 2
    assert 'too many requests' in capsys.readouterr().out


@pytest.mark.parametrize('args', [('videos', 'import', 'no-such-list.json'), ('channel', 'add', 'nonsense')])
def test_an_operator_mistake_is_said_in_words(site, mod, args, capsys):
    assert run(site, mod, *args) == 1
    assert 'FAILED' in capsys.readouterr().out


# ---------------------------------------------------------------- facts

def test_facts_call_the_wiki_skill_and_keep_the_old_file_without_the_game(site, mod, monkeypatch):
    calls = []

    def fake(command, **kw):
        calls.append(command)
        if '--out' in command:
            Path(command[command.index('--out') + 1]).write_text('{}', encoding='utf-8')
            return subprocess.CompletedProcess(command, 0, '3 things, 2 links\n', '')
        return subprocess.CompletedProcess(command, 2, '', 'The original game is not on this machine: x')
    monkeypatch.setattr(website.subprocess, 'run', fake)
    assert run(site, mod, 'facts') == 0
    assert calls[0][1].endswith('wiki_data.py') and calls[0][calls[0].index('--mod') + 1] == str(mod.resolve())
    old = (site / 'facts' / 'facts.json').read_text(encoding='utf-8')
    assert run(site, mod, 'facts') == 2 and (site / 'facts' / 'facts.json').read_text(encoding='utf-8') == old


# ---------------------------------------------------------------- held back

WINTER = """# Version 1.1: Winter

News of the winter.

## Maps
- **Frost Giant Peak** \u2014 a map.
- **Silent Lake** \u2014 another map.

### Frost Giant Peak
- Jotun stand here.

## Natives
- The village on the lake.

## Bugfixes
- The Frost Giant no longer walks on water.
- Fixed two.
"""


def thing(found, name, **more):
    return dict({'id': found, 'kind': found.split(':')[0], 'name': name}, **more)


def shot(path):
    return {'file': path, 'ours': True}


def game_facts():
    link = lambda a, how, b, **more: dict({'from': a, 'how': how, 'to': b}, **more)
    return {'format': 1, 'things': [
        thing('map:xxfrost', 'Frost Giant Peak', pictures={'icon': shot('maps/peak/icon.png'), 'loading': shot('maps/snow.png')}),
        thing('map:xxlake', 'Silent Lake', pictures={'loading': shot('maps/snow.png')},
              lives=[{'unit': 'unit:xxfrostgiant', 'name': 'Big one'}, {'unit': 'unit:xxelf', 'name': 'Elf'}]),
        thing('civ:xxfrostvillage', 'Jotun Home'),
        thing('civ:xxlakevillage', 'Lake Village',
              variations=[{'maps': ['map:xxfrost', 'map:xxlake'], 'units': ['unit:xxelf']},
                          {'maps': ['map:xxfrost'], 'units': ['unit:xxfrostgiant']}],
              texts={'about': [{'head': '', 'text': ['The Frost Giant lives near.', 'A calm lake.']}]}),
        thing('unit:xxfrostgiant', 'Jotun', picture=shot('units/giant.png')),
        thing('unit:xxelf', 'Elf', picture=shot('units/elf.png')),
        thing('tech:xxovertime', 'Long Shift', owner='civ:xxfrostvillage', picture=shot('techs/shift.png')),
        thing('tech:xxcocoa', 'Cocoa', owner='civ:xxlakevillage')],
        'links': [link('map:xxfrost', 'has', 'civ:xxlakevillage'),
                  link('civ:xxlakevillage', 'offers', 'tech:xxcocoa', map='map:xxfrost'),
                  link('civ:xxlakevillage', 'offers', 'tech:xxcocoa', map='map:xxlake'),
                  link('civ:xxfrostvillage', 'trains', 'unit:xxfrostgiant')],
        'problems': ['unit:xxfrostgiant: no button', 'unit:xxelf: no button']}


@pytest.fixture
def winter(site, mod, tmp_path):
    """a site with one post, three videos of an agreed maker and a facts file, all of them touching one thing"""
    write(mod, '1.1', WINTER)
    assert run(site, mod, 'changelog', '--version', '1.1', '--released', '2020-02-02', '--maps', 'xxfrost,xxlake') == 0
    agreed_channel(site, mod, Tube())
    listed = tmp_path / 'videos.json'
    listed.write_text(json.dumps([{'youtube': vid(n), 'title': title, 'channel': 'sailor', 'year': 2024, 'live': False, 'play': ALONE}
                                  for n, title in [(1, 'A sea battle'), (2, 'A quiet title'), (3, 'The Frost Giant wakes')]]),
                      encoding='utf-8')
    assert run(site, mod, 'videos', 'import', str(listed)) == 0
    (site / 'facts').mkdir()
    (site / 'facts' / 'facts.json').write_text(json.dumps(game_facts()), encoding='utf-8')
    return site


def hold(site, mod, **change):
    values = dict(maps='xxfrost', natives='xxFrostVillage', units='xxFrostGiant', technologies='xx*Frost*',
                  words='Frost Giant,Jotun', videos=vid(2), reason='decided', by='the owner', owner_word='leave the giant out')
    values.update(change)
    args = [x for k, v in values.items() if v is not None for x in ('--' + k.replace('_', '-'), v)]
    return run(site, mod, 'held', 'add', 'frost-giant', '--name', 'Frost Giant', *args)


def files(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes() for p in sorted(folder.rglob('*.json'))}


def test_a_held_back_thing_is_in_no_public_file_and_lifting_brings_it_back(winter, mod, tmp_path):
    assert public(winter, mod, tmp_path / 'before') == 0
    content = (winter / 'posts' / 'version-1-1.json').read_bytes()
    assert hold(winter, mod) == 0 and public(winter, mod, tmp_path / 'after') == 0
    post = load(tmp_path / 'after', 'posts/version-1-1.json')
    assert post['maps'] == ['xxlake'] and posts.addresses(post['body']) == ['maps', 'natives', 'bugfixes']
    items = [i['text'] for b in post['body'] if b['type'] == 'list' for i in b['items']]
    assert items == ['**Silent Lake** \u2014 another map.', 'The village on the lake.', 'Fixed two.']
    assert [v['youtube'] for v in load(tmp_path / 'after', 'videos.json')['videos']] == [vid(1)]
    found = load(tmp_path / 'after', 'facts.json')
    things = {t['id']: t for t in found['things']}
    assert sorted(things) == ['civ:xxlakevillage', 'map:xxlake', 'tech:xxcocoa', 'unit:xxelf']
    assert things['civ:xxlakevillage']['variations'] == [{'maps': ['map:xxlake'], 'units': ['unit:xxelf']}]
    assert things['civ:xxlakevillage']['texts']['about'][0]['text'] == ['A calm lake.']
    assert [x['unit'] for x in things['map:xxlake']['lives']] == ['unit:xxelf']
    assert things['map:xxlake']['pictures']['loading'] == shot('maps/snow.png')               # shared: stays
    assert [x.get('map') for x in found['links']] == ['map:xxlake'] and found['problems'] == ['unit:xxelf: no button']
    everything = b''.join(files(tmp_path / 'after').values()).lower()
    for word in (b'frost', b'jotun', b'giant', b'held'):
        assert word not in everything
    assert (winter / 'posts' / 'version-1-1.json').read_bytes() == content                    # the content keeps it all
    assert run(winter, mod, 'held', 'lift', 'frost-giant', '--by', 'the owner', '--owner-word', 'bring the giant back') == 0
    assert public(winter, mod, tmp_path / 'again') == 0 and files(tmp_path / 'again') == files(tmp_path / 'before')


def test_held_back_is_said_once_as_information(winter, mod, capsys):
    assert hold(winter, mod) == 0
    capsys.readouterr()
    assert run(winter, mod, 'check') == 0
    said = capsys.readouterr().out
    assert said.count('held back by decision: 1') == 1
    assert 'lost' not in said and 'NEEDS A PERSON' not in said and 'Frost' not in said and 'CHANGED' not in said


def test_a_new_held_back_video_is_not_news(winter, mod, capsys):
    assert hold(winter, mod) == 0
    tube = Tube()
    tube.channel([entry(9, 'Age of Pirates: Jotun rises')], lives=[])
    capsys.readouterr()
    assert run(winter, mod, 'videos', net=tube) == 0
    said = capsys.readouterr().out
    assert 'Jotun' not in said and 'held back by decision: 1' in said
    assert vid(9) in [v['youtube'] for v in load(winter, 'videos.json')['videos']]


def test_the_guard_stops_what_the_list_does_not_cut(winter, mod, tmp_path, capsys):
    facts = game_facts()
    facts['things'][1]['name'] = 'Jotun Lake'                                   # a thing that stays, named after the held one
    (winter / 'facts' / 'facts.json').write_text(json.dumps(facts), encoding='utf-8')
    assert hold(winter, mod) == 1
    assert public(winter, mod, tmp_path / 'out') == 1 and not (tmp_path / 'out').exists()
    assert 'still in the public files: facts.json.things[0].name: "jotun"' in capsys.readouterr().out


@pytest.mark.parametrize('without', [{'owner_word': None}, {'by': None}, {'owner_word': 'ok'}])
def test_only_the_owners_word_adds_or_lifts(winter, mod, without):
    assert hold(winter, mod, **without) == 1 and not (winter / 'held_back.json').exists()
    assert hold(winter, mod) == 0
    assert run(winter, mod, 'held', 'lift', 'frost-giant', '--by', 'an agent') == 1


@pytest.mark.parametrize('damage', [lambda e: e[0].update(units=[]), lambda e: e.clear(),
                                    lambda e: e[0].update(lifted='2020-03-03')])
def test_an_entry_is_never_cut_down_deleted_or_lifted_by_hand(winter, mod, tmp_path, damage):
    assert hold(winter, mod) == 0
    doc = load(winter, 'held_back.json')
    damage(doc['entries'])
    (winter / 'held_back.json').write_text(json.dumps(doc), encoding='utf-8')
    assert run(winter, mod, 'check') == 1 and public(winter, mod, tmp_path / 'out') == 1


def test_the_finished_site_is_scanned_before_it_goes_live(winter, mod, tmp_path):
    assert hold(winter, mod) == 0
    built = tmp_path / 'built'
    (built / 'img').mkdir(parents=True)
    (built / 'index.html').write_text('<h1>Silent Lake</h1>', encoding='utf-8')
    (built / 'img' / 'snow.png').write_bytes(b'x')
    assert run(winter, mod, 'held', 'scan', str(built)) == 0
    for name, text in (('news.html', '<a href="/maps/xxfrost/">peak</a>'), ('search.js', '["J\u00f6tun"]'),
                       ('img/shift.png', 'x')):
        (built / name).write_text(text, encoding='utf-8')
        assert run(winter, mod, 'held', 'scan', str(built)) == 1, name
        (built / name).unlink()
    assert run(winter, mod, 'held', 'scan', str(tmp_path / 'nowhere')) == 1
    assert run(winter, mod, 'held', 'scan', str(built), '--facts', str(tmp_path / 'nowhere.json')) == 1


# ---------------------------------------------------------------- which mods are on

GAME = '<string _locid="1">Queen Amina</string><string _locid="2">Napoleon</string><string _locid="3">Letters of Carl Gustaf</string>'


@pytest.fixture
def sailing(site, mod):
    """an agreed maker with three new videos, and a site that knows the name of another mod"""
    tube = Tube()
    agreed_channel(site, mod, tube)
    setting(site, other_mods=[r'other world', r'\bOW\b'])
    tube.channel([entry(1), entry(2, 'Age of Pirates / OW'), entry(3, words='also with Other World')], lives=[])
    assert run(site, mod, 'videos', net=tube) == 2
    return site


def shown(site, mod, out):
    run(site, mod, 'export', '--out', str(out))
    return {v['youtube'] for v in load(out, 'videos.json')['videos']}


def test_no_video_is_shown_before_somebody_looked(sailing, mod, tmp_path, capsys):
    assert shown(sailing, mod, tmp_path / 'a') == set()
    capsys.readouterr()
    assert run(sailing, mod, 'check') == 2
    said = capsys.readouterr().out
    assert '3 not shown until somebody looked' in said and 'names OW' in said and 'names Other World' in said


def test_one_after_the_other_is_shown_and_both_at_once_never(sailing, mod, tmp_path):
    assert look(sailing, mod, 'alone', vid(1)) == look(sailing, mod, 'apart', vid(2)) == look(sailing, mod, 'together', vid(3)) == 0
    assert shown(sailing, mod, tmp_path / 'a') == {vid(1), vid(2)}
    assert run(sailing, mod, 'check') == 0
    tube = Tube()                                                    # a later import does not bring it back
    tube.channel([entry(3, 'Age of Pirates: a new title')], lives=[])
    assert run(sailing, mod, 'videos', net=tube) == 0
    assert shown(sailing, mod, tmp_path / 'b') == {vid(1), vid(2)}


def test_a_list_cannot_change_what_somebody_saw(sailing, mod, tmp_path):
    look(sailing, mod, 'together', vid(1))
    listed = tmp_path / 'list.json'
    row = {'youtube': vid(1), 'title': 'Age of Pirates: a battle', 'channel': 'sailor', 'year': 2020, 'live': False}
    listed.write_text(json.dumps([dict(row, play=ALONE)]), encoding='utf-8')
    assert run(sailing, mod, 'videos', 'import', str(listed)) == 2 and shown(sailing, mod, tmp_path / 'a') == set()
    listed.write_text(json.dumps([dict(row, youtube=vid(7), play={'mods': 'alone', 'seen': ' '})]), encoding='utf-8')
    assert run(sailing, mod, 'videos', 'import', str(listed)) == 2
    assert vid(7) not in [v['youtube'] for v in load(sailing, 'videos.json')['videos']]


def test_a_leader_nobody_knows_means_another_mod(sailing, mod, monkeypatch, capsys):
    monkeypatch.setattr(played, 'texts', lambda mod: GAME)
    before = load(sailing, 'videos.json')
    assert look(sailing, mod, 'alone', vid(1), more=['--leaders', 'queen amina, Carl Gustaf']) == 1      # not a text of its own
    assert 'neither the game nor this mod knows Carl Gustaf' in capsys.readouterr().out and load(sailing, 'videos.json') == before
    assert look(sailing, mod, 'together', vid(1), more=['--leaders', 'Queen Amina, Carl Gustaf']) == 0
    assert look(sailing, mod, 'alone', vid(2), more=['--leaders', 'Queen Amina, Napoleon']) == 0
    monkeypatch.setattr(played, 'texts', lambda mod: None)                                             # no game here: said, not guessed
    assert look(sailing, mod, 'alone', vid(3), more=['--leaders', 'Carl Gustaf']) == 2


@pytest.mark.parametrize('args', [('alone', vid(1)), (vid(1), 'alone'), (vid(8), 'alone', '--seen', 'x'), (vid(1), 'maybe', '--seen', 'x')])
def test_an_answer_without_proof_or_video_is_refused(sailing, mod, args):
    before = load(sailing, 'videos.json')
    assert run(sailing, mod, 'videos', 'looked', *args) == 1 and load(sailing, 'videos.json') == before


def test_the_same_look_says_which_pages_show_the_video(sailing, mod, tmp_path):
    assert look(sailing, mod, 'alone', vid(1), more=['--shows', 'xxanything']) == 0             # no facts file: taken as given
    (sailing / 'facts').mkdir(exist_ok=True)
    (sailing / 'facts' / 'facts.json').write_text(json.dumps(game_facts()), encoding='utf-8')
    before = load(sailing, 'videos.json')
    assert look(sailing, mod, 'alone', vid(2), more=['--shows', 'xxlake,xxnowhere']) == 1 and load(sailing, 'videos.json') == before
    assert look(sailing, mod, 'alone', vid(2), more=['--shows', 'XXLake, unit:xxelf']) == 0
    assert public(sailing, mod, tmp_path / 'out') == 0
    rows = {v['youtube']: v for v in load(tmp_path / 'out', 'videos.json')['videos']}
    assert rows[vid(2)]['of'] == ['xxlake', 'xxelf'] and rows[vid(1)]['of'] == ['xxanything']


def test_the_leaders_of_the_mod_count_too(mod, monkeypatch):
    folder = mod / 'data' / 'strings' / 'english'
    folder.mkdir(parents=True)
    (folder / 'names.xml').write_text('<string _locid="9">Captain Own</string>', encoding='utf-8')
    done = subprocess.CompletedProcess([], 0, stdout=GAME.encode())
    monkeypatch.setattr(played.subprocess, 'run', lambda *a, **k: done)
    assert played.strangers(['Captain Own', 'Napoleon', 'Sir Nobody'], played.texts(mod)) == ['Sir Nobody']
