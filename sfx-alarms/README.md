# Alarm sounds

**8 alarms built from pings, horns, a bell and sweeps**, synthesized from scratch with
[audio-mcp](https://github.com/mshark1/audio-mcp) by an AI agent. Public domain (CC0). They are meant to get attention
across a room without being harsh, and to be repeated every 6 seconds or so until someone responds.

Every file passes the same technical checks: no clipping, true peak at or below -1 dBTP, no leading silence, a
clean (click-free) ending, and loudness matched across the set (momentary max loudness -16 LUFS, the same as
[`sfx-retro-ui`](../sfx-retro-ui/)).

| File | What it is | Length |
|---|---|---|
| `alarm_quickening_pings.wav` | Pings that speed up and climb in pitch, then two firm horn blasts: something is about to need you. | 3.73 s |
| `alarm_rise_fall_horn.wav` | One ping, then a horn that rises and falls, twice: act now. | 3.37 s |
| `alarm_bell_and_ping.wav` | Four quick strikes on a low bell answered by a high ping, twice: attention, everyone. | 3.26 s |
| `alarm_rising_sweeps.wav` | Three rising sweeps, each with a faint repeat, then three fast ones: urgent but not harsh. | 3.28 s |
| `alarm_pings_and_horn.wav` | Two quick pings answered by a low horn, then again a step higher: waiting for a response. | 3.22 s |
| `alarm_two_tone_horn.wav` | A horn rocking between two notes with a ping on every beat: continuous general alarm. | 3.22 s |
| `alarm_approaching_pulse.wav` | A low pulsing beat that speeds up under steady pings and ends in a tight burst: time is running out. | 3.19 s |
| `alarm_descending_pings.wav` | Three pings stepping down onto a deep thud, three times: something is dropping or falling out of range. | 3.15 s |

## Provenance

- The sounds were designed by an AI and built from oscillators, noise, envelopes, filters and an echo. No recordings
  or samples were used; each exact recipe is in `recipes.json`.
- The designs were first drafted in Web Audio for a cooking dashboard, and a person approved them by ear there. The
  recipes here were written separately for audio-mcp and contain no code from that project. They were then compared
  with the drafts by level and spectrum, so small differences in tone are expected.
- The parts written as notes pass `tools/similarity_check.py`. That check compares melodies only. The rocking
  two-note horn, the rising and falling horn and the bell are long-standing generic warning signals, not copies of a
  particular device.

**If a sound here reminds you of a specific existing sound, please open an issue.**

## Rebuild

```bash
python sfx-alarms/make_recipes.py && python tools/build.py sfx-alarms
python tools/review.py sfx-alarms            # loudness consistency survey + one-line description of each sound
python tools/similarity_check.py sfx-alarms  # melodic resemblance check
```
