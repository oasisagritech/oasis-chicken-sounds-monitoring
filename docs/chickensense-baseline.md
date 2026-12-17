# ChickenSense baseline

First run of this repository's pipeline on real labeled audio. First written 2026-12-01; re-run on 2026-12-17 after the benchmark code was moved onto the current `monitor.py` (which removes the DC offset before measuring) and `evaluate.py` (stricter input checks). All numbers below come from that re-run. The three-feature results are identical to the first run; the others moved by at most a few clips. The whole-recording table was re-run again the same day after a fix to how flagged windows merge into alerts (see that section).

## Data

- Source: ChickenSense, Zenodo record 8212853 (CC BY 4.0), `Dataset/labeled/`: 36 recordings of 30 s, 48 kHz mono 16-bit, 3,319 labeled events.
- Sensor: a piezo vibration sensor on a bucket feeder, not an air microphone. The numbers say how well these features separate feeder vibrations, not how a barn microphone will do.
- `fetch_chickensense.py` downloads only bytes 0-48,354,035 of the 69 GB `Dataset.zip`. SHA-256 of that byte range: `cfc7ede8125240c8c8d3b68a21fde7f0be92e5fec0e3a630c92b9458693af838` (same on 2026-12-17).
- `cut_chickensense.py` (defaults) cut one 0.1 s clip centred on every event: 1,949 `pecking` and 1,337 `background` (silence, singing and anomaly events, minus those that overlapped a peck). 3,286 clips in total.
- Groups: the 36 files come from 23 distinct 15-minute source recordings across 17 days. Default grouping holds out one source recording at a time; `--group-by day` holds out one day.

## Results: pecking vs background, one source recording held out at a time

| | predicted background | predicted pecking |
|---|---:|---:|
| observed background (1,337) | 706 | 631 |
| observed pecking (1,949) | 512 | 1,437 |

- Pecking recall 0.737 (95% group-bootstrap interval 0.61-0.84); background recall 0.528; balanced recall 0.633 (0.5 is chance).
- Precision of a pecking alert: 1,437 / 2,068 = 0.69, against 0.59 for always answering "pecking".
- False alerts: 631 in 5.5 min of clips, about 6,900 per monitored hour (interval 4,200-9,800). This rate is per hour of short, event-dense clips, every one a labeled event; it is not what a continuous monitor would see. The whole-recording scoring below measures that.
- Holding out a whole day instead gives almost the same numbers (pecking recall 0.740, 631 false alerts), so the grouping choice is not what limits the result. The same holds for the learned 15-feature model below, which could in principle exploit same-day acoustics more: balanced recall 0.857 holding out days against 0.859 holding out recordings, and 907 false alerts per hour either way at the 1,000 cap (pecks caught 75% against 74%).

## Four classes kept separate

Balanced recall 0.447 (chance 0.25). Pecking 0.657, singing 0.608, anomaly 0.404, silence 0.119. Silence is mostly called singing, and anomalies are mostly called pecking.

## Reading

Loudness, zero crossings and clipping get modestly above chance: pecks are louder and lower-pitched than background, but the overlap is large. Clipping is always zero here and adds nothing.

## Spectral-band and onset features

`monitor.py --extended` (and `cut_chickensense.py`, always) also measures the share of power in eight bands (0-250 Hz up to 16 kHz-Nyquist, in dB), the spectral centroid, and three onset measures on 5 ms frames (largest frame-to-frame rise, loudest frame over the median frame, and peak over RMS). `evaluate.py` uses the original three unless given `--features all`.

Clip benchmark, same 3,286 clips and groups:

| | original 3 features | 15 features |
|---|---:|---:|
| pecking recall | 0.737 (0.61-0.84) | 0.810 (0.75-0.87) |
| background recall | 0.528 | 0.625 |
| balanced recall | 0.633 | 0.717 |
| false alerts (of 1,337 background clips) | 631 | 501 |

## Learned classifier: logistic regression with a tuned threshold

`evaluate.py --model logistic --alert pecking` replaces distance-to-class-average with L2-regularised logistic regression (numpy only, standardised features). For each held-out recording, the alert threshold is picked from out-of-group predictions on the other recordings only (nested leave-one-group-out), so the held-out recording never influences it.

Clip benchmark, same 3,286 clips and 23 groups:

| | centroid, 3 features | centroid, 15 features | logistic, 3 features | logistic, 15 features |
|---|---:|---:|---:|---:|
| pecking recall | 0.737 | 0.810 | 0.874 | 0.912 (0.89-0.94) |
| background recall | 0.528 | 0.625 | 0.458 | 0.806 |
| balanced recall | 0.633 | 0.717 | 0.666 | 0.859 |
| false-alert clips (of 1,337) | 631 | 501 | 724 | 259 |

The learned model only pays off with the richer features: it finds which bands and onset measures matter, which a class average cannot.

## Whole recordings: a real false-alert rate

`score_recordings.py` slides a 0.1 s window every 0.05 s across all 36 files (18 minutes of audio), each time using a model trained only on clips from the other source recordings. A flagged window that touches a labeled peck is a hit. Flagged windows that touch no peck merge into runs while they overlap in time, and each run is one false alert; two flagged windows separated by an unflagged one (or by a peck) are two alerts. This assumes the annotators marked every peck in those files. Labeled pecks cover about 16% of the audio, but because a 0.1 s window counts as a peck window if it overlaps a peck by any amount, 33% of windows are peck windows.

| | false alerts per hour | per-recording median (range) | pecks caught | flagged windows that touch a peck | audio flagged |
|---|---:|---:|---:|---:|---:|
| centroid, 3 features | 4,280 | 4,680 (0-9,120) | 82% | 48% | 47% |
| centroid, 15 features | 3,277 | 2,520 (0-8,400) | 83% | 58% | 38% |
| logistic, 15 features, threshold for best balanced recall | 6,343 | 6,600 (0-11,520) | 99.7% | 53% | 59% |
| logistic, 15 features, tuned for at most 2,800 false alerts/h | 2,730 | 1,680 (0-7,800) | 94% | 70% | 33% |
| logistic, 15 features, tuned for at most 1,000/h | 907 | 600 (0-3,720) | 74% | 85% | 19% |
| logistic, 15 features, tuned for at most 300/h | 243 | 120 (0-1,200) | 45% | 92% | 10% |
| logistic, 15 features, tuned for at most 100/h | 77 | 0 (0-540) | 23% | 96% | 5% |

Thresholds for the capped rows are chosen on the other recordings' false-alert rate, then applied to the held-out one, so the achieved rates are honest out-of-sample numbers. The threshold search includes one value above every score, so any cap can be met. At a lower false-alert rate than the best centroid version (2,730 against 3,277 per hour), the learned model catches 94% of pecks instead of 83%. It can also be tuned quieter: at about 900 false alerts per hour (one every 4 seconds) it still catches three quarters of pecks. False alerts vary a lot between recordings, as the median and range column shows, and all 18 minutes come from one feeder, so a deployment needs its own calibration recordings.

Before the merge fix (first 2026-12-17 run), flagged stretches on both sides of a peck, or windows that only touched end to start, could merge into one alert depending on floating-point rounding; that undercounted false alerts by 10-26%.

## Reproduce

```
python fetch_chickensense.py chickensense
python cut_chickensense.py chickensense clips > chickensense.csv
python evaluate.py chickensense.csv --alert pecking
python evaluate.py chickensense.csv --alert pecking --features all
python evaluate.py chickensense.csv --alert pecking --features all --model logistic
python score_recordings.py chickensense chickensense.csv --features basic
python score_recordings.py chickensense chickensense.csv --model logistic --max-false-per-hour 1000
python cut_chickensense.py chickensense clips_day --group-by day > chickensense_day.csv
python score_recordings.py chickensense chickensense_day.csv --group-by day --model logistic --max-false-per-hour 1000
```
