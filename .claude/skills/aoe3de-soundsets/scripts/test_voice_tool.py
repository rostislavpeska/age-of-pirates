"""The gates of voice_tool.py stop what went wrong before: whispered takes, long lines, lines cut into their neighbour,
wrong words, and a check that could not run and looked like a pass.

    python -m pytest .claude/skills/aoe3de-soundsets/scripts/test_voice_tool.py -q
"""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import voice_tool as v  # noqa: E402

CUT, GAME = v.CUT_RATE, v.GAME_RATE
VOICE = {
    'voice': 'hunter', 'language': 'ko', 'model': 'eleven_v4', 'native_speaker': 'a Korean speaker, 1 January 2027',
    'scenes': {'calm': [{'act': '[gruff, clear strong voice] 사흘을 이 범을 쫓았다…'},
                        {'line': 'Select_1', 'act': '[gruff, firm, full voice] 범도 잡았소.'},
                        {'act': '멀지 않다. 저 소나무 뒤다…'},
                        {'line': 'Move_1', 'act': '[gruff, sure of himself] 눈길은 내가 잘 아오.'},
                        {'act': '간다…'}]},
    'lines': {'Select_1': {'text': '범도 잡았소.'}, 'Move_1': {'text': '눈길은 내가 잘 아오.'}},
}


def buzz(seconds, rate, amp=0.2):
    """A voiced sound: 120 Hz with its overtones, in syllables."""
    t = np.arange(int(seconds * rate)) / rate
    tone = sum(np.sin(2 * np.pi * 120 * k * t) / k for k in range(1, 12))
    return amp * tone * (0.65 + 0.35 * np.sin(2 * np.pi * 5 * t))


def breath(seconds, rate, amp=0.2):
    """A whisper: the same length, no tone."""
    t = np.arange(int(seconds * rate)) / rate
    return amp * np.random.default_rng(1).standard_normal(len(t)) * (0.65 + 0.35 * np.sin(2 * np.pi * 5 * t))


def rest(seconds, rate):
    return np.zeros(int(seconds * rate))


class Script(unittest.TestCase):
    def problems(self, change=None, **kw):
        voice = copy.deepcopy(VOICE)
        if change:
            change(voice)
        return v.check_script(voice, **kw)[0]

    def test_a_clear_script_passes_and_is_counted(self):
        bad, credits = v.check_script(VOICE, tries=3)
        self.assertEqual(bad, [])
        self.assertEqual(credits, 3 * len(v.scene_text(VOICE['scenes']['calm'])))
        self.assertEqual(v.scene_text(VOICE['scenes']['calm']).count(v.PAUSE), 5)

    def test_the_mood_words_of_the_turned_down_takes_stop_it(self):
        for mood in ('whispers', 'hushed, sharp', 'gruff, low', 'low, quiet', 'excited, under his breath', 'gruff, breath held', 'alarmed whisper'):
            def change(d, mood=mood):
                d['scenes']['calm'][1]['act'] = '[%s] 범도 잡았소.' % mood
            self.assertEqual(len(self.problems(change)), 1, mood)
        for mood in ('gruff, clear strong voice', 'slow and sure', 'shouting, out of breath', 'hoarse, roaring'):
            def change(d, mood=mood):
                d['scenes']['calm'][1]['act'] = '[%s] 범도 잡았소.' % mood
            self.assertEqual(self.problems(change), [], mood)

    def test_a_mood_word_on_the_acting_counts_too(self):
        self.assertEqual(len(self.problems(lambda d: d['scenes']['calm'][0].update(act='[low, tired voice] 사흘이다…'))), 1)

    def test_a_long_line_a_line_at_the_end_and_wrong_words_stop_it(self):
        def long(d):
            d['scenes']['calm'][1]['act'] = d['lines']['Select_1']['text'] = '범도 잡았소. 말만 하시오.'
        self.assertIn('10 syllables', self.problems(long)[0])
        self.assertIn('first or last', self.problems(lambda d: d['scenes']['calm'].pop())[0])
        self.assertIn('the line is', self.problems(lambda d: d['lines']['Move_1'].update(text='눈길은 내가 아오.'))[0])

    def test_limit_missing_line_and_marks(self):
        self.assertIn('the limit is 10', self.problems(limit=10)[0])
        self.assertIn('in 0 scenes', self.problems(lambda d: d['lines'].update(Attack_1={'text': '가자'}))[0])
        self.assertIn('takes no <break>', self.problems(lambda d: d['scenes']['calm'][0].update(act='사흘이다. <break time="1s"/>'))[0])

    def test_an_exception_needs_a_known_name_and_a_reason(self):
        for accept in ({'length': 'ok'}, {'words': 'the speaker says it like this'}, {'loudness': 'he likes it louder'}):
            voice = copy.deepcopy(VOICE)
            voice['lines']['Select_1']['accept'] = accept
            with tempfile.TemporaryDirectory() as d:
                (Path(d) / 'v.json').write_text(json.dumps(voice), encoding='utf-8')
                with self.assertRaises(SystemExit):
                    v.load_voice(Path(d) / 'v.json')


class Cut(unittest.TestCase):
    BLOCKS = VOICE['scenes']['calm']

    def take(self, pauses):
        """Each block as long as its text; a 0.4 s pause inside the long acting block."""
        out = [rest(0.5, CUT)]
        for i, (b, pause) in enumerate(zip(self.BLOCKS, pauses)):
            n = 0.2 * v.weight(v.spoken(b['act']))
            out += [buzz(n * 0.4, CUT), rest(0.4, CUT), buzz(n * 0.6, CUT)] if i == 2 else [buzz(n, CUT)]
            out.append(rest(pause, CUT))
        return np.concatenate(out)

    def test_lines_are_found(self):
        rows, bad = v.cut(self.BLOCKS, self.take([0.9] * 5))
        self.assertEqual(bad, [])
        self.assertEqual([r['line'] for r in rows], ['Select_1', 'Move_1'])
        self.assertAlmostEqual(rows[0]['seconds'], 1.0, delta=0.06)
        self.assertAlmostEqual(rows[1]['seconds'], 1.6, delta=0.06)

    def test_a_closed_pause_is_always_reported(self):
        # 2026-10-13: 0.07 s between two sentences, and the line began inside the sentence before it.
        for k in range(4):
            pauses = [0.9] * 5
            pauses[k] = 0.07
            self.assertTrue(v.cut(self.BLOCKS, self.take(pauses))[1], k)

    def test_a_line_against_the_end_of_the_file_is_not_cut(self):
        rows, bad = v.cut(self.BLOCKS[:4], self.take([0.9, 0.9, 0.9, 0.1, 0])[:int(CUT * (0.5 + 1.8 + 1.0 + 1.8 + 0.4 + 1.6 + 2.7 + 0.1))])
        self.assertNotIn('Move_1', [r['line'] for r in rows])
        self.assertTrue(bad)


class Fit(unittest.TestCase):
    """shorten fit: every word stays, only pauses and at most a tenth of the time go."""

    @staticmethod
    def length(x):
        found, _ = v.pieces(x, join=0.05)
        return (found[-1][1] - found[0][0]) / 100, len(found)

    def two(self, a, gap, b):
        return np.concatenate([rest(0.06, CUT), v.fade(buzz(a, CUT), CUT), rest(gap, CUT), v.fade(buzz(b, CUT), CUT), rest(0.2, CUT)])

    def test_the_pause_goes_first(self):
        seconds, count = self.length(v.fit_length(self.two(0.5, 0.6, 0.9)))
        self.assertEqual(count, 2)
        self.assertAlmostEqual(seconds, 1.52, delta=0.05)                    # not faster: 0.5 + 0.12 + 0.9

    def test_then_the_speed_and_never_more_than_a_tenth(self):
        self.assertAlmostEqual(self.length(v.fit_length(self.two(0.8, 0.1, 1.0)))[0], 1.75, delta=0.04)
        self.assertAlmostEqual(self.length(v.fit_length(self.two(1.4, 0.1, 1.5)))[0], 3.0 / 1.10, delta=0.05)

    def test_a_short_line_is_left_alone(self):
        x = self.two(0.5, 0.3, 0.6)
        self.assertIs(v.fit_length(x), x)


class Finished(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.target = (-18.0, -19.0, -19.0)                        # the test tone is steadier than speech

    def line(self, x, rate=GAME, levelled=True, **more):
        v.write_wav(self.root / 'a.wav', v.level(x, self.target) if levelled else x, rate)
        return v.check_line('Select_1', dict({'text': '범도 잡았소.', 'heard': '[laughs] 범도, 잡았소!', 'file': 'a.wav'}, **more), self.root, self.target)[0]

    @staticmethod
    def pad(x, rate=GAME):
        return np.concatenate([rest(0.05, rate), v.fade(x, rate), rest(0.1, rate)])

    def test_a_clear_line_passes(self):
        self.assertEqual(self.line(self.pad(buzz(1.0, GAME))), [])

    def test_a_whisper_fails_and_a_reason_lets_it_pass(self):
        x = self.pad(breath(1.0, GAME))
        self.assertIn('little real voice', self.line(x)[0])
        self.assertEqual(self.line(x, accept={'quiet': 'a spy, the owner asked for it'}), [])

    def test_length_words_format_loudness_and_click(self):
        self.assertIn('99 of 100', self.line(self.pad(buzz(2.4, GAME)))[0])
        good = self.pad(buzz(1.0, GAME))
        self.assertIn('the line is', self.line(good, heard='범이 잡았소')[0])
        self.assertIn('no "heard"', self.line(good, heard='')[0])
        self.assertIn('44100', self.line(self.pad(buzz(1.0, CUT), CUT), rate=CUT, levelled=False)[0])
        self.assertIn('loudest part', self.line(good * 0.3, levelled=False)[0])
        self.assertTrue([b for b in self.line(buzz(1.0, GAME)[60:], levelled=True) if 'click' in b])

    def test_a_leftover_before_the_line_fails(self):
        x = np.concatenate([rest(0.04, GAME), buzz(0.1, GAME), rest(0.2, GAME), self.pad(buzz(0.8, GAME))])
        self.assertTrue([b for b in self.line(x) if 'leftover' in b])


class NotChecked(unittest.TestCase):
    """What could not be checked never looks like a pass."""

    def run_check(self, change=None, reference=True):
        with tempfile.TemporaryDirectory() as d:
            root, voice = Path(d), {'lines': {'Select_1': {'text': '범도 잡았소.', 'heard': '범도 잡았소', 'file': 'a.wav'}}, 'native_speaker': 'a speaker'}
            x = Finished.pad(buzz(1.0, GAME))
            v.write_wav(root / 'a.wav', x, GAME)
            if reference:
                v.write_wav(root / 'Koreans_Soldier_Select_1_AoE2.wav', x, GAME)
            if change:
                change(voice)
            (root / 'v.json').write_text(json.dumps(voice), encoding='utf-8')
            return v.main(['check', str(root / 'v.json'), '--root', d, '--reference', d])

    def test_exit_codes(self):
        self.assertEqual(self.run_check(), 0)
        self.assertEqual(self.run_check(reference=False), 2)
        self.assertEqual(self.run_check(lambda d: d.pop('native_speaker')), 2)
        self.assertEqual(self.run_check(lambda d: d['lines']['Select_1'].pop('heard')), 1)


class Level(unittest.TestCase):
    """The level step hits its target, also when a peak touches the ceiling (2026-12-29: such a line came out 2 dB too loud)."""

    def test_peaks_do_not_make_the_line_louder(self):
        for rate in (GAME, CUT):
            x = Finished.pad(buzz(1.5, rate), rate)
            for at in range(rate // 4, rate, rate // 4):
                x[at:at + rate // 500] *= 4                                   # four hard peaks of 2 ms
            peak, top, _ = v.loudness(v.level(x, (-12.8, -40.0), rate), rate)
            self.assertAlmostEqual(top, -12.8, delta=0.3)
            self.assertLessEqual(peak, v.MAX_PEAK_DB + 0.01)

    def test_words_that_are_too_loud_come_down_and_the_loudest_part_stays(self):
        loud, soft = buzz(0.5, CUT), buzz(0.5, CUT, 0.09)                     # 7 dB apart, no quiet word in between
        x = Finished.pad(np.concatenate([loud, soft] * 4), CUT)
        plain = v.loudness(v.level(x, (-12.8, -40.0), CUT), CUT)
        _, top, body = v.loudness(v.level(x, (-12.8, -40.0, plain[2] - 0.8), CUT), CUT)
        self.assertAlmostEqual(body, plain[2] - 0.8, delta=0.3)
        self.assertAlmostEqual(top, -12.8, delta=0.3)

    def test_a_line_without_a_quiet_part_goes_down_as_a_whole_but_only_a_little(self):
        x = Finished.pad(buzz(1.5, CUT), CUT)
        plain = v.loudness(v.level(x, (-12.8, -40.0), CUT), CUT)
        for over, down in ((0.2, 0.3), (2.0, 0.0)):
            _, top, body = v.loudness(v.level(x, (-12.8, -40.0, plain[2] - over), CUT), CUT)
            self.assertAlmostEqual(body, plain[2] - down, delta=0.05)
            self.assertAlmostEqual(top, plain[1] - down, delta=0.05)


class Leader(unittest.TestCase):
    """The chat lines of a computer leader: whole sentences, MP3, held against the leaders of the game."""
    TEXT = 'I shot fifty arrows this morning. Forty-nine hit. The last one is for you.'

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def voice(self, **line):
        return {'voice': 'king', 'kind': 'leader', 'language': 'en', 'model': 'eleven_v4', 'native_speaker': 'an English speaker, 1 January 2027',
                'scenes': {'hall': [{'act': '[warm, full voice] Come in, come in.'}, {'line': 'ToEnemyIntro', 'act': '[proud, full voice] ' + self.TEXT},
                                    {'act': 'Sit down.'}]},
                'lines': {'ToEnemyIntro': dict({'text': self.TEXT, 'heard': self.TEXT, 'file': 'out/ToEnemyIntro__1.mp3'}, **line)}}

    def make(self, gain=1.0):
        """Three sentences with pauses, through the level step as the tool runs it."""
        parts = [rest(0.1, CUT)]
        for seconds in (1.6, 0.9, 1.4):
            parts += [v.fade(buzz(seconds, CUT, 0.05), CUT), rest(0.4, CUT)]
        x = np.concatenate(parts)
        for at in range(CUT // 2, len(x) - CUT, CUT // 5):
            x[at:at + CUT // 500] *= 6                                     # hard peaks: the MP3 must stay under the ceiling too
        (self.root / 'cuts').mkdir()
        v.write_wav(self.root / 'cuts' / 'ToEnemyIntro__1.wav', x, CUT)
        self.assertEqual(v.main(['level', str(self.root / 'cuts'), str(self.root / 'out'), '--leader']), 0)
        if gain != 1.0:
            f = self.root / 'out' / 'ToEnemyIntro__1.mp3'
            v.write_mp3(f, v.decode(f, CUT) * gain, CUT, v.LEADER['bitrate'])

    def result(self, voice):
        (self.root / 'v.json').write_text(json.dumps(voice), encoding='utf-8')
        return v.main(['check', str(self.root / 'v.json'), '--root', str(self.root), '--reference', str(self.root)])

    def wrong(self, voice):
        return v.check_line('ToEnemyIntro', voice['lines']['ToEnemyIntro'], self.root, (-12.8, -14.0, -11.0), 'en', True)[0]     # a tone is steadier than speech

    def test_the_script_counts_words_not_syllables(self):
        self.assertEqual(v.check_script(self.voice())[0], [])
        long = ' '.join(['again'] * 25) + '.'
        voice = self.voice(text=long)
        voice['scenes']['hall'][1]['act'] = long
        self.assertIn('25 words', v.check_script(voice)[0][0])

    def test_level_writes_the_format_and_the_loudness_of_the_game(self):
        self.make()
        f = self.root / 'out' / 'ToEnemyIntro__1.mp3'
        self.assertEqual(v.sound_form(f), ('mp3', 1, 44100))
        peak, top, _ = v.loudness(v.decode(f, CUT), CUT)
        self.assertAlmostEqual(top, v.LEADER['target'][0], delta=0.5)
        self.assertLess(peak, v.MAX_PEAK_DB)
        self.assertEqual(self.wrong(self.voice()), [])

    def test_a_loud_line_wrong_words_and_a_wav_with_another_name_fail(self):
        self.make(gain=0.5)
        self.assertIn('loudest part', self.wrong(self.voice())[0])
        self.assertIn('the line is', self.wrong(self.voice(heard=self.TEXT.replace('last', 'next')))[0])
        v.write_wav(self.root / 'out' / 'x.wav', buzz(3.0, CUT), CUT)
        (self.root / 'out' / 'x.wav').replace(self.root / 'out' / 'ToEnemyIntro__1.mp3')
        self.assertIn('pcm_s16le', self.wrong(self.voice())[0])

    def test_loudness_needs_no_reference_folder_and_a_missing_reader_is_no_pass(self):
        self.make()
        voice = self.voice()
        voice['native_speaker'] = ''
        keep, v.LEADER['target'] = v.LEADER['target'], (-12.8, -14.0, -11.0)
        try:
            self.assertEqual(self.result(self.voice()), 0)
            self.assertEqual(self.result(voice), 2)
            self.assertEqual(self.result(self.voice(heard='')), 1)
        finally:
            v.LEADER['target'] = keep

    def test_english_numbers_in_digits_are_the_same_words(self):
        heard = 'I shot 50 arrows this morning. 49 hit. The last one is for you.'
        self.assertTrue(v.same_words(heard, self.TEXT, 'en'))
        self.assertFalse(v.same_words(heard.replace('49', '48'), self.TEXT, 'en'))
        self.assertFalse(v.same_words(heard, self.TEXT, 'ko'))
        self.assertEqual([v.in_letters(n) for n in (0, 19, 20, 49, 100, 215)],
                         ['zero', 'nineteen', 'twenty', 'forty nine', 'one hundred', 'two hundred fifteen'])

    def test_one_korean_word_does_not_shrink_an_english_line(self):
        latin, mixed = 'My town is dwijuk-bakjuk! All upside down!', 'My town is 뒤죽박죽! All upside down!'
        self.assertGreater(v.weight(mixed), 0.7 * v.weight(latin))           # was 4: the cutter took the next line with it
        self.assertEqual(v.weight('돌격하라!'), 4)

    def test_an_unknown_kind_stops(self):
        (self.root / 'v.json').write_text(json.dumps(dict(self.voice(), kind='king')), encoding='utf-8')
        with self.assertRaises(SystemExit):
            v.load_voice(self.root / 'v.json')


class RealVoices(unittest.TestCase):
    """The Korean soldier in sound/korean: right format and length, a clear voice in eight of nine lines."""

    def test_the_reference_voice(self):
        files = sorted(v.REFERENCE.glob('Koreans_Soldier_*_AoE2.wav'))
        self.assertEqual(len(files), 9)
        flagged = []
        want = v.targets(v.REFERENCE, v.LIKE, ('Select', 'Move', 'Attack'))
        for f in files:
            form, x = v.read_wav(f)
            seconds, voiced = v.speech(x, form[2])
            self.assertEqual(form, (1, 16, GAME), f.name)
            flagged += [f.name] if voiced < v.MIN_VOICED else []
            self.assertLess(seconds, v.MAX_SECONDS, f.name)
            words = v.loudness(x, GAME)[2]                                   # Move 3 is 5.5 dB over the mean: the ceiling is the loudest line
            self.assertLessEqual(words, max(want[f.name.split('_')[2]][1:]), f.name)
        self.assertEqual(flagged, ['Koreans_Soldier_Move_3_AoE2.wav'])       # 0.38: the limit is a flag to listen, not a proof
        self.assertEqual(set(want), {'Select', 'Move', 'Attack'})


if __name__ == '__main__':
    unittest.main()
