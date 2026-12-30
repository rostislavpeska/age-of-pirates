"""Shared pieces of the website-update skill: the content files, the address ledger and the plain-words report."""
import datetime
import json
import os
import re
from pathlib import Path

FORMAT = 1
DRY = False          # --dry-run: everything is read and reported, nothing is written


class Problem(Exception):
    """a mistake of the call or of the files; the command stops"""


def visible(text):
    """the words a reader sees: a link as its words, no emphasis marks"""
    return re.sub(r'[*`~]', '', re.sub(r'\[([^\]]*)\]\([^)]*\)', r'\1', text))


def today():
    return datetime.date.today().isoformat()


def day(text):
    """the date of `2026-11-07`, else None"""
    if not isinstance(text, str) or not re.fullmatch(r'\d{4}-\d\d-\d\d', text):
        return None
    try:
        return datetime.date.fromisoformat(text)
    except ValueError:
        return None


def read_json(path, default=None):
    path = Path(path)
    if not path.is_file():
        if default is None:
            raise Problem('%s is missing: run `website.py init` or check the content folder' % path)
        return default
    try:
        doc = json.loads(path.read_text(encoding='utf-8-sig'))
    except ValueError as e:
        raise Problem('%s is not valid JSON: %s' % (path, e))
    if isinstance(doc, dict) and doc.get('format', FORMAT) != FORMAT:
        raise Problem('%s has format %s; this tool writes format %s' % (path, doc.get('format'), FORMAT))
    return doc


def write_json(path, doc):
    """the whole text first, then a swap: a failure never leaves a half file"""
    if DRY:
        return
    path = Path(path)
    text = json.dumps(doc, ensure_ascii=False, indent=1) + '\n'
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + '.part')
    part.write_text(text, encoding='utf-8', newline='\n')
    os.replace(part, path)


class Lock:
    """one run at a time on a content folder: two would write over each other, and a maker's "no" could be lost"""

    def __init__(self, folder):
        self.path, self.held = Path(folder) / '.lock', False

    def __enter__(self):
        if DRY:
            return self
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            handle = os.open(self.path, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            raise Problem('another run is working on this content folder (try again when it ends); if none is running, '
                          'delete %s' % self.path)
        os.write(handle, ('%s\n' % datetime.datetime.now().isoformat(timespec='seconds')).encode())
        os.close(handle)
        self.held = True
        return self

    def __exit__(self, *error):
        if self.held:
            self.path.unlink(missing_ok=True)
            self.held = False


class Content:
    """the content folder of a website: site.json, channels.json, videos.json, addresses.json, posts/, facts/"""

    def __init__(self, folder):
        self.root = Path(folder)

    def site(self):
        return read_json(self.root / 'site.json')

    def channels(self):
        return read_json(self.root / 'channels.json')

    def videos(self):
        return read_json(self.root / 'videos.json')

    def posts(self):
        """address -> post, from the files"""
        return {p.stem: read_json(p) for p in sorted((self.root / 'posts').glob('*.json'))}

    def ledger(self):
        return read_json(self.root / 'addresses.json')

    def issue(self, addresses, pins=None):
        """append to the ledger: an address that was ever issued stays in it; `pins` fixes what a post says"""
        doc = self.ledger()
        more = [a for a in dict.fromkeys(addresses) if a not in doc['addresses']]
        if more or pins:
            doc['addresses'] = sorted(doc['addresses'] + more)
            doc.setdefault('pins', {}).update(pins or {})
            write_json(self.root / 'addresses.json', doc)

    def save_videos(self, doc):
        doc['videos'].sort(key=lambda v: (str(v.get('published') or v.get('year') or ''), v['youtube']), reverse=True)
        write_json(self.root / 'videos.json', doc)
        self.issue('video:' + v['youtube'] for v in doc['videos'])

    def save_channels(self, doc):
        write_json(self.root / 'channels.json', doc)
        self.issue('channel:' + c['key'] for c in doc['channels'])


class Report:
    """what is new, what changed, what needs a person, what failed"""
    PARTS = (('new', 'NEW'), ('changed', 'CHANGED'), ('person', 'NEEDS A PERSON'), ('note', 'NOTE'), ('fail', 'FAILED'))

    def __init__(self):
        for key, _ in self.PARTS:
            setattr(self, key, [])

    def text(self):
        out = []
        for key, head in self.PARTS:
            lines = getattr(self, key)
            if lines:
                out.append(head)
                out += ['  - ' + line for line in lines]
        if not (self.new or self.changed):
            out.insert(0, 'Nothing is new and nothing changed.')
        if not (self.person or self.fail):
            out.append('Nothing needs a person.')
        return '\n'.join(out)

    def code(self):
        """0 done, 2 something needs a person, 1 failed"""
        return 1 if self.fail else 2 if self.person else 0
