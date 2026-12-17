import csv
import os
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import targets  # noqa: E402

SPEC = targets.SPECS[targets.KIT]


def write(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as stream:
        w = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def run(rows, missing=()):
    start = datetime(2026, 5, 1, tzinfo=timezone.utc)
    column, stated, _ = SPEC["rate"]
    out = []
    for i in range(rows):
        if i in missing:
            continue
        row = {"sha256": f"h{i}", "utc_start": (start + timedelta(seconds=i * SPEC["interval_s"])).strftime("%Y-%m-%dT%H:%M:%SZ"),
               column: str(stated), "duration_s": str(SPEC["clip_s"])}
        if SPEC["clipping"]:
            row[SPEC["clipping"][0]] = "0.0"
        if SPEC["temperature"]:
            row[SPEC["temperature"][0]] = "24.5"
        out.append(row)
    return out


class TargetTests(unittest.TestCase):
    def check(self, rows, predictions=None):
        with tempfile.TemporaryDirectory() as d:
            write(Path(d, "features.csv"), rows)
            argv = [str(Path(d, "features.csv"))]
            if predictions:
                write(Path(d, "predictions.csv"), predictions)
                argv += ["--predictions", str(Path(d, "predictions.csv"))]
            return targets.main(argv)

    def test_complete_run_passes(self):
        self.assertEqual(self.check(run(100)), 0)

    def test_missing_clips_fail(self):
        self.assertEqual(self.check(run(100, missing=range(10, 20))), 1)

    def test_wrong_rate_fails(self):
        rows = run(20)
        rows[3][SPEC["rate"][0]] = str(SPEC["rate"][1] * 2)
        self.assertEqual(self.check(rows), 1)

    def test_detection_targets(self):
        label = SPEC["target_label"]
        rows = run(40)
        good = [{"held_out_group": f"day{i % 3}", "sha256": r["sha256"], "observed": label if i % 2 else "background",
                 "predicted": label if i % 2 else "background"} for i, r in enumerate(rows)]
        self.assertEqual(self.check(rows, good), 0)
        noisy = [dict(p, predicted=label) for p in good]  # every background clip becomes a false alert
        self.assertEqual(self.check(rows, noisy), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
