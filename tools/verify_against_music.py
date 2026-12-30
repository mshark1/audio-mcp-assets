"""Compare the pitched reference files, sample by sample, with a second synthesizer: music (pip install music).

verify_independent.py measures a property of each file, such as its strongest frequency. This script renders the same
tones with https://github.com/ttm/music, which shares no code with audio-mcp and integrates the frequency at every
sample, and compares the waveforms. It covers the scale, the melody, the chord and the whole length of the sweep.

Usage: python tools/verify_against_music.py reference-signals
"""

import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from music.core.synths.frequency_path import bandlimited_frequency_path

FADE_S = 0.02  # a tone or sweep holds its level from here to this long before its end
NOTE_S = 0.08  # a scale or melody note does so later, after its attack and decay
STEP = 2**-23  # one 24-bit step

SCALE = [(note, 0.4) for note in range(60, 73)]
MELODY = list(zip([64, 62, 60, 62, 64, 64, 64, 62, 62, 62, 64, 67, 67],
                  [0.4, 0.4, 0.4, 0.4, 0.4, 0.4, 0.8, 0.4, 0.4, 0.8, 0.4, 0.4, 0.8]))


def hz(midi):
    return 440 * 2 ** ((midi - 69) / 12)


def tone(freq, n, sr, wave="sine"):
    return bandlimited_frequency_path(np.broadcast_to(np.float64(freq), n), sample_rate=sr, waveform=wave,
                                      max_harmonics=1 if wave == "sine" else 100)


def steady(x, sr, edge_s=FADE_S):
    edge = round(edge_s * sr)
    return x[edge:-edge]


def largest_gap(x, y, sr):
    return np.abs(steady(x - y, sr)).max()


def residual_db(x, y, sr, edge_s=FADE_S):
    """What is left of x after subtracting y at its best-fitting level, in dB relative to x."""
    x, y = steady(x, sr, edge_s), steady(y, sr, edge_s)
    rest = x - (x @ y) / (y @ y) * y
    return 10 * np.log10(max(np.mean(rest**2) / np.mean(x**2), 1e-20))


def notes_match(x, sr, notes):
    """Every note is the band-limited triangle of its pitch, from its own start."""
    ends = np.cumsum([round(seconds * sr) for _, seconds in notes])
    if ends[-1] != len(x):
        return False
    parts = np.split(x, ends[:-1])
    return all(residual_db(part, tone(hz(midi), len(part), sr, "triangle"), sr, NOTE_S) < -60
               for part, (midi, _) in zip(parts, notes))


def sweep(n, sr):
    """20 Hz to 20 kHz in 10 s, half a sample late: the phase in the file is the sum of the frequencies of the samples
    before each one, which is the integral of 20 * 1000 ** (t / 10) up to half a sample earlier."""
    t = (np.arange(n) - 0.5) / sr
    return tone(20 * 1000 ** (t / 10), n, sr)


def at_level(dbfs, y):
    return 10 ** (dbfs / 20) * y


CHECKS = {
    "tone_997Hz_-20dBFS_mono.wav": lambda x, sr: [
        ("997 Hz at -20 dBFS, to two 24-bit steps",
         largest_gap(x, at_level(-20, tone(997, len(x), sr)), sr) < 2 * STEP),
    ],
    "tone_A4_440Hz_-12dBFS.wav": lambda x, sr: [
        ("440 Hz at -12 dBFS, to two 24-bit steps",
         largest_gap(x, at_level(-12, tone(440, len(x), sr)), sr) < 2 * STEP),
    ],
    "chord_Cmaj7_sines.wav": lambda x, sr: [
        ("C4 E4 G4 B4 at equal levels",
         residual_db(x, sum(tone(hz(midi), len(x), sr) for midi in (60, 64, 67, 71)), sr) < -120),
    ],
    "scale_chromatic_C4-C5_triangle.wav": lambda x, sr: [("13 notes, C4 to C5", notes_match(x, sr, SCALE))],
    "melody_mary_had_a_little_lamb.wav": lambda x, sr: [("13 notes and their lengths", notes_match(x, sr, MELODY))],
    "sweep_log_20Hz-20kHz_10s_-6dBFS.wav": lambda x, sr: [
        ("exponential from end to end, half a sample late",
         largest_gap(x, at_level(-6, sweep(len(x), sr)), sr) < 1e-5),
    ],
}


def main(pack: Path):
    failed = 0
    total = 0
    for name, check in CHECKS.items():
        x, sr = sf.read(str(pack / name), always_2d=True)
        for label, ok in check(x[:, 0], sr):
            total += 1
            failed += not ok
            print(f"{'ok  ' if ok else 'FAIL'} {name}: {label}")
    print(f"\n{total - failed}/{total} comparisons with music passed across {len(CHECKS)} files")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
