"""Compare the pitched reference files, sample by sample, with a second synthesizer: music (pip install music).

verify_independent.py measures a property of each file, such as its strongest frequency. This script renders the same
tones with https://github.com/ttm/music, which shares no code with audio-mcp and integrates the frequency at every
sample, and compares the waveforms. The scale and the melody are compared at every sample, with audio-mcp's default note
envelope and peak level, so a note's level, start and end are checked as well as its pitch. The tones, the chord and the
sweep are compared from 20 ms after the start to 20 ms before the end.

Next to each result is the measured difference, in dB, and the limit it has to stay below.

Usage: python tools/verify_against_music.py reference-signals
"""

import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from music.core.synths.frequency_path import bandlimited_frequency_path

FADE_S = 0.02  # a tone, chord or sweep holds its level from here to this long before its end
TWO_STEPS = 20 * np.log10(2 * 2**-23)  # two 24-bit steps, in dBFS

# audio-mcp's defaults for a sequence of notes, which the recipes of the scale and the melody leave unchanged
ATTACK_S, DECAY_S, SUSTAIN, RELEASE_S = 0.01, 0.05, 0.7, 0.05
PEAK_DBFS = -1

SCALE = [(note, 0.4) for note in range(60, 73)]
MELODY = list(zip([64, 62, 60, 62, 64, 64, 64, 62, 62, 62, 64, 67, 67],
                  [0.4, 0.4, 0.4, 0.4, 0.4, 0.4, 0.8, 0.4, 0.4, 0.8, 0.4, 0.4, 0.8]))


def hz(midi):
    return 440 * 2 ** ((midi - 69) / 12)


def tone(freq, n, sr, wave="sine"):
    # transition=0 keeps every harmonic below Nyquist at full level, as audio-mcp does
    return bandlimited_frequency_path(np.broadcast_to(np.float64(freq), n), sample_rate=sr, waveform=wave,
                                      transition=0, max_harmonics=1 if wave == "sine" else 300)


def steady(x, sr):
    edge = round(FADE_S * sr)
    return x[edge:-edge]


def gap_db(x, y):
    """The largest difference between two samples, in dBFS. Files of different lengths don't match at all."""
    if len(x) != len(y):
        return np.inf
    return 20 * np.log10(max(np.abs(x - y).max(), 1e-10))


def residual_db(x, y):
    """What is left of x after subtracting y at its best-fitting level, in dB relative to x."""
    rest = x - (x @ y) / (y @ y) * y
    return 10 * np.log10(max(np.mean(rest**2) / np.mean(x**2), 1e-20))


def envelope(n, sr):
    attack, decay, release = (round(seconds * sr) for seconds in (ATTACK_S, DECAY_S, RELEASE_S))
    return np.concatenate([np.linspace(0, 1, attack, endpoint=False), np.linspace(1, SUSTAIN, decay, endpoint=False),
                           np.full(n - attack - decay - release, SUSTAIN), np.linspace(SUSTAIN, 0, release)])


def sequence(notes, sr):
    """The whole file: one triangle note after another, each with its envelope, then the peak set once for all."""
    lengths = [round(seconds * sr) for _, seconds in notes]
    y = np.concatenate([envelope(n, sr) * tone(hz(midi), n, sr, "triangle") for n, (midi, _) in zip(lengths, notes)])
    return at_level(PEAK_DBFS, y / np.abs(y).max())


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
         gap_db(steady(x, sr), steady(at_level(-20, tone(997, len(x), sr)), sr)), TWO_STEPS),
    ],
    "tone_A4_440Hz_-12dBFS.wav": lambda x, sr: [
        ("440 Hz at -12 dBFS, to two 24-bit steps",
         gap_db(steady(x, sr), steady(at_level(-12, tone(440, len(x), sr)), sr)), TWO_STEPS),
    ],
    "chord_Cmaj7_sines.wav": lambda x, sr: [
        ("C4 E4 G4 B4 at equal levels",
         residual_db(steady(x, sr), steady(sum(tone(hz(midi), len(x), sr) for midi in (60, 64, 67, 71)), sr)), -120),
    ],
    "scale_chromatic_C4-C5_triangle.wav": lambda x, sr: [
        ("13 notes, C4 to C5: pitch, level, start and end", gap_db(x, sequence(SCALE, sr)), TWO_STEPS),
    ],
    "melody_mary_had_a_little_lamb.wav": lambda x, sr: [
        ("13 notes: pitch, level, start and end", gap_db(x, sequence(MELODY, sr)), TWO_STEPS),
    ],
    "sweep_log_20Hz-20kHz_10s_-6dBFS.wav": lambda x, sr: [
        ("exponential from end to end, half a sample late",
         gap_db(steady(x, sr), steady(at_level(-6, sweep(len(x), sr)), sr)), -100),
    ],
}


def main(pack: Path):
    failed = 0
    total = 0
    for name, check in CHECKS.items():
        x, sr = sf.read(str(pack / name), always_2d=True)
        for label, measured, limit in check(x[:, 0], sr):
            ok = measured < limit
            total += 1
            failed += not ok
            print(f"{'ok  ' if ok else 'FAIL'} {name}: {label} ({measured:.1f} dB, limit {limit:.1f})")
    print(f"\n{total - failed}/{total} comparisons with music passed across {len(CHECKS)} files")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
