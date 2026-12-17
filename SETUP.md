# Beginner setup guide

This guide takes you from a new device to automatic recording in a barn. You do not need programming experience. Commands go into the **Terminal** app: type or paste each line, then press Enter.

What you get at the end: the device records a 30-second sound clip every 5 minutes, saves it, and adds one line of measurements per clip to `recordings/<site>/features.csv`. It starts by itself whenever the device is switched on. It does **not** yet recognise pecking or send alerts. That comes after you label clips and run the evaluation (step 7).

## 1. The device

Use a Raspberry Pi 5 (4 GB or 8 GB) with Raspberry Pi OS. It is enough for today's sound measurements.

## 2. Shopping list

**Raspberry Pi 5 kit**
- Raspberry Pi 5, 4 GB or 8 GB
- Official Raspberry Pi 27 W USB-C power supply
- microSD card, 64 GB or larger, "A2" rated (about 750 MB of audio per day at the default settings)
- Case with fan, or the official Active Cooler
- USB microphone (any plug-and-play USB mic, or a USB sound card plus a microphone)
- USB extension cable, 1–3 m, so the microphone can sit away from the device
- Sealed plastic box for the device; barn dust and ammonia damage electronics
- **Clock battery:** the official Raspberry Pi RTC battery (SC1163, about $5–8). It plugs into the BAT socket next to the USB-C power socket and keeps the Pi 5's built-in clock running through power cuts, so every clip keeps its true time. On a Raspberry Pi 4 use a DS3231 clock module instead (Adafruit 5188, about $14, plus a CR1220 coin cell)

For first setup you also need a computer to write the SD card, and a keyboard, mouse and screen. The Pi 5 uses a **micro-HDMI** cable.

## 3. Install the operating system

**Raspberry Pi 5:** on your computer, install [Raspberry Pi Imager](https://www.raspberrypi.com/software/). Choose *Raspberry Pi 5*, *Raspberry Pi OS (64-bit)* and your SD card. In the settings, set a username, password and Wi-Fi. Write the card, put it in the Pi and switch on.

## 4. Install this project

Open Terminal and run these lines one by one:

```sh
sudo apt update
sudo apt install -y git alsa-utils python3-venv
git clone https://github.com/oasisagritech/oasis-chicken-sounds-monitoring.git
cd oasis-chicken-sounds-monitoring
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
```

The `.venv` folder is a private Python setup for this project. Raspberry Pi OS refuses `pip install` without it.

## 5. Find and test the microphone

Plug in the microphone and run:

```sh
arecord -l
```

Look for your microphone in the list, for example `card 1: ... device 0`. Your device name is then `plughw:1,0` (card number, device number). Record a 5-second test and play it back on headphones or speakers:

```sh
arecord -D plughw:1,0 -f S16_LE -c 1 -r 48000 -d 5 test.wav
aplay test.wav
```

If the sound is very quiet or distorted, open `alsamixer`, press F6 to pick the microphone and adjust the capture level. **Write the level down and do not change it during a study.**

Now take two real clips, 30 seconds apart, as a check:

```sh
.venv/bin/python record.py --site farm1-barn1 --device plughw:1,0 --count 2 --every 30
```

You should see two lines with a time, a file name and an `rms` value, and a new `recordings/farm1-barn1/features.csv`.

**Sample rate.** Every clip is recorded at **48,000 samples per second (48 kHz)**, mono, 16-bit. That is the calibrated UMIK-1 microphone's own rate, and `record.py` uses it unless you change `--rate`. Do not change it during a study: `targets.py` fails any clip at another rate.

### Set and check the clock

On a Raspberry Pi 5 with the RTC battery fitted, switch on battery charging once (the official battery is rechargeable; never do this with a non-rechargeable cell):

```sh
echo dtparam=rtc_bbat_vchg=3000000 | sudo tee -a /boot/firmware/config.txt
```

On a Raspberry Pi 4 with a DS3231 module on pins 1, 3, 5 and 6 (3V3, SDA, SCL, GND):

```sh
echo dtoverlay=i2c-rtc,ds3231 | sudo tee -a /boot/firmware/config.txt
sudo apt purge -y fake-hwclock
```

Reboot with the internet connected once so the clock is set, then run `.venv/bin/python clockcheck.py`. It prints the system time and the clock chip's time; compare them with a phone. `record.py` will not record while the clock reads a date before 2026, and prints why in `record.log`.

## 6. Record automatically

Choose a short site name such as `farm1-barn1`. Run `crontab -e` (pick `nano` if asked), go to the bottom and add one line, using your device name:

```
@reboot sleep 30 && cd $HOME/oasis-chicken-sounds-monitoring && .venv/bin/python record.py --site farm1-barn1 --device plughw:1,0 >> record.log 2>&1
```

Save with Ctrl+O, Enter, then exit with Ctrl+X. Restart with `sudo reboot`. A few minutes later, check it is working:

```sh
tail ~/oasis-chicken-sounds-monitoring/record.log
```

Useful options for `record.py`: `--every 600` records every 10 minutes, `--seconds 60` makes longer clips, `--min-free-gb 5` stops earlier when the card fills up. Keep clip length, sample rate, microphone position and level the same for a whole study.

## 7. Label clips and check accuracy

1. While recording runs, watch the birds at some of the recorded times and note what happened (for example pecking at the feeder, or only fans running).
2. Copy `features.csv` to your computer and open it in a spreadsheet. Find each clip you watched by its `utc_start` time (UTC, not local time) and type a label in the `label` column, such as `pecking_observed` or `background`. Leave clips you did not watch empty.
3. Save it as CSV and run `.venv/bin/python evaluate.py features.csv`. You need each label on at least two different days.

The evaluator tests each day against the others and prints a report: how many clips of each label, which ones it mixed up, how often it was right for each label, and false alerts per hour. Add `--predictions predictions.csv` to also save what it predicted for each clip. See the README for how to report results.

If you used an older version of `record.py`, its `features.csv` has fewer columns and recording stops with a message. Rename that file (for example to `features-old.csv`) and start again.

## 8. Pass or fail

Run `.venv/bin/python targets.py recordings/farm1-barn1/features.csv` after a few days of recording, and add `--predictions predictions.csv` after step 7. Each line says PASS, FAIL or SKIP; the last line is the overall result. The targets for a first study are:

| Check | Target |
| --- | --- |
| Clips on schedule | at least 95 % of the clips the schedule should have made |
| Clock | every clip dated after 1 January 2026 and in time order |
| Sample rate | every clip at 48,000 Hz |
| Clipping | at most 1 % of clips with more than 0.1 % of samples clipped |
| Held-out days | at least 3 |
| Pecking recall | at least 0.80 of `pecking_observed` clips found |
| False alerts | at most 1 per monitored hour |

These are targets set before any barn test, not results. A run that fails a recording check is fixed and repeated before its clips are labelled.

## 9. Export the results

To share a run in the common Oasis format (one CSV with site, batch, UTC time, kit version and DOI on every row), run:

```sh
.venv/bin/python oasis_export.py recordings/farm1-barn1/features.csv --out farm1-barn1-export.csv --site farm1 --entity barn1 --batch 2026-12 --origin measured --time-column utc_start
```

It only reads `features.csv` and never overwrites an existing export.

## 10. Copy recordings off the device

Copy the `recordings` folder to a USB drive or your computer regularly. Recording stops by itself when less than 2 GB of space is left, and writes that in `record.log`.

## Troubleshooting

- **`arecord: main: audio open error`**: the device name is wrong. Run `arecord -l` again.
- **No new lines in `record.log`**: run the `record.py` command from step 5 yourself and read the message.
- **`externally-managed-environment` error**: you ran `pip` without `.venv/bin/` in front.
- **The Pi restarts or shows a lightning bolt**: use the official 27 W power supply.
