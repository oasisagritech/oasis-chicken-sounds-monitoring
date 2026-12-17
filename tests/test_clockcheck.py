import os
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import clockcheck  # noqa: E402

NOW = datetime(2026, 5, 1, 6, 0, tzinfo=timezone.utc)


def fake_rtc(folder, seconds):
    (Path(folder) / "rtc0").mkdir()
    (Path(folder) / "rtc0" / "since_epoch").write_text(f"{int(seconds)}\n")


class ClockTests(unittest.TestCase):
    def test_clock_in_the_past_stops_recording(self):
        self.assertIsNone(clockcheck.problem(NOW))
        self.assertIn("Not recording", clockcheck.problem(datetime(1970, 1, 1, tzinfo=timezone.utc)))

    def test_good_rtc_gives_no_warning(self):
        with tempfile.TemporaryDirectory() as d:
            fake_rtc(d, NOW.timestamp() + 3)
            self.assertEqual(clockcheck.warnings(NOW, root=d), [])

    def test_flat_battery_and_drift_are_reported(self):
        with tempfile.TemporaryDirectory() as d:
            fake_rtc(d, 0)
            self.assertIn("battery", clockcheck.warnings(NOW, root=d)[0])
        with tempfile.TemporaryDirectory() as d:
            fake_rtc(d, NOW.timestamp() - 600)
            self.assertIn("differ by 600 s", clockcheck.warnings(NOW, root=d)[0])

    def test_missing_rtc_is_reported(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertIn("no real-time clock", clockcheck.warnings(NOW, root=d, synced_flag=Path(d, "x"))[0])


if __name__ == "__main__":
    unittest.main(verbosity=2)
