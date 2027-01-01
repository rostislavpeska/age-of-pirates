"""The shared ship sound is recovered from mixes with different voices, and the mix keeps voice and level."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mix_ship_voice as m  # noqa: E402


class MixShipVoice(unittest.TestCase):
    def test_common_keeps_the_ship_and_drops_the_voices(self):
        rng = np.random.default_rng(1)
        t = np.arange(m.RATE) / m.RATE
        ship = rng.normal(0, .05, m.RATE)
        tracks = [ship + .4 * np.sin(2 * np.pi * f * t) * (abs(t - .5) < .3) for f in (220, 470, 910, 1500, 2300)]
        got = m.common(tracks)
        self.assertLess(np.std(got - ship), .15 * np.std(ship))
        self.assertGreater(np.std(tracks[0] - ship), 3 * np.std(ship))

    def test_mix_starts_with_the_ship_and_never_clips(self):
        ship, voice = np.full(m.RATE, .1), np.full(m.RATE // 2, .95)
        out = m.mix(voice, ship)
        self.assertAlmostEqual(np.abs(out).max(), m.PEAK, places=6)
        self.assertLess(out[0], .1)
        self.assertEqual(len(out), m.RATE)
        self.assertEqual(out[-1], 0)

    def test_the_source_mixes_exist(self):
        for name in sum(m.MIXES, ()):
            self.assertTrue((m.ROOT / 'sound' / (name + '.wav')).is_file(), name)


if __name__ == '__main__':
    unittest.main()
