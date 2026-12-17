"""Turn this kit's log into the shared Oasis export format read by oasis-discovery.

    python oasis_export.py LOG --out export.csv --site farm1 --entity plot3 --batch 2026-01 --origin measured

LOG may be CSV, JSON lines, or SQLite (add --table NAME). The log is only read.
Times must carry a time zone or be Unix seconds; otherwise give --utc-offset, e.g. +02:00.
"""
import argparse
import csv
import json
import sqlite3
from datetime import datetime, timedelta, timezone

KIT = {"slug": "chicken", "version": "0.1.0", "doi": "10.5281/zenodo.24847301"}
ENVELOPE = ["site_id", "entity_id", "batch_id", "timestamp_utc", "kit_slug", "kit_version",
            "kit_doi", "quality_flag", "operator_id", "data_origin"]
TIME_NAMES = ["timestamp_utc", "utc", "timestamp", "time_utc", "ts", "time", "recorded_at"]


def read_log(path, table=None):
    if table:
        with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as db:
            db.row_factory = sqlite3.Row
            if table not in [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view')")]:
                raise SystemExit(f"No table called {table} in {path}")
            return [dict(r) for r in db.execute(f'SELECT * FROM "{table}"')]
    with open(path, newline="", encoding="utf-8-sig") as f:
        if str(path).lower().endswith((".jsonl", ".ndjson", ".log", ".json")):
            return [json.loads(line) for line in f if line.strip()]
        return list(csv.DictReader(f))


def to_utc(value, offset=None):
    try:
        t = datetime.fromtimestamp(float(value), timezone.utc)
    except (TypeError, ValueError):
        t = datetime.fromisoformat(str(value).strip().replace("Z", "+00:00"))
        if t.tzinfo is None:
            if not offset:
                raise SystemExit(f"Time {value!r} has no time zone: add --utc-offset, e.g. +02:00")
            sign = -1 if offset.startswith("-") else 1
            hours, minutes = offset.lstrip("+-").split(":")
            t = t.replace(tzinfo=timezone(sign * timedelta(hours=int(hours), minutes=int(minutes))))
    return t.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def convert(rows, meta, time_column=None, offset=None):
    if not rows:
        raise SystemExit("The log has no rows")
    column = time_column or next((n for n in TIME_NAMES if n in rows[0]), None)
    if column not in rows[0]:
        raise SystemExit(f"No time column found; name it with --time-column. Columns: {', '.join(rows[0])}")
    out = []
    for row in rows:
        metrics = {k: json.dumps(v) if isinstance(v, (dict, list)) else v
                   for k, v in row.items() if k not in ENVELOPE and k != column}
        head = {k: row.get(k) or meta.get(k, "") for k in ENVELOPE}
        head["timestamp_utc"] = to_utc(row[column], offset)
        out.append({**head, **metrics})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("log")
    ap.add_argument("--out", required=True)
    ap.add_argument("--site", required=True)
    ap.add_argument("--entity", required=True)
    ap.add_argument("--batch", required=True)
    ap.add_argument("--origin", required=True, choices=["measured", "simulated"])
    ap.add_argument("--operator", default="")
    ap.add_argument("--table")
    ap.add_argument("--time-column")
    ap.add_argument("--utc-offset")
    a = ap.parse_args(argv)
    meta = {"site_id": a.site, "entity_id": a.entity, "batch_id": a.batch, "data_origin": a.origin,
            "operator_id": a.operator, "kit_slug": KIT["slug"], "kit_version": KIT["version"], "kit_doi": KIT["doi"]}
    rows = convert(read_log(a.log, a.table), meta, a.time_column, a.utc_offset)
    columns = list(ENVELOPE)
    for row in rows:
        columns += [k for k in row if k not in columns]
    with open(a.out, "x", newline="", encoding="utf-8") as f:  # never overwrite a file
        w = csv.DictWriter(f, fieldnames=columns)
        w.writeheader()
        w.writerows(rows)
    print(f"{len(rows)} rows written to {a.out}")


if __name__ == "__main__":
    main()
