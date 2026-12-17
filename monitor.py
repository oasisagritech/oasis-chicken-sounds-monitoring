import argparse
import hashlib
from pathlib import Path
import wave
import numpy as np

FULL_SCALE = 32768
# Columns the evaluator always uses (the original three features).
BASIC = ("rms", "crossings_per_second", "clipped_fraction")
# Frequency bands in Hz for the extended features; the last one runs to the Nyquist frequency.
BANDS = (0, 250, 500, 1000, 2000, 4000, 8000, 16000)
FRAME_SECONDS = 0.005  # onset frames
FLOOR_DB = -100.0


def _chunks(audio, rate):
    audio.rewind()
    while raw := audio.readframes(rate):
        yield np.frombuffer(raw, dtype="<i2").astype(float) / FULL_SCALE


def _open(path):
    path = Path(path)
    if not path.is_file():
        raise ValueError(f"Recording not found: {path}")
    try:
        audio = wave.open(str(path), "rb")
    except (wave.Error, EOFError) as error:
        raise ValueError(f"Could not read {path} as WAV: {error}") from None
    if audio.getsampwidth() != 2 or audio.getnchannels() != 1:
        audio.close()
        raise ValueError("Use mono 16-bit PCM WAV")
    return audio


def measure(path, extended=False):
    """Return sound features plus the sample rate and duration of a clip.

    The recording's mean (DC offset, common with cheap USB microphones) is
    removed before computing RMS and zero crossings, so a constant offset
    does not hide crossings or inflate energy. Clipping uses raw samples.

    With extended=True, also return the spectral-band and onset features of
    spectral(); this reads the whole clip into memory, so use it for clips,
    not hour-long files.
    """
    with _open(path) as audio:
        rate = audio.getframerate()
        # First pass: DC offset and clipping on raw samples.
        total = count = clipped = 0
        for samples in _chunks(audio, rate):
            total += samples.sum()
            clipped += np.count_nonzero(np.abs(samples) >= (FULL_SCALE - 1) / FULL_SCALE)
            count += len(samples)
        if count < 2:
            raise ValueError("Need at least two samples")
        offset = total / count
        # Second pass: energy and zero crossings around the mean.
        energy = crossings = 0
        previous = None
        for samples in _chunks(audio, rate):
            samples = samples - offset
            signs = samples < 0
            crossings += np.count_nonzero(signs[1:] != signs[:-1])
            if previous is not None:
                crossings += int(previous != signs[0])
            previous = signs[-1]
            energy += samples @ samples
    row = {"rms": float(np.sqrt(energy / count)), "crossings_per_second": crossings * rate / count,
           "clipped_fraction": clipped / count, "dc_offset": float(offset),
           "sample_rate": rate, "duration_s": count / rate}
    if extended:
        samples, _ = read(path)
        row.update(spectral(samples - offset, rate))
    return row


def read(path):
    """Return the samples (scaled to [-1, 1)) and sample rate of a mono 16-bit WAV."""
    with _open(path) as audio:
        rate = audio.getframerate()
        raw = audio.readframes(audio.getnframes())
    return np.frombuffer(raw, dtype="<i2").astype(float) / FULL_SCALE, rate


def _decibels(power):
    return np.maximum(10 * np.log10(np.maximum(power, 1e-30)), FLOOR_DB)


def spectral(samples, rate):
    """Share of power per frequency band (dB), spectral centroid and onset strength.

    Expects samples with the DC offset already removed.
    """
    count = len(samples)
    row = {}
    power = np.abs(np.fft.rfft(samples * np.hanning(count))) ** 2
    frequency = np.fft.rfftfreq(count, 1 / rate)
    total = power.sum() or 1e-30
    edges = [b for b in BANDS if b < rate / 2] + [rate / 2 + 1]
    for low, high in zip(edges[:-1], edges[1:]):
        name = f"band_{low}_{'nyquist' if high > rate / 2 else high}_db"
        row[name] = float(_decibels(power[(frequency >= low) & (frequency < high)].sum() / total))
    row["centroid_hz"] = float((frequency * power).sum() / total)

    # Onsets: how sharply short-frame energy rises above the rest of the clip.
    frame = max(1, round(FRAME_SECONDS * rate))
    frames = samples[:count // frame * frame].reshape(-1, frame)
    level = _decibels((frames ** 2).mean(axis=1)) if len(frames) else np.array([FLOOR_DB])
    row["onset_rise_db"] = float(np.diff(level).max()) if len(level) > 1 else 0.0
    row["peak_over_median_db"] = float(level.max() - np.median(level))
    rms = float(np.sqrt(samples @ samples / count))
    row["crest_db"] = float(20 * np.log10(np.abs(samples).max() / rms)) if rms > 0 else 0.0
    return row


def features(samples, rate):
    """All features of one window of samples, as measure(..., extended=True) gives for a file.

    Used to slide a model across long recordings without writing clips to disk.
    """
    count = len(samples)
    if count < 2:
        raise ValueError("Need at least two samples")
    clipped = np.count_nonzero(np.abs(samples) >= (FULL_SCALE - 1) / FULL_SCALE)
    centred = samples - samples.mean()
    signs = centred < 0
    row = {"rms": float(np.sqrt(centred @ centred / count)),
           "crossings_per_second": np.count_nonzero(signs[1:] != signs[:-1]) * rate / count,
           "clipped_fraction": clipped / count}
    row.update(spectral(centred, rate))
    return row


def sha256_of(path):
    """SHA-256 of a file, read in chunks (works on Python 3.10, e.g. Ubuntu 22.04)."""
    digest = hashlib.sha256()
    with open(path, "rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def main(argv=None):
    import csv
    import sys
    parser = argparse.ArgumentParser(description="Extract one feature row per recording")
    parser.add_argument("recording", type=Path)
    parser.add_argument("--group", required=True, help="Farm, enclosure and recording session ID")
    parser.add_argument("--label", default="", help="Independently observed context")
    parser.add_argument("--extended", action="store_true",
                        help="Also write spectral-band, centroid and onset features")
    args = parser.parse_args(argv)
    try:
        measured = measure(args.recording, extended=args.extended)
        digest = sha256_of(args.recording)
    except (ValueError, OSError) as error:
        raise SystemExit(f"error: {error}") from None
    row = dict(sha256=digest, group=args.group, label=args.label, **measured)
    writer = csv.DictWriter(sys.stdout, fieldnames=list(row), lineterminator="\n")
    writer.writeheader()
    writer.writerow(row)


if __name__ == "__main__":
    main()
