"""Ship voices: a soldier's order lines with the game's ship-move sound behind them (what the owner did in Audacity).

    python .claude/skills/aoe3de-soundsets/scripts/mix_ship_voice.py OUT_DIR PREFIX voice1.wav [voice2.wav ...]
    -> OUT_DIR/PREFIX_1.wav ...   PCM 16-bit mono 44100 Hz, as the mod's earlier ship voices

The ship sound is not read from the game: vanilla WAVs are locked in Sound.bar. It is recovered from the owner's own
mixes in this mod, which all start the same two ship sounds at 0.0 s under different voices: per time and frequency the
value most of them agree on is the ship. Lines alternate between the two. Needs ffmpeg on PATH and numpy.
Audit: 2026-12-24, searched aoe3de-soundsets, bar-extract and scripts/: no mixing tool existed.
"""
import argparse
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[4]
RATE, WIN, HOP = 44100, 1024, 256
MIXES = (                                                       # each group shares one ship sound, sample-aligned
    ('aussie/Blackjack_Ship_Move01', 'aussie/Blackjack_Ship_Move02', 'aussie/Blackjack_Ship_Move03',
     'zp_misc/Cyprus_ship_Acknowledge01', 'zp_misc/Irish_ship_Acknowledge02'),
    ('zp_misc/Berber_ship_Acknowledge02', 'zp_misc/Cyprus_ship_Acknowledge02', 'zp_misc/Cyprus_ship_Acknowledge03',
     'zp_misc/Irish_ship_Acknowledge01', 'zp_misc/greekShipMove2'),
)
VOICE_AT = 0.10                                                 # seconds of ship before the voice, as in the owner's mixes
PEAK = 0.89                                                     # -1 dBFS


def load(path):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', str(path), '-ac', '1', '-ar', str(RATE), '-f', 's16le', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, '<i2') / 32768


def save(path, x):
    with wave.open(str(path), 'wb') as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes())


def common(tracks):
    """The part at least three aligned tracks share."""
    n = min(map(len, tracks))
    win = np.hanning(WIN + 1)[:-1]

    def spectrum(x):
        x = np.pad(x[:n], (WIN, WIN))
        return np.array([np.fft.rfft(win * x[i:i + WIN]) for i in range(0, len(x) - WIN, HOP)])
    z = np.array([spectrum(x) for x in tracks])
    gap = np.sort(np.abs(z[:, None] - z[None]), axis=1)         # each track's distance to the others, itself first
    best = np.take_along_axis(z, (gap[:, 1] + gap[:, 2]).argmin(0)[None], 0)[0]
    y = np.zeros(HOP * len(best) + WIN)
    weight = y.copy()
    for i, frame in enumerate(best):
        y[i * HOP:i * HOP + WIN] += win * np.fft.irfft(frame, WIN)
        weight[i * HOP:i * HOP + WIN] += win ** 2
    return (y / np.maximum(weight, 1e-3))[WIN:WIN + n]


def mix(voice, ship, ship_db=0.0):
    at = int(VOICE_AT * RATE)
    out = np.zeros(max(len(ship), at + len(voice) + RATE // 10))
    out[:len(ship)] = ship * 10 ** (ship_db / 20)
    out[at:at + len(voice)] += voice
    out[-(RATE // 50):] *= np.linspace(1, 0, RATE // 50)
    return out * min(1, PEAK / np.abs(out).max())


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('out_dir', type=Path)
    p.add_argument('prefix')
    p.add_argument('voices', nargs='+', type=Path)
    p.add_argument('--ship-db', type=float, default=0.0, help='ship louder (+) or quieter (-) than in the earlier mixes')
    a = p.parse_args(argv)
    ships = [common([load(ROOT / 'sound' / (m + '.wav')) for m in group]) for group in MIXES]
    for i, v in enumerate(a.voices, 1):
        x = mix(load(v), ships[i % 2], a.ship_db)
        save(a.out_dir / ('%s_%d.wav' % (a.prefix, i)), x)
        print('%s_%d.wav  %.2f s  peak %.1f dB' % (a.prefix, i, len(x) / RATE, 20 * np.log10(np.abs(x).max())))
    return 0


if __name__ == '__main__':
    sys.exit(main())
