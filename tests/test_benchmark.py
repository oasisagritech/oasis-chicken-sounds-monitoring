"""Tests for the extended features, the logistic model and the ChickenSense helpers."""
import csv
import wave

import numpy as np
import pytest

import cut_chickensense
import evaluate
import monitor
import score_recordings

RATE = 48000


def write_wav(path, samples, rate=RATE):
    data = (np.clip(np.asarray(samples), -1, 32767 / 32768) * 32768).astype("<i2")
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(rate)
        out.writeframes(data.tobytes())
    return path


def tone(freq, seconds=0.1, amplitude=0.2, offset=0.0, rate=RATE):
    t = np.arange(int(seconds * rate)) / rate
    return amplitude * np.sin(2 * np.pi * freq * t) + offset


def test_extended_adds_columns_and_keeps_basic(tmp_path):
    path = write_wav(tmp_path / "a.wav", tone(1000))
    basic = monitor.measure(path)
    extended = monitor.measure(path, extended=True)
    for key, value in basic.items():
        assert extended[key] == value
    assert "band_1000_2000_db" in extended and "band_16000_nyquist_db" in extended
    assert extended["band_1000_2000_db"] > extended["band_4000_8000_db"]
    assert extended["centroid_hz"] == pytest.approx(1000, rel=0.05)


def test_window_features_match_file_features(tmp_path):
    samples = tone(3000, amplitude=0.1, offset=0.05)
    path = write_wav(tmp_path / "b.wav", samples)
    from_file = monitor.measure(path, extended=True)
    window = monitor.features(*monitor.read(path))
    for key, value in window.items():
        assert from_file[key] == pytest.approx(value, rel=1e-6, abs=1e-6), key


def test_dc_offset_does_not_change_spectral_features(tmp_path):
    clean = monitor.measure(write_wav(tmp_path / "c.wav", tone(2000, amplitude=0.1)), extended=True)
    shifted = monitor.measure(write_wav(tmp_path / "d.wav", tone(2000, amplitude=0.1, offset=0.3)),
                              extended=True)
    assert shifted["centroid_hz"] == pytest.approx(clean["centroid_hz"], rel=1e-3)
    assert shifted["band_0_250_db"] == pytest.approx(clean["band_0_250_db"], abs=0.5)


def test_onset_measures_see_a_click(tmp_path):
    quiet = np.full(int(0.1 * RATE), 0.0) + tone(500, amplitude=0.001)
    click = quiet.copy()
    click[2400:2460] += 0.5
    steady = monitor.measure(write_wav(tmp_path / "q.wav", quiet), extended=True)
    peck = monitor.measure(write_wav(tmp_path / "k.wav", click), extended=True)
    assert peck["onset_rise_db"] > steady["onset_rise_db"] + 20
    assert peck["crest_db"] > steady["crest_db"]


def test_cli_extended(tmp_path, capsys):
    path = write_wav(tmp_path / "e.wav", tone(1000))
    monitor.main([str(path), "--group", "g", "--extended"])
    header = capsys.readouterr().out.splitlines()[0].split(",")
    assert "centroid_hz" in header and "sample_rate" in header


def extended_rows():
    rows = []
    rng = np.random.default_rng(1)
    for g in range(4):
        for k in range(6):
            pecking = k % 2 == 0
            rows.append({"sha256": f"{g}-{k}", "group": f"rec{g}", "label": "pecking" if pecking else "background",
                         "rms": 0.05 + rng.normal(0, 0.02), "crossings_per_second": 2000 + rng.normal(0, 300),
                         "clipped_fraction": 0, "dc_offset": 0, "sample_rate": RATE, "duration_s": 0.1,
                         "onset_rise_db": (25 if pecking else 5) + rng.normal(0, 2)})
    return rows


def write_rows(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return str(path)


def test_feature_selection(tmp_path):
    rows = evaluate.load_rows([write_rows(tmp_path / "a.csv", extended_rows())])
    assert evaluate.feature_names(rows) == list(evaluate.FEATURES)
    assert evaluate.feature_names(rows, "all") == ["rms", "crossings_per_second", "clipped_fraction",
                                                   "onset_rise_db"]
    assert evaluate.feature_names(rows, "onset_rise_db") == ["onset_rise_db"]
    with pytest.raises(evaluate.InputError, match="Unknown feature"):
        evaluate.feature_names(rows, "sample_rate")


def test_logistic_learns_the_informative_feature(tmp_path, capsys):
    path = write_rows(tmp_path / "a.csv", extended_rows())
    evaluate.main([path, "--features", "all", "--model", "logistic", "--alert", "pecking",
                   "--bootstrap", "50"])
    out = capsys.readouterr().out
    assert "Model: logistic, alert threshold" in out
    assert "pecking: 1.000 (12/12)" in out
    assert "95% group-bootstrap intervals for pecking" in out


def test_logistic_needs_alert_and_two_labels(tmp_path):
    path = write_rows(tmp_path / "a.csv", extended_rows())
    with pytest.raises(SystemExit, match="needs --alert"):
        evaluate.main([path, "--model", "logistic"])
    with pytest.raises(SystemExit, match="not among the labels"):
        evaluate.main([path, "--alert", "singing"])


def test_bootstrap_resamples_groups():
    observed = np.array(["p", "p", "b", "b"])
    predicted = np.array(["p", "b", "p", "b"])
    groups = np.array(["g1", "g1", "g2", "g2"])
    recall, rate = evaluate.group_bootstrap(observed, predicted, np.full(4, 900.0), groups, "p", 200)
    assert 0 <= recall[0] <= recall[1] <= 1
    assert rate[0] >= 0


def test_chickensense_names_and_groups():
    task = {"file_upload": "8f8cafb2-2023_02_18_15_45_02_6.wav", "data": {"audio": ""}}
    name = cut_chickensense.source_name(task)
    assert name == "2023_02_18_15_45_02_6.wav"
    assert cut_chickensense.group_of(name, "recording") == "2023_02_18_15_45_02"
    assert cut_chickensense.group_of(name, "day") == "2023_02_18"


def test_alert_runs_merge_and_count_false_alerts():
    starts = [0.0, 0.05, 0.1, 0.3, 0.35]
    runs = score_recordings.alerts(np.array([1, 1, 0, 1, 1], bool), starts, 0.1)
    assert np.allclose(runs, [(0.0, 0.15), (0.3, 0.45)])
    recording = {"starts": starts, "pecks": [(0.0, 0.05)],
                 "window_truth": np.array([1, 1, 0, 0, 0], bool)}
    flagged, false_alerts, touched, _, hits = score_recordings.outcome(recording, np.array([1, 0, 0, 1, 1], bool), 0.1)
    assert (flagged, false_alerts, touched, hits) == (3, 1, 1, 1)


def test_alert_runs_split_on_a_gap_regardless_of_rounding():
    # [flag, gap, flag]: the windows only touch end-to-start, so they are two alerts
    for base in (0.0, 0.2, 0.7, 12.3):
        starts = [base, base + 0.05, base + 0.1]
        runs = score_recordings.alerts(np.array([1, 0, 1], bool), starts, 0.1)
        assert len(runs) == 2, base


def test_strict_cap_can_flag_nothing():
    rec = {"starts": [0.0, 0.05, 0.1, 0.15], "pecks": [(0.0, 0.05)], "seconds": 30.0,
           "window_truth": np.array([1, 0, 0, 0], bool)}
    scores = np.array([0.2, 0.9, 0.95, 0.99])
    t = score_recordings.choose_threshold([(rec, scores)], 0.1, max_false_per_hour=1.0)
    assert t > scores.max()
