"""Checks on the virtual first study (sim/barn_sim.py). Uses record.take_one and evaluate.py."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import barn_sim  # noqa: E402

S = barn_sim.SETTINGS


def pecking_recall(name, relative=False, seed=1):
    rows, reference = barn_sim.collect(S[name], clips=4, seed=seed)
    if relative:
        rows = barn_sim.relative_to_reference(rows, reference)
    return barn_sim.score(rows)["recall"]["pecking_observed"]


def test_clips_are_logged_by_record_take_one():
    rows, reference = barn_sim.collect(S["same fan speed every day, fixed gain"], days=2, clips=1)
    assert len(rows) == 6 and len(reference) == 2
    assert {r["group"] for r in rows} == {"farm1-barn1-2027-01-01", "farm1-barn1-2027-01-02"}
    assert all(r["sample_rate"] == barn_sim.RATE and r["duration_s"] == barn_sim.SECONDS for r in rows)


def test_pecking_is_found_when_every_day_sounds_the_same():
    assert pecking_recall("same fan speed every day, fixed gain") > 0.7


def test_pecking_is_lost_when_fan_speed_changes_between_days():
    assert pecking_recall("fan speed changes between days (low/medium/high)") < 0.35


def test_a_daily_reference_clip_recovers_part_of_it():
    name = "fan speed changes between days (low/medium/high)"
    assert pecking_recall(name, relative=True) > pecking_recall(name) + 0.2
