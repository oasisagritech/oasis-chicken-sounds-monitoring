# Chicken sounds: virtual first study

Runs the README's first study on a computer before any microphone goes into a barn. Synthetic
barn audio is written as WAV clips by a stand-in for `arecord` and logged by the unchanged
`record.take_one`, one recording session per day (6 days, 8 clips of each class a day). The
unchanged `evaluate.py` then holds out one day at a time and scores its nearest-centroid
classifier on `monitor.py`'s three features.

The three classes follow the README: **background** (fans and chick calls), **feeder_running**
(auger motor whine and chain rattle, no pecking) and **pecking_observed** (sharp beak taps on the
pan). The sounds are crude models, not barn recordings. They show which day-to-day changes the
features can survive, not how well the real system will do.

    python -m pytest -q tests sim
    python sim/barn_sim.py       # about 30 seconds

## What it found (2026-12-08)

Recall per class, one day held out at a time:

| Days differ in | Background | Feeder running | Pecking | False pecking alerts per hour |
| --- | --- | --- | --- | --- |
| Nothing (same fan speed, fixed gain) | 90% | 100% | 83% | 12 |
| Fan speed (low / medium / high) | 52% | 81% | **0%** | 25 |
| Fan speed and mic gain (±6 dB) | 40% | 62% | 19% | 80 |
| Fan speed, features taken relative to a daily background clip (not in the code) | 69% | 81% | 44% | 52 |

1. **Fan speed between days defeats the three features.** Energy and zero crossings of a whole
   clip are dominated by the fans. When the held-out day runs its fans at a speed the training
   days did not, its clips sit nearer another class's average, and pecking recall fell from 83%
   to 0%. The study plan already asks for fans "at different speeds"; the simulation says this
   matters more than anything else. Record every class at every fan setting, write the fan setting
   on each clip, and report results by fan setting.
2. **A daily reference clip helps but is not enough.** Expressing each clip relative to a
   background clip recorded at the start of the same day (log energy ratio, zero-crossing
   difference) cancels gain and some of the fan change, and pecking recall recovered to about 45–60%
   in repeated runs. At the highest fan speed the fan noise still covers the taps. Separating them
   will need features that look at short events inside the clip rather than the clip as a whole;
   that is a design step for after real recordings exist.
3. **Fixed gain matters.** Letting the mic gain wander ±6 dB between days cost another 20–30
   points on two classes. Tape over the gain knob and log it, as the README says.

The pipeline itself worked: `record.take_one` wrote one row per clip with the right session,
rate and duration, and `evaluate.py` accepted them.

## Assumptions

| Item | Value |
| --- | --- |
| Clips | 10 s at 16 kHz (the field default is 30 s at 44.1 kHz; shortened for speed) |
| Fans | brown-ish rush rising with speed^1.5, blade-pass tones at 25 Hz × speed and harmonics; speeds 0.6, 1.0, 1.6 |
| Chick calls | about 15 chirps near 3 kHz per clip |
| Feeder | 310 Hz whine with harmonic, rattle bursts three times a second |
| Pecking | about 12 taps a second, each a 3 ms broadband click of random strength |
