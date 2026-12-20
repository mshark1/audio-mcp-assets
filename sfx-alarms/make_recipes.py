"""Generate recipes.json for the alarm sounds pack.

Design rule (see CONTRIBUTING.md): describe each sound by what it does, never by what it imitates. Melodic parts use
"sequence" layers with note names so tools/similarity_check.py can read them.

audio-mcp envelopes are straight lines, so a natural exponential ring is built from several copies of the same
tone with different decay lengths (see ring()). The echo is the dry sound mixed back in, quieter and duller. Run:
    python sfx-alarms/make_recipes.py && python tools/build.py sfx-alarms
"""

import json
import math
from pathlib import Path

SR = 48000
ECHO_S, ECHO_DB, ECHO_LOWPASS = 0.19, (-7, -17, -27), 2600
# Weights of straight-line decays, by length in time constants, that add up to roughly exp(-t).
RING = ((0.8, 0.24), (1.8, 0.39), (3.5, 0.28), (6.5, 0.09))


def db(x):
    return round(20 * math.log10(x), 2)


def ring(level, tau, duration, attack=0.003, **tone):
    """A struck tone that dies away with time constant `tau`."""
    return [{**tone, **({} if "sequence" in tone else {"duration": duration}), "gain_db": db(level * w),
             "envelope": {"attack": attack, "decay": round(min(k * tau, duration - attack), 4), "sustain": 0.0, "release": 0.0}}
            for k, w in RING]


def ping(at, hz, tau=0.031, level=0.26, duration=0.3):
    return ring(level, tau, duration, wave="sine", freq=hz, start=round(at, 4))


def ping_notes(at, notes, tau=0.031, level=0.26):
    return ring(level, tau, min(d for n, d in notes if n != "rest"), wave="sine", sequence=notes, start=at)


def horn(at, level=0.14, lowpass=2600, attack=0.04, release=0.12, phase=0.0, detune=(-6, 6), **tone):
    """A held horn: two slightly detuned saws with the lowest part thinned out, so small speakers can play it."""
    def shift(hz, cents):
        return round(hz * 2 ** (cents / 1200), 3)

    layers = []
    for cents in detune:
        pitch = {k: shift(v, cents) if k in ("freq", "freq_end") else v for k, v in tone.items()}
        layers.append({"wave": "saw", "start": round(at, 4), **pitch, "gain_db": db(level), "lowpass": lowpass,
                       "highpass": 420, "phase": phase, "envelope": {"attack": attack, "release": release}})
    return layers


def horn_notes(at, notes, level=0.15):
    """Held horn over named notes. A slight vibrato stands in for the detuned pair, which note names cannot express."""
    return [{"wave": "saw", "start": at, "sequence": notes, "gain_db": db(level * 1.4), "lowpass": 2600, "highpass": 420,
             "vibrato": {"rate_hz": 5, "depth_cents": 6}, "envelope": {"attack": 0.04, "release": 0.12}}]


def bending_horn(at, f0, f1, glide, duration, lowpass, level=0.135):
    """A horn that glides from f0 to f1 in `glide` seconds, then holds. The two parts cross-fade in phase."""
    x = 0.01
    ratio = f1 / f0
    end = f0 * ratio ** ((glide + x) / glide)
    layers = []
    for cents in (-6, 6):
        c = 2 ** (cents / 1200)
        cycles = f0 * c * glide / math.log(ratio) * (ratio - 1)
        layers += horn(at, level, lowpass, 0.04, x, 0.0, (cents,), freq=f0, freq_end=end, duration=glide + x)
        layers += horn(at + glide, level, lowpass, x, 0.12, round(cycles % 1 * 360, 2), (cents,), freq=f1,
                       duration=round(duration - glide, 4))
    return layers


def bell(at, hz=620, level=0.16):
    return [layer for ratio, part, tau in ((1, 1, 0.122), (2, 0.5, 0.09), (2.76, 0.4, 0.062), (5.4, 0.12, 0.028))
            for layer in ring(level * part, tau, round(tau * 7, 3), 0.002, wave="sine", freq=round(hz * ratio, 2), start=round(at, 4))]


def rising(at, level, duration):
    return [{"wave": "sine", "freq": 800, "freq_end": 1700, "start": round(at, 4), "duration": duration,
             "gain_db": db(level), "envelope": {"attack": 0.02, "release": 0.06}}]


def thud(at):
    return (ring(0.34, 0.05, 0.4, 0.004, wave="sine", freq=120, freq_end=40, start=at)
            + ring(0.14, 0.05, 0.35, 0.004, wave="saw", freq=240, freq_end=80, start=at, lowpass=900))


def beat(at, level):
    """One soft low-mid noise pulse."""
    return [{"wave": "noise", "start": round(at, 4), "duration": 0.08, "highpass": 270, "lowpass": 650,
             "gain_db": db(level), "envelope": {"attack": 0.008, "decay": 0.05, "sustain": 0.0, "release": 0.0}}]


def quickening_pings():
    layers, t, gap, hz = [], 0.0, 0.5, 1050.0
    while t < 1.75:
        layers += ping(t, round(hz, 2))
        t, gap, hz = t + gap, max(0.12, gap * 0.78), min(1600, hz * 1.05)
    return layers + horn(t + 0.08, freq=196, duration=0.45) + horn(t + 0.65, freq=196, duration=0.75)


def approaching_pulse():
    layers, t, gap = [], 0.0, 0.2
    while t < 2:
        layers += beat(t, 1.35 + 0.75 * t)
        t, gap = t + gap, max(0.08, gap * 0.94)
    for at in (0, 0.6, 1.1, 1.5, 1.8):
        layers += ping(at, 1250, 0.036, 0.24)
    for i in range(5):
        layers += ping(2.05 + 0.12 * i, 1568, 0.02, 0.28)
    return layers


SOUNDS = {
    "alarm_quickening_pings": (
        "Pings that speed up and climb in pitch, then two firm horn blasts: something is about to need you.",
        quickening_pings()),
    "alarm_rise_fall_horn": (
        "One ping, then a horn that rises and falls, twice: act now.",
        ping(0, 1320, 0.064) + [layer for at in (0.5, 1.75) for layer in
                                bending_horn(at, 190, 430, 0.3, 0.6, 3000) + bending_horn(at + 0.6, 430, 210, 0.4, 0.45, 2400)]),
    "alarm_bell_and_ping": (
        "Four quick strikes on a low bell answered by a high ping, twice: attention, everyone.",
        [layer for at in (0, 1.5) for layer in
         [x for d in (0, 0.2, 0.4, 0.6) for x in bell(at + d)] + ping(at + 0.95, 1480, 0.066, 0.2, 0.5)]),
    "alarm_rising_sweeps": (
        "Three rising sweeps, each with a faint repeat, then three fast ones: urgent but not harsh.",
        [layer for at in (0, 0.7, 1.4) for layer in rising(at, 0.28, 0.3) + rising(at + 0.36, 0.07, 0.3)]
        + [layer for at in (2.1, 2.32, 2.54) for layer in rising(at, 0.28, 0.17)]),
    "alarm_pings_and_horn": (
        "Two quick pings answered by a low horn, then again a step higher: waiting for a response.",
        ping_notes(0, [["D6", 0.22], ["D6", 0.3], ["rest", 0.93], ["E6", 0.22], ["E6", 0.3]], 0.038)
        + horn_notes(0.55, [["E3", 0.65], ["rest", 0.8], ["F#3", 0.65]])),
    "alarm_two_tone_horn": (
        "A horn rocking between two notes with a ping on every beat: continuous general alarm.",
        horn_notes(0, [[n, d] for _ in range(3) for n, d in (("A3", 0.4), ("rest", 0.05), ("D4", 0.4), ("rest", 0.05))], 0.125)
        + ping_notes(0, [["E6", 0.45]] * 6, 0.034, 0.16)),
    "alarm_approaching_pulse": (
        "A low pulsing beat that speeds up under steady pings and ends in a tight burst: time is running out.",
        approaching_pulse()),
    "alarm_descending_pings": (
        "Three pings stepping down onto a deep thud, three times: something is dropping or falling out of range.",
        [layer for at in (0, 0.95, 1.9) for layer in
         ping_notes(at, [["A6", 0.15], ["F6", 0.15], ["C#6", 0.15]]) + thud(at + 0.45)]),
}

CHECKS = [
    {"tool": "audio_analyze", "field": "levels.clipped_samples", "expect": 0},
    {"tool": "audio_analyze", "field": "levels.true_peak_dbtp", "max": -1.0},
    {"tool": "audio_analyze", "field": "levels.lufs_momentary_max", "expect": -16, "tol": 0.1},
    {"tool": "audio_analyze", "field": "silence.leading_s", "max": 0.005},
    {"tool": "audio_analyze", "field": "edges.end_amplitude", "max": 0.01},
]


def main():
    assets = []
    for name, (desc, layers) in SOUNDS.items():
        # Seed from the name so every rebuild is identical (Python's hash() is randomized per run).
        spec = {"sample_rate": SR, "seed": sum(map(ord, name)), "layers": layers}
        dry, echo = "{tmp}/" + name + "_dry.wav", "{tmp}/" + name + "_echo.wav"
        finish = [{"op": "mix", "path": echo, "at": round(ECHO_S * (i + 1), 2), "gain_db": g} for i, g in enumerate(ECHO_DB)]
        finish += [
            {"op": "trim_silence", "threshold_db": -60, "pad_ms": 0},
            {"op": "fade_out", "seconds": 0.05},
            {"op": "normalize_lufs", "lufs": -16, "measure": "momentary_max", "ceiling_db": -1.0},
        ]
        assets.append({
            "file": f"{name}.wav",
            "description": desc,
            "steps": [
                {"tool": "audio_synthesize", "args": {"spec": spec, "output": dry, "overwrite": True}},
                {"tool": "audio_process", "args": {"path": dry, "operations": [{"op": "lowpass", "hz": ECHO_LOWPASS}], "output": echo, "overwrite": True}},
                {"tool": "audio_process", "args": {"path": dry, "operations": finish, "output": "{out}", "overwrite": True}},
            ],
            "checks": CHECKS,
        })
    recipes = {
        "pack": {"name": "audio-mcp alarm sounds", "version": "0.1.0-draft",
                 "description": "Attention-getting alarms built from pings, horns, bells and sweeps, synthesized from scratch with audio-mcp.",
                 "made_with": "https://github.com/mshark1/audio-mcp"},
        "assets": assets,
    }
    Path(__file__).with_name("recipes.json").write_text(json.dumps(recipes, indent=1) + "\n", encoding="utf-8")
    print(f"{len(assets)} recipes written")


if __name__ == "__main__":
    main()
