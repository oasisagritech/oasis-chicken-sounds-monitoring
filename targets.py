"""Pass/fail check of a recording run and, if you give it, a labelled evaluation.

    python3 targets.py features.csv
    python3 targets.py features.csv --predictions predictions.csv

features.csv is the capture log. When it has no utc_start column, field_log.csv in the same
folder supplies the times (matched by sha256). predictions.csv is the per-clip output of
evaluate.py. Exit code 0 means every check that could run passed; a check whose column is
missing prints SKIP and does not count as a pass for a study report.

The limits are written below and on the product page. They are targets for a first study,
not results: no barn or pond has been run against them yet.
"""
from __future__ import annotations

import argparse
import csv
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

KIT = "poultry"
SPECS = {
    "poultry": {
        "interval_s": 300, "clip_s": 30,
        "rate": ("sample_rate", 48000, 0.0),        # column, stated value, allowed relative error
        "target_label": "pecking_observed",
        "clipping": ("clipped_fraction", 0.001, 0.01),  # a clip is clipped above 0.001; at most 1 % such clips
        "temperature": None,
    },
    "fish": {
        "interval_s": 600, "clip_s": 30,
        "rate": ("frame_rate", 15, 0.05),
        "target_label": "feeding_observed",
        "clipping": None,
        "temperature": ("water_temp_c", 5.0, 40.0, 0.99),  # column, low, high, share of valid readings
    },
}
EARLIEST = datetime(2026, 1, 1, tzinfo=timezone.utc)
MIN_ON_SCHEDULE = 0.95
MIN_GROUPS = 3
MIN_RECALL = 0.80
MAX_FALSE_ALERTS_PER_HOUR = 1.0


def read_csv(path):
    with open(path, newline="", encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def load(features_path):
    rows = read_csv(features_path)
    log_path = Path(features_path).with_name("field_log.csv")
    if rows and "utc_start" not in rows[0] and log_path.exists():
        log = {r["sha256"]: r for r in read_csv(log_path)}
        rows = [{**log.get(r["sha256"], {}), **r} for r in rows]
    return rows


def number(value):
    try:
        x = float(value)
    except (TypeError, ValueError):
        return None
    return x if math.isfinite(x) else None


def utc(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def recording_checks(rows, spec):
    results = []
    times = [r.get("utc_start") for r in rows]
    if not rows or None in times or "" in times:
        results.append(("SKIP", "clips on schedule", "no utc_start column", f">= {MIN_ON_SCHEDULE:.0%}"))
        results.append(("SKIP", "clock", "no utc_start column", "all after 2026-01-01, in order"))
    else:
        t = [utc(x) for x in times]
        expected = int((max(t) - min(t)).total_seconds() // spec["interval_s"]) + 1
        share = len(t) / expected
        results.append(("PASS" if share >= MIN_ON_SCHEDULE else "FAIL", "clips on schedule",
                        f"{len(t)} of {expected} ({share:.1%})", f">= {MIN_ON_SCHEDULE:.0%}"))
        bad = sum(x < EARLIEST for x in t) + sum(b <= a for a, b in zip(t, t[1:]))
        results.append(("PASS" if bad == 0 else "FAIL", "clock", f"{bad} early or out-of-order times",
                        "all after 2026-01-01, in order"))
    column, stated, tolerance = spec["rate"]
    values = [number(r.get(column)) for r in rows]
    if not rows or column not in rows[0]:
        results.append(("SKIP", column, "column absent", f"{stated} +/- {tolerance:.0%}"))
    else:
        off = sum(v is None or abs(v - stated) > tolerance * stated for v in values)
        results.append(("PASS" if off == 0 else "FAIL", column, f"{off} clips off", f"{stated} +/- {tolerance:.0%}"))
    if spec["clipping"]:
        column, level, share_max = spec["clipping"]
        if rows and column in rows[0]:
            share = sum((number(r[column]) or 0) > level for r in rows) / len(rows)
            results.append(("PASS" if share <= share_max else "FAIL", "clipped clips", f"{share:.1%}",
                            f"<= {share_max:.0%} of clips above {level}"))
        else:
            results.append(("SKIP", "clipped clips", "column absent", f"<= {share_max:.0%}"))
    if spec["temperature"]:
        column, low, high, share_min = spec["temperature"]
        if rows and column in rows[0]:
            # 85.0 is the DS18B20 power-on value and -127 a disconnected probe: both count as invalid
            valid = [v for v in (number(r[column]) for r in rows) if v is not None and low <= v <= high and v != 85.0]
            share = len(valid) / len(rows)
            results.append(("PASS" if share >= share_min else "FAIL", "water temperature readings",
                            f"{share:.1%} valid", f">= {share_min:.0%} within {low:g}-{high:g} C"))
        else:
            results.append(("SKIP", "water temperature readings", "column absent", f">= {share_min:.0%} valid"))
    return results


def detection_checks(predictions, rows, spec):
    label = spec["target_label"]
    duration = {r["sha256"]: number(r.get("duration_s")) or spec["clip_s"] for r in rows}
    groups = {p["held_out_group"] for p in predictions}
    observed = [p for p in predictions if p["observed"] == label]
    hits = sum(p["predicted"] == label for p in observed)
    false_alerts = sum(p["predicted"] == label and p["observed"] != label for p in predictions)
    hours = sum(duration.get(p["sha256"], spec["clip_s"]) for p in predictions) / 3600
    results = [("PASS" if len(groups) >= MIN_GROUPS else "FAIL", "held-out days", str(len(groups)), f">= {MIN_GROUPS}")]
    if observed:
        recall = hits / len(observed)
        results.append(("PASS" if recall >= MIN_RECALL else "FAIL", f"{label} recall",
                        f"{recall:.2f} ({hits}/{len(observed)})", f">= {MIN_RECALL:.2f}"))
    else:
        results.append(("FAIL", f"{label} recall", "no clips with this label", f">= {MIN_RECALL:.2f}"))
    rate = false_alerts / hours if hours else float("inf")
    results.append(("PASS" if rate <= MAX_FALSE_ALERTS_PER_HOUR else "FAIL", "false alerts per monitored hour",
                    f"{rate:.2f} ({false_alerts} in {hours:.2f} h)", f"<= {MAX_FALSE_ALERTS_PER_HOUR:g}"))
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("features")
    parser.add_argument("--predictions")
    args = parser.parse_args(argv)
    spec = SPECS[KIT]
    rows = load(args.features)
    results = recording_checks(rows, spec)
    if args.predictions:
        results += detection_checks(read_csv(args.predictions), rows, spec)
    for status, name, value, limit in results:
        print(f"{status:4}  {name}: {value}  (target {limit})")
    failed = sum(r[0] == "FAIL" for r in results)
    print("RESULT: " + ("FAIL" if failed else "PASS") + f" ({failed} failed)")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
