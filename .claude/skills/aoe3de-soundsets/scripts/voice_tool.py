"""One generated character voice, from the script to the game files, with a gate at each end.

    python voice_tool.py script VOICE.json [--tries N] [--limit CREDITS]     before a paid call: exit 1 = do not generate
    python voice_tool.py save   ANSWER.txt TAKE.mp3                          the sound of a saved text_to_speech answer
    python voice_tool.py cut    VOICE.json SCENE TAKE.mp3 CUTS               find the lines in a long take
    python voice_tool.py shorten IN.wav first|last|fit OUT.wav               keep one sentence of a cut line, or all words
                                                                             with shorter pauses and at most 10% faster
    python voice_tool.py level  CUTS OUT [--reference FOLDER] [--like PATTERN]   game WAVs, as loud as the reference voice
    python voice_tool.py level  CUTS OUT --leader                            game MP3s, as loud as the leaders of the game
    python voice_tool.py check  VOICE.json [--root FOLDER] [--reference FOLDER] [--like PATTERN]
                                                                             finished files: exit 1 = not for the game

Exit 2 of `check` = something was NOT checked: no reference voice, so no loudness, or no native speaker has read and heard
the lines yet. That is not a pass.

VOICE.json:
    {"voice": "hunter", "language": "ko", "model": "eleven_v4",
     "native_speaker": "who read and heard the lines, and when",
     "scenes": {"calm": [{"act": "[gruff, clear strong voice] He kneels in the snow…"},
                         {"line": "Select_1", "act": "[gruff, firm, full voice] The tracks are still warm."},
                         {"act": "It is not far."}]},
     "lines": {"Select_1": {"text": "The tracks are still warm.", "english": "…", "file": "sound/x/Hunter_Select_1.wav",
                            "heard": "what speech_to_text returned for the finished file",
                            "accept": {"length": "why this one may be longer"}}}}
Line names are KIND_NUMBER; the kind picks the reference lines. `accept` takes quiet, length and fragment, each with a
reason. Words, format, loudness and clicks have no exception.

"kind": "leader" in the file = the chat lines of a computer leader: whole sentences in MP3. Line names are free (use the chat
tag), and length, voice and loudness are held against numbers measured on the game's leaders, so no reference folder is
needed. English numbers count as the same word in digits and in letters: speech_to_text writes 49 for forty-nine.
"""
import argparse
import base64
import glob
import json
import math
import os
import re
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import inspect_wav  # noqa: E402

GAME_RATE = 22050
CUT_RATE = 44100
PAUSE = '[long pause]'
REFERENCE = HERE.parents[3] / 'sound' / 'korean'
LIKE = 'Koreans_Soldier_{kind}_*_AoE2.wav'

# Limits. The game numbers are from 3,504 unit lines of the base game, measured 2026-12-28 (SKILL.md, "What the game does").
MIN_VOICED = 0.45           # share of real voice; 2 of 100 lines of the game are below it, 6 of 100 of the shortest
MAX_SECONDS = 1.8           # 99 of 100 lines of the game are shorter
AIM_SECONDS = 1.31          # 95 of 100
MAX_SYLLABLES = 8           # Korean: about 0.2 s for a syllable
MAX_PEAK_DB = -1.0
TOP_TOLERANCE_DB = 1.0      # loudest 200 ms against the reference line of the same kind
BODY_TOLERANCE_DB = 3.0     # speech body against the same
EDGE = 1000                 # sample value in the first and last 5 ms; more is a click
MIN_BORDER = 0.20           # seconds of quiet at both sides of a cut. The 2026-10-13 cut into a line had 0.07.
SCENE_PAUSE = 0.55          # seconds; in 13 takes a [long pause] was 0.57 to 1.6, a pause between two sentences mostly under 0.53
PAUSE_LEAD = 0.03           # the shortest pause between blocks must be this much longer than the longest one inside a block
FIT = (0.6, 1.8)            # length of a cut against its share of the text; 0.77 to 1.55 in 39 good cuts

# A computer leader: 240 chat lines of six leaders of the base game, measured 2026-12-29 (SKILL.md, "Leader chat lines").
LEADER = {
    'form': ('mp3', 1, 44100),
    'bitrate': '80k',
    'voiced': 0.60,         # 99 of 100 lines of the game are above it
    'seconds': 12.2,        # 99 of 100 are shorter
    'aim': 9.7,             # 95 of 100
    'words': 24,            # about 2.5 words a second
    'peak': MAX_PEAK_DB - 1,                # before the MP3 is made: the coding adds up to 1 dB to a peak
    'target': (-12.8, -23.5, -20.5),        # loudest 200 ms, speech body, most for the body: the level of the newer leaders
}
UNIT = {'voiced': MIN_VOICED, 'seconds': MAX_SECONDS}

# Mood words that made the voice lose its tone (measured: SKILL.md, "Mood words").
QUIET = re.compile(r'\b(whisper\w*|hush\w*|quiet\w*|soft\w*|murmur\w*|mutter\w*|low|under (?:his|her|their) breath|breath held)\b', re.I)
TAG = re.compile(r'\[[^\]]*\]')
ACCEPTABLE = {'quiet', 'length', 'fragment'}


# ---------------------------------------------------------------- the voice file

def load_voice(path):
    voice = json.loads(Path(path).read_text(encoding='utf-8'))
    if voice.get('kind', 'unit') not in ('unit', 'leader'):
        raise SystemExit('kind is "unit" or "leader", not %s' % voice['kind'])
    for name, line in voice['lines'].items():
        accept = line.get('accept', {})
        unknown = set(accept) - ACCEPTABLE
        if unknown:
            raise SystemExit('%s: no exception is possible for %s' % (name, ', '.join(sorted(unknown))))
        if [k for k, why in accept.items() if len(str(why).strip()) < 10]:
            raise SystemExit('%s: an exception needs its reason in words' % name)
    return voice


def spoken(act):
    return re.sub(r'\s+', ' ', TAG.sub(' ', act)).strip()


def bare(text):
    """The words alone: no marks, no spaces, one letter case, no [laughs] that speech_to_text adds."""
    return ''.join(c for c in TAG.sub('', text).lower() if c.isalnum())


ONES = ('zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen '
        'eighteen nineteen').split()
TENS = 'twenty thirty forty fifty sixty seventy eighty ninety'.split()


def in_letters(n):
    if n < 20:
        return ONES[n]
    if n < 100:
        return TENS[n // 10 - 2] + ('' if n % 10 == 0 else ' ' + ONES[n % 10])
    if n < 1000:
        return ONES[n // 100] + ' hundred' + ('' if n % 100 == 0 else ' ' + in_letters(n % 100))
    return str(n)


def same_words(heard, line, language=''):
    """Is it the same sentence? In English 49 is forty-nine."""
    if language == 'en':
        heard, line = (re.sub(r'\d+', lambda m: in_letters(int(m.group(0))), TAG.sub('', s)) for s in (heard, line))
    return bare(heard) == bare(line)


def syllables(text):
    return len(re.findall('[가-힣]', text))


def weight(text):
    """How long a line is: syllables in Korean, letters in English. An English line may hold one Korean word."""
    korean, letters = syllables(text), len(bare(text))
    return korean if 2 * korean > letters else letters


def scene_text(blocks):
    """Exactly what is sent to the generator: a long pause after every block."""
    return ' '.join('%s %s' % (b['act'].strip(), PAUSE) for b in blocks)


# ---------------------------------------------------------------- before a paid call

def check_script(voice, tries=1, limit=None):
    """[problem], credits. Every problem here cost a wasted take before."""
    bad, credits, seen = [], 0, []
    model = voice.get('model', '')
    if not voice.get('language'):
        bad.append('no language: the generator guesses it')
    for scene, blocks in voice['scenes'].items():
        text = scene_text(blocks)
        credits += len(text) * tries
        if 'line' in blocks[0] or 'line' in blocks[-1]:
            bad.append('%s: a needed line is first or last. Put acting before and after it, or the cut has no pause' % scene)
        if '<break' in text and not model.startswith('eleven_multilingual'):
            bad.append('%s: %s takes no <break>; use %s' % (scene, model, PAUSE))
        if TAG.search(text) and model.startswith('eleven_multilingual'):
            bad.append('%s: %s takes no mood words in brackets' % (scene, model))
        if '!!' in text:
            bad.append('%s: "!!" does not make a feeling; write the mood in brackets' % scene)
        for block in blocks:
            name = block.get('line')
            accept = voice['lines'].get(name, {}).get('accept', {}) if name else block.get('accept', {})
            quiet = [m.group(0) for tag in TAG.findall(block['act']) for m in QUIET.finditer(tag)]
            if quiet and 'quiet' not in accept:
                bad.append('%s: "%s" on %s takes the tone out of the voice. Say "full voice", "firm"' % (scene, quiet[0], name or 'the acting'))
            if not name:
                continue
            seen.append(name)
            if name not in voice['lines']:
                bad.append('%s: %s is not in "lines"' % (scene, name))
                continue
            want = voice['lines'][name]['text']
            if bare(spoken(block['act'])) != bare(want):
                bad.append('%s: %s says "%s", the line is "%s"' % (scene, name, spoken(block['act']), want))
            if voice.get('kind') == 'leader':
                if len(want.split()) > LEADER['words'] and 'length' not in accept:
                    bad.append('%s: %d words. The game: 95 of 100 leader lines are under %.1f s, about %d words'
                               % (name, len(want.split()), LEADER['aim'], LEADER['words']))
            elif syllables(want) > MAX_SYLLABLES and 'length' not in accept:
                bad.append('%s: %d syllables, about %.1f s. The game: 95 of 100 lines are under %.2f s. Shorten to %d'
                           % (name, syllables(want), syllables(want) * 0.2, AIM_SECONDS, MAX_SYLLABLES))
    for name in voice['lines']:
        if seen.count(name) != 1:
            bad.append('%s is in %d scenes, not in one' % (name, seen.count(name)))
    if limit is not None and credits > limit:
        bad.append('%d credits for %d tries, the limit is %d' % (credits, tries, limit))
    return bad, credits


# ---------------------------------------------------------------- sound

def decode(path, rate):
    out = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-ac', '1', '-ar', str(rate), '-f', 'f32le', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(out, np.float32).astype(float)


def read_wav(path):
    with wave.open(str(path), 'rb') as w:
        form = (w.getnchannels(), w.getsampwidth() * 8, w.getframerate())
        raw = w.readframes(w.getnframes())
    if form[1] != 16:
        return form, None
    x = np.frombuffer(raw, np.int16).astype(float) / 32768
    return form, x.reshape(-1, form[0]).mean(1)


def write_wav(path, x, rate):
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(np.round(np.clip(x, -1, 32767 / 32768) * 32768).astype('<i2').tobytes())


def write_mp3(path, x, rate, bitrate):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'f32le', '-ar', str(rate), '-ac', '1', '-i', '-', '-map_metadata', '-1',
                    '-c:a', 'libmp3lame', '-b:a', bitrate, str(path)], input=x.astype(np.float32).tobytes(), check=True)


def sound_form(path):
    """(codec, channels, rate) as ffprobe reads them from the file, whatever its name says."""
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'a:0', '-show_entries', 'stream=codec_name,channels,sample_rate',
                          '-of', 'json', str(path)], capture_output=True, check=True).stdout
    s = json.loads(out)['streams'][0]
    return s['codec_name'], int(s['channels']), int(s['sample_rate'])


def loudness(x, rate):
    """(peak, loudest 200 ms, speech body) in dBFS. Body = median of the 20 ms windows within 25 dB of the loudest 200 ms."""
    n = int(0.02 * rate)
    k = len(x) // n
    power = (x[:k * n].reshape(k, n) ** 2).mean(1) + 1e-12
    top = 10 * math.log10(np.convolve(power, np.ones(10) / 10, 'valid').max() if k >= 10 else power.mean())
    db = 10 * np.log10(power)
    return 20 * math.log10(np.abs(x).max() + 1e-9), top, float(np.median(db[db > top - 25]))


def speech(x, rate):
    """(seconds from the first to the last word, share of real voice).

    A 40 ms frame is speech within 30 dB of the loudest 200 ms, and voiced when it repeats itself between 60 and 420 Hz
    (normalised autocorrelation over 0.45). A test tone gives 1.0, noise 0.0, a whisper 0.2 to 0.4, a clear voice 0.6 to 0.9."""
    top = loudness(x, rate)[1]
    step = rate // 11025
    if rate % 11025:
        raise SystemExit('%d Hz is not a rate of this tool (11025, 22050, 44100)' % rate)
    if step > 1:
        h = np.sinc(np.arange(-32 * step, 32 * step + 1) / step * 0.92) * np.hamming(64 * step + 1)
        x = np.convolve(x, h / h.sum(), 'same')[::step]
    n, hop = int(11025 * 0.04), int(11025 * 0.01)
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(x, (0, n)), n)[::hop]
    frames = frames - frames.mean(1, keepdims=True)
    active = 10 * np.log10(np.maximum((frames ** 2).mean(1), 1e-12)) > top - 30
    if active.sum() < 5:
        return 0.0, 0.0
    window = np.hanning(n)
    corr = np.fft.irfft(np.abs(np.fft.rfft(frames[active] * window, 2 * n)) ** 2)[:, :n]
    own = np.fft.irfft(np.abs(np.fft.rfft(window, 2 * n)) ** 2)[:n]
    corr = corr / np.maximum(corr[:, :1], 1e-12) / np.maximum(own / own[0], 1e-3)
    voiced = corr[:, 11025 // 420:11025 // 60].max(1) > 0.45
    at = np.flatnonzero(active)
    return (at[-1] - at[0] + 1) * 0.01, float(voiced.mean())


# ---------------------------------------------------------------- cut

def pieces(x, on=-42.0, off=-50.0, join=MIN_BORDER, least=0.05):
    """Speech pieces in 10 ms steps: start over ON, hold until under OFF, one piece over a gap shorter than JOIN."""
    hop = CUT_RATE // 100
    k = len(x) // hop
    db = 10 * np.log10(np.convolve((x[:k * hop].reshape(k, hop) ** 2).mean(1), np.ones(3) / 3, 'same') + 1e-12)
    out, i = [], 0
    while i < k:
        if db[i] > on:
            a = b = i
            while a > 0 and db[a - 1] > off:
                a -= 1
            while b < k and db[b] > off:
                b += 1
            if out and a - out[-1][1] < join * 100:
                out[-1][1] = b
            else:
                out.append([a, b])
            i = b
        i += 1
    return [s for s in out if s[1] - s[0] >= least * 100], k


def match(found, blocks):
    """Give the pieces to the blocks in order: by length of the text, and by the long pause at a border."""
    m, n = len(blocks), len(found)
    talk = sum(b - a for a, b in found) / sum(weight(spoken(b['act'])) for b in blocks)
    best = [[math.inf] * (n + 1) for _ in range(m + 1)]
    back = [[0] * (n + 1) for _ in range(m + 1)]
    best[0][0] = 0
    for k in range(1, m + 1):
        want = weight(spoken(blocks[k - 1]['act'])) * talk
        for j in range(k, n + 1):
            for i in range(k - 1, j):
                if best[k - 1][i] == math.inf:
                    continue
                cost = best[k - 1][i] + math.log(sum(b - a for a, b in found[i:j]) / want) ** 2 * 4
                if i:
                    cost += max(0, 1.0 - (found[i][0] - found[i - 1][1]) / 100)
                cost += sum(max(0, (found[q][0] - found[q - 1][1]) / 100 - 0.45) for q in range(i + 1, j))
                if cost < best[k][j]:
                    best[k][j], back[k][j] = cost, i
    parts, j = [], n
    for k in range(m, 0, -1):
        parts.append((back[k][j], j))
        j = back[k][j]
    return parts[::-1], talk


def fade(x, rate, start=0.008, end=0.03):
    x = x.copy()
    a, b = int(start * rate), int(end * rate)
    x[:a] *= np.linspace(0, 1, a)
    x[-b:] *= np.linspace(1, 0, b)
    return x


def cut(blocks, x):
    """[{line, samples, seconds, before, after, fit}], [problem]. A line with too little quiet beside it is not cut at all."""
    found, total = pieces(x)
    if len(found) < len(blocks):
        return [], ['%d pieces of speech for %d blocks: two sentences have no pause between them' % (len(found), len(blocks))]
    parts, talk = match(found, blocks)
    rows, bad = [], []
    starts = {i for i, _ in parts}
    gaps = {i: (found[i][0] - found[i - 1][1]) / 100 for i in range(1, len(found))}
    border = min([g for i, g in gaps.items() if i in starts] or [math.inf])
    inner = max([g for i, g in gaps.items() if i not in starts] or [0])
    if border < SCENE_PAUSE or border < inner + PAUSE_LEAD:
        bad.append('a pause between two blocks is only %.2f s, the longest inside a block %.2f. A line may hold its neighbour: '
                   'compare the words of every cut' % (border, inner))
    for (i, j), block in zip(parts, blocks):
        if 'line' not in block:
            continue
        a, b = found[i][0], found[j - 1][1]
        before = (a - found[i - 1][1] if i else a) / 100
        after = ((found[j][0] if j < len(found) else total) - b) / 100
        fit = sum(q - p for p, q in found[i:j]) / (weight(spoken(block['act'])) * talk)
        if min(before, after) < MIN_BORDER:
            bad.append('%s: only %.2f s of quiet beside the cut, %.2f needed. Not cut' % (block['line'], min(before, after), MIN_BORDER))
            continue
        s = int((a / 100 - min(0.06, before / 2)) * CUT_RATE)
        e = int((b / 100 + min(0.20, after * 0.7)) * CUT_RATE)
        rows.append(dict(line=block['line'], samples=fade(x[max(0, s):e], CUT_RATE), seconds=(b - a) / 100, before=before, after=after, fit=fit))
        if not FIT[0] <= fit <= FIT[1]:
            bad.append('%s: the cut is %.1f times as long as its text. It holds other words or misses some' % (block['line'], fit))
    return rows, bad


def fit_length(x, want=MAX_SECONDS - 0.05, pause=0.12, most=1.10):
    """The whole line in WANT seconds, no word lost: inner pauses closed to PAUSE, then faster at the same pitch, at most MOST."""
    hop = CUT_RATE // 100

    def seconds(y):
        found, _ = pieces(y, join=0.05)
        return (found[-1][1] - found[0][0]) / 100

    if seconds(x) <= want:
        return x
    found, _ = pieces(x, join=pause)
    parts, start, half = [], 0, int(pause / 2 * CUT_RATE)
    for (_, a), (b, _) in zip(found, found[1:]):
        parts.append(fade(x[start:a * hop + half], CUT_RATE, start=0 if not parts else 0.003, end=0.01))
        start = b * hop - half
    parts.append(fade(x[start:], CUT_RATE, start=0.003 if parts else 0, end=0.03))
    x = np.concatenate(parts)
    speed = min(most, seconds(x) / want)
    if speed <= 1:
        return x
    out = subprocess.run(['ffmpeg', '-v', 'error', '-f', 'f32le', '-ar', str(CUT_RATE), '-ac', '1', '-i', '-', '-af', 'atempo=%.4f' % speed,
                          '-f', 'f32le', '-'], input=x.astype(np.float32).tobytes(), capture_output=True, check=True).stdout
    return fade(np.frombuffer(out, np.float32).astype(float), CUT_RATE)


def shorten(x, part):
    """One sentence of a line, split at its longest inner pause."""
    hop = CUT_RATE // 100
    k = len(x) // hop
    db = 10 * np.log10((x[:k * hop].reshape(k, hop) ** 2).mean(1) + 1e-12)
    quiet, best, i = db < db.max() - 38, (0, 0), 0
    while i < k:
        j = i
        while j < k and quiet[j]:
            j += 1
        if i > 40 and j < k - 30 and j - i > best[1] - best[0]:
            best = (i, j)
        i = max(j, i + 1)
    a, b = best
    if b - a < 8:
        raise SystemExit('no clear pause inside this line')
    return fade(x[:min(a + 18, b) * hop] if part == 'first' else x[max(b - 6, a) * hop:], CUT_RATE)


# ---------------------------------------------------------------- loudness

def targets(folder, like, kinds):
    """kind: (loudest 200 ms, speech body, body of its loudest line), the first two as means; None when the folder has none."""
    out = {}
    for kind in kinds:
        files = sorted(glob.glob(os.path.join(glob.escape(str(folder)), like.format(kind=kind))))
        if not files:
            return None
        rows = [loudness(x, form[2]) for form, x in map(read_wav, files)]
        out[kind] = (float(np.mean([r[1] for r in rows])), float(np.mean([r[2] for r in rows])), max(r[2] for r in rows))
    return out


def level(x, target, rate=GAME_RATE, peak=MAX_PEAK_DB):
    """One gain sets the loudest 200 ms. Then only quiet speech is lifted, never silence, until the body fits;
    words louder than the third number of the target are lowered the same way. Last, only the
    peaks are rounded off: a curve over the whole line made it up to 2.5 dB louder than the reference (2026-12-29)."""
    top, body = target[:2]

    def to_top(y):
        return y * 10 ** ((top - loudness(y, rate)[1]) / 20)

    def lift(y, amount):
        w = np.hanning(int(0.10 * rate))
        under = np.clip(top - 10 * np.log10(np.maximum(np.convolve(y ** 2, w / w.sum(), 'same'), 1e-12)), 0, None)
        return y * 10 ** (amount * np.minimum(under, 20) * np.clip((38 - under) / 12, 0, 1) / 20)

    x = to_top(x)
    if loudness(x, rate)[2] < body:
        lo, hi = 0.0, 0.75
        for _ in range(14):
            mid = (lo + hi) / 2
            if loudness(to_top(lift(x, mid)), rate)[2] < body:
                lo = mid
            else:
                hi = mid
        x = to_top(lift(x, hi))
    elif len(target) > 2 and loudness(x, rate)[2] > target[2]:      # a line that is loud from end to end: the same the other way
        lo, hi = 0.0, 0.5
        for _ in range(14):
            mid = (lo + hi) / 2
            if loudness(to_top(lift(x, -mid)), rate)[2] > target[2]:
                lo = mid
            else:
                hi = mid
        x = to_top(lift(x, -hi))
    roof, knee = 10 ** (peak / 20), 10 ** ((peak - 4) / 20)
    for _ in range(8):                                    # rounding a peak takes a little from the loudest part: give it back
        if np.abs(x).max() <= roof:
            break
        high = np.abs(x) > knee
        x[high] = np.sign(x[high]) * (knee + (roof - knee) * np.tanh((np.abs(x[high]) - knee) / (roof - knee)))
        if abs(loudness(x, rate)[1] - top) < 0.1:
            break
        x = to_top(x)
    if len(target) > 2:                                   # loud from end to end: no quiet part is left to lower, so all of it goes down,
        over = loudness(x, rate)[2] - target[2]           # when 0.3 dB do it: the loudest part may be 1 dB off, MP3 takes 0.5 of that
        x = x * 10 ** (-(0.3 if 0 < over <= 0.5 else 0) / 20)
    return np.clip(x, -roof, roof)


# ---------------------------------------------------------------- the finished files

def check_line(name, line, root, target, language='', leader=False):
    """([problem], the measured numbers as text)."""
    accept, bad = line.get('accept', {}), []
    path = Path(root) / line['file']
    if not path.is_file():
        return ['no file %s' % line['file']], ''
    if leader:
        form, rate, limits = sound_form(path), LEADER['form'][2], LEADER
        if form != LEADER['form']:
            return ['%s, %d channel, %d Hz; the leaders of the game are %s, %d, %d' % (form + LEADER['form'])], ''
        x = decode(path, rate)
    else:
        (form, x), rate, limits = read_wav(path), GAME_RATE, UNIT
        if form != (1, 16, GAME_RATE):
            return ['%d channel, %d bit, %d Hz; the game takes 1, 16, %d' % (form + (GAME_RATE,))], ''
    heard = line.get('heard', '')
    if not bare(heard):
        bad.append('no "heard": send the finished file through speech_to_text')
    elif not same_words(heard, line['text'], language):
        bad.append('heard "%s", the line is "%s"' % (heard, line['text']))
    peak, top, body = loudness(x, rate)
    seconds, voiced = speech(x, rate)
    if voiced < limits['voiced'] and 'quiet' not in accept:
        bad.append('little real voice: %.2f, %.2f needed. Whispered, or mostly voiceless sounds. Listen to it' % (voiced, limits['voiced']))
    if seconds > limits['seconds'] and 'length' not in accept:
        bad.append('%.2f s; 99 of 100 lines of the game are under %.1f' % (seconds, limits['seconds']))
    if peak > MAX_PEAK_DB:
        bad.append('peak %.1f dB, at most %.0f' % (peak, MAX_PEAK_DB))
    if target and abs(top - target[0]) > TOP_TOLERANCE_DB:
        bad.append('loudest part %+.1f dB against the reference' % (top - target[0]))
    if target and not target[1] - BODY_TOLERANCE_DB <= body <= max(target[1] + BODY_TOLERANCE_DB, target[2]):
        bad.append('words %+.1f dB against the reference' % (body - target[1]))
    edge = int(0.005 * rate)
    if max(np.abs(x[:edge]).max(), np.abs(x[-edge:]).max()) * 32768 > EDGE:
        bad.append('a click at the start or the end')
    samples = np.round(np.clip(x, -1, 32767 / 32768) * 32768).astype(int).tolist()
    fragment = inspect_wav.leading_fragment(inspect_wav.speech_runs(samples, rate)[0])
    if fragment and 'fragment' not in accept:
        bad.append('%.2f s of sound, then %.2f s of quiet, then the line: a leftover, or a first syllable. Listen to it' % fragment)
    return bad, '%.2f s  voice %.2f  peak %.1f  loudest %.1f  words %.1f' % (seconds, voiced, peak, top, body)


def main(argv=None):
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest='do', required=True)
    c = sub.add_parser('script')
    c.add_argument('voice')
    c.add_argument('--tries', type=int, default=1)
    c.add_argument('--limit', type=int)
    c = sub.add_parser('save')
    c.add_argument('answer')
    c.add_argument('take')
    c = sub.add_parser('cut')
    for a in ('voice', 'scene', 'take', 'out'):
        c.add_argument(a)
    c = sub.add_parser('shorten')
    c.add_argument('line')
    c.add_argument('part', choices=('first', 'last', 'fit'))
    c.add_argument('out')
    c = sub.add_parser('level')
    c.add_argument('cuts')
    c.add_argument('out')
    d = sub.add_parser('check')
    d.add_argument('voice')
    d.add_argument('--root', default='.')
    for s in (c, d):
        s.add_argument('--reference', default=str(REFERENCE))
        s.add_argument('--like', default=LIKE)
    c.add_argument('--leader', action='store_true')
    a = p.parse_args(argv)

    if a.do == 'script':
        voice = load_voice(a.voice)
        bad, credits = check_script(voice, a.tries, a.limit)
        for scene, blocks in voice['scenes'].items():
            print('%s (%d credits a try)\n  %s' % (scene, len(scene_text(blocks)), scene_text(blocks)))
        print('%d credits for %d tries of every scene' % (credits, a.tries))
    elif a.do == 'save':
        for item in json.loads(Path(a.answer).read_text(encoding='utf-8')):
            try:
                data = base64.b64decode(json.loads(item['text'])['result']['resource']['blob'], validate=True)
                break
            except (ValueError, KeyError, TypeError):
                continue
        else:
            raise SystemExit('no sound in this answer')
        with open(a.take, 'xb') as f:                 # never over an older take: it was paid for
            f.write(data)
        print('%s %d bytes' % (a.take, len(data)))
        return 0
    elif a.do == 'cut':
        rows, bad = cut(load_voice(a.voice)['scenes'][a.scene], decode(a.take, CUT_RATE))
        os.makedirs(a.out, exist_ok=True)
        width = max([9] + [len(r['line']) for r in rows])
        for r in rows:
            print('%-*s %.2f s  quiet before %.2f, after %.2f  fit %.2f' % (width, r['line'], r['seconds'], r['before'], r['after'], r['fit']))
            write_wav(Path(a.out) / ('%s__%s.wav' % (r['line'], Path(a.take).stem)), r['samples'], CUT_RATE)
    elif a.do == 'shorten':
        y = decode(a.line, CUT_RATE)
        y = fit_length(y) if a.part == 'fit' else shorten(y, a.part)
        write_wav(a.out, y, CUT_RATE)
        print('%s %.2f s' % (a.out, len(y) / CUT_RATE))
        return 0
    elif a.do == 'level':
        files = sorted(Path(a.cuts).glob('*.wav'))
        if a.leader and files:
            os.makedirs(a.out, exist_ok=True)
            rate = LEADER['form'][2]
            for f in files:
                out = Path(a.out) / (f.stem + '.mp3')
                write_mp3(out, level(decode(f, rate), LEADER['target'], rate, LEADER['peak']), rate, LEADER['bitrate'])
                print('%-60s peak %.1f  loudest %.1f  words %.1f' % ((out.name,) + loudness(decode(out, rate), rate)))
            return 0
        want = targets(a.reference, a.like, {f.name.split('_')[0] for f in files})
        if not files or not want:
            raise SystemExit('no cuts in %s' % a.cuts if not files else 'no reference voice in %s' % a.reference)
        os.makedirs(a.out, exist_ok=True)
        for f in files:
            y = level(decode(f, GAME_RATE), want[f.name.split('_')[0]])
            write_wav(Path(a.out) / f.name, y, GAME_RATE)
            print('%-44s peak %.1f  loudest %.1f  words %.1f' % ((f.name,) + loudness(y, GAME_RATE)))
        return 0
    else:
        voice = load_voice(a.voice)
        leader, bad = voice.get('kind') == 'leader', []
        want = not leader and targets(a.reference, a.like, {n.split('_')[0] for n in voice['lines']})
        width = max([9] + [len(n) for n in voice['lines']])
        for name, line in voice['lines'].items():
            target = LEADER['target'] if leader else want and want[name.split('_')[0]]
            wrong, numbers = check_line(name, line, a.root, target, voice.get('language', ''), leader)
            print('%-*s %-5s %s' % (width, name, 'FAIL' if wrong else 'ok', numbers))
            for key, why in line.get('accept', {}).items():
                print('          accepted, %s: %s' % (key, why))
            bad += ['%s: %s' % (name, w) for w in wrong]
        open_points = [] if want or leader else ['loudness. No reference voice %s in %s' % (a.like, a.reference)]
        if not str(voice.get('native_speaker', '')).strip():
            open_points.append('the language. No native speaker has read and heard the lines')
        for o in open_points:
            print('NOT CHECKED: ' + o)
        if open_points and not bad:
            return 2
    for b in bad:
        print('FAIL ' + b)
    print('%d problems' % len(bad) if bad else 'ok')
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
