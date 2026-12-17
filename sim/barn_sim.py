"""Virtual first study: can monitor.py's features tell observed pecking from feeder operation and
plain barn background across days?

Synthetic barn audio (fans, a feeder motor and chain, pecking clicks, chick calls) is written as
WAV clips by a stand-in for arecord and logged by the unchanged record.take_one, one session per
day. evaluate.py's own cross_validate (leave one session out) then scores the labelled clips.

    python sim/barn_sim.py              # about a minute

The sounds are crude models, not barn recordings; the point is to see which day-to-day changes
the three features can and cannot survive. See sim/README.md.
"""
import argparse
import json
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import evaluate  # noqa: E402
import record  # noqa: E402

RATE, SECONDS = 16000, 10
CLASSES = ("background", "feeder_running", "pecking_observed")


def synth(rng, label, fan_speed, gain):
    """One clip as float samples in [-1, 1]."""
    n = RATE * SECONDS
    t = np.arange(n) / RATE
    # Fans: broadband rush that grows with speed, plus blade-pass tones.
    rush = np.cumsum(rng.normal(0, 1, n))               # brown-ish noise
    rush -= np.convolve(rush, np.ones(400) / 400, "same")
    rush = rush / rush.std() * 0.02 * fan_speed ** 1.5
    blade = sum(0.01 * fan_speed / k * np.sin(2 * np.pi * 25 * fan_speed * k * t + rng.uniform(0, 6)) for k in (1, 2, 3))
    x = rush + blade + rng.normal(0, 0.003, n)
    # Chick calls: short 3 kHz chirps at random times.
    for start in rng.integers(0, n - 2000, rng.poisson(15)):
        seg = np.arange(1600)
        x[start:start + 1600] += 0.03 * np.sin(2 * np.pi * (2800 + 0.4 * seg) * seg / RATE) * np.hanning(1600)
    if label == "feeder_running":                        # auger motor whine and chain rattle
        x += 0.02 * np.sin(2 * np.pi * 310 * t) + 0.01 * np.sin(2 * np.pi * 620 * t)
        rattle = rng.normal(0, 0.015, n) * (np.sin(2 * np.pi * 3 * t) > 0.6)
        x += rattle
    if label == "pecking_observed":                      # hard beak taps on the feeder pan
        for start in rng.integers(0, n - 64, rng.poisson(12 * SECONDS)):
            click = rng.normal(0, 1, 48) * np.exp(-np.arange(48) / 8)
            x[start:start + 48] += rng.uniform(0.05, 0.25) * click
    return np.clip(x * gain, -1, 32767 / 32768)


def fake_recorder(rng, label, fan_speed, gain):
    def recorder(path, device, seconds, rate):
        samples = synth(rng, label, fan_speed, gain)
        with wave.open(str(path), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes((samples * 32768).astype("<i2").tobytes())
    return recorder


def collect(setting, days=6, clips=8, seed=1):
    """Record `clips` of each class on each simulated day through record.take_one, plus one
    unscored background reference clip at the start of each day."""
    import argparse as ap
    import datetime as dt
    rng = np.random.default_rng(seed)
    rows, reference = [], {}
    with tempfile.TemporaryDirectory() as folder:
        args = ap.Namespace(out=Path(folder), site="farm1-barn1", device="sim", seconds=SECONDS, rate=RATE)
        for day in range(days):
            fan = setting["fan_by_day"][day % len(setting["fan_by_day"])]
            gain = 10 ** (rng.uniform(-setting["gain_db"], setting["gain_db"]) / 20)
            first = dt.datetime(2027, 1, 1 + day, 5, 55, tzinfo=dt.timezone.utc)
            ref = record.take_one(args, fake_recorder(rng, "background", fan, gain), now=first)
            reference[ref["group"]] = ref
            for k, label in enumerate(CLASSES * clips):
                now = dt.datetime(2027, 1, 1 + day, 6, 0, tzinfo=dt.timezone.utc) + dt.timedelta(minutes=5 * k)
                row = record.take_one(args, fake_recorder(rng, label, fan, gain), now=now)
                row["label"] = label
                row["_source"] = row["file"]
                rows.append(row)
    return rows, reference


def relative_to_reference(rows, reference):
    """Candidate, not in evaluate.py: each clip's features relative to that day's reference clip
    (log energy ratio and zero-crossing difference), so the day's fan speed and mic gain cancel."""
    out = []
    for row in rows:
        ref = reference[row["group"]]
        out.append(dict(row, rms=np.log(row["rms"] / ref["rms"]),
                        crossings_per_second=row["crossings_per_second"] - ref["crossings_per_second"]))
    return out


def score(rows):
    _, x, y, groups, durations = evaluate.prepare(rows)
    predicted = evaluate.cross_validate(x, y, groups)
    m = evaluate.metrics(list(y), list(predicted), durations)
    return {"recall": m["recall"], "false_alerts_per_hour": m["false_alerts_per_hour"]}


SETTINGS = {
    "same fan speed every day, fixed gain": {"fan_by_day": [1.0], "gain_db": 0},
    "fan speed changes between days (low/medium/high)": {"fan_by_day": [0.6, 1.0, 1.6], "gain_db": 0},
    "fan speed changes and mic gain drifts +-6 dB": {"fan_by_day": [0.6, 1.0, 1.6], "gain_db": 6},
}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--clips", type=int, default=8, help="clips per class per day")
    parser.add_argument("--output", type=Path, default=HERE / "results" / "barn_sim.json")
    args = parser.parse_args(argv)
    report = {"note": "Synthetic barn sounds; not recordings.", "settings": {}}
    for name, setting in SETTINGS.items():
        rows, reference = collect(setting, clips=args.clips)
        base, plus = score(rows), score(relative_to_reference(rows, reference))
        report["settings"][name] = {"monitor_features": base, "relative_to_daily_reference": plus}
        print(f"\n{name}")
        for tag, r in (("monitor.py features", base), ("relative to daily ref", plus)):
            rec = "  ".join(f"{c} {r['recall'][c]:.0%}" for c in CLASSES)
            print(f"  {tag:20s} recall: {rec}   false pecking alerts/h {r['false_alerts_per_hour']['pecking_observed']:.0f}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nwrote {args.output}")
    return report


if __name__ == "__main__":
    main()
