"""Can the clock be trusted? Every record carries a UTC time, so a wrong clock quietly spoils a study.

The kit keeps time through power cuts and without internet with a battery-backed real-time
clock (RTC):

  Raspberry Pi 5            built-in RTC + the official rechargeable RTC battery (SC1163, Panasonic
                            ML-2020) on the BAT connector next to the USB-C socket
  Raspberry Pi 4 / Zero 2 W DS3231 module on I2C (Adafruit 5188) with a CR1220 coin cell;
                            install.sh adds dtoverlay=i2c-rtc,ds3231

The capture code calls problem() before each record. It refuses to record while the clock reads
earlier than EARLIEST (a Pi with no RTC and no network can start in the past), and warnings()
explains anything else that looks wrong. Run it by hand after installing:

  python3 clockcheck.py      # exit code 0 = clock OK, 1 = do not record yet
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

EARLIEST = datetime(2026, 1, 1, tzinfo=timezone.utc)
RTC_ROOT = Path("/sys/class/rtc")
SYNCED_FLAG = Path("/run/systemd/timesync/synchronized")
MAX_RTC_DIFFERENCE_S = 120


def rtc_seconds(root=RTC_ROOT):
    """Seconds since 1970 read from the first RTC, or None when there is no readable RTC."""
    try:
        return int((Path(root) / "rtc0" / "since_epoch").read_text().strip())
    except (OSError, ValueError):
        return None


def problem(now=None):
    """None when records may be written, otherwise the reason in plain words."""
    now = now or datetime.now(timezone.utc)
    if now >= EARLIEST:
        return None
    return (f"system clock reads {now:%Y-%m-%d %H:%M} UTC, before {EARLIEST:%Y-%m-%d}. Fit or replace the "
            "RTC battery, connect to the internet once to set the time, then restart. Not recording.")


def warnings(now=None, root=RTC_ROOT, synced_flag=SYNCED_FLAG):
    """Things to fix that do not stop recording."""
    now = now or datetime.now(timezone.utc)
    rtc = rtc_seconds(root)
    if rtc is None:
        if not Path(synced_flag).exists():
            return ["no real-time clock found and no network time: times will be wrong after a power cut. "
                    "Fit the RTC from the parts list and run install.sh again."]
        return ["no real-time clock found: times are right only while network time is available."]
    found = []
    if rtc < EARLIEST.timestamp():
        found.append("the real-time clock reads before 2026: its battery is flat or missing, or it was never set.")
    elif abs(rtc - now.timestamp()) > MAX_RTC_DIFFERENCE_S:
        found.append(f"system time and real-time clock differ by {abs(rtc - now.timestamp()):.0f} s: "
                     "set the time, then run `sudo hwclock --systohc`.")
    return found


def main():
    now = datetime.now(timezone.utc)
    rtc = rtc_seconds()
    print(f"System time (UTC): {now:%Y-%m-%dT%H:%M:%SZ}")
    print("Real-time clock:  " + ("not found" if rtc is None else
                                  datetime.fromtimestamp(rtc, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")))
    for line in warnings(now):
        print("warning: " + line)
    reason = problem(now)
    print(reason or "Clock OK. Compare it with a phone set to automatic time; they should agree within 2 s.")
    return 1 if reason else 0


if __name__ == "__main__":
    sys.exit(main())
