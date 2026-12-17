import csv, os, pathlib, sys, tempfile, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(HERE)]
import oasis_export  # noqa: E402


class ExportTest(unittest.TestCase):
    def test_log_becomes_shared_format(self):
        with tempfile.TemporaryDirectory() as d:
            log, out = pathlib.Path(d, "log.csv"), pathlib.Path(d, "export.csv")
            log.write_text("utc,value\n2026-01-01T12:00:00+02:00,5\n", encoding="utf-8")
            oasis_export.main([str(log), "--out", str(out), "--site", "s", "--entity", "e", "--batch", "b", "--origin", "simulated"])
            row = next(csv.DictReader(out.open(encoding="utf-8")))
            self.assertEqual(list(row)[:10], oasis_export.ENVELOPE)
            self.assertEqual((row["timestamp_utc"], row["value"]), ("2026-01-01T10:00:00Z", "5"))

    def test_time_without_zone_is_refused(self):
        with self.assertRaises(SystemExit):
            oasis_export.to_utc("2026-01-01T12:00:00")


if __name__ == "__main__":
    unittest.main()
