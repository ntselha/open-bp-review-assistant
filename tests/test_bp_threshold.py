"""Unit tests for 5. BP threshold check (openbp/bp_threshold.py).

Whelton et al. (2017): home BP >= 130/80 corresponds to stage 1
hypertension, so either number at or above the threshold counts.
"""

import pytest

from openbp.bp_threshold import CATEGORIES, bp_threshold_check

DEFAULT = {"systolic": 130, "diastolic": 80}


@pytest.mark.parametrize("sbp, dbp, expected", [
    (129.9, 79.9, "below threshold"),
    (130.0, 70.0, "above threshold"),   # systolic alone at threshold
    (120.0, 80.0, "above threshold"),   # diastolic alone at threshold
    (145.2, 91.7, "above threshold"),
    (118.7, 73.9, "below threshold"),
], ids=["just-below", "sbp-at", "dbp-at", "high", "controlled"])
def test_default_threshold(sbp, dbp, expected):
    assert bp_threshold_check(sbp, dbp, True, DEFAULT) == expected


@pytest.mark.parametrize("sbp, dbp", [(150, 95), (None, None), (130, None)])
def test_not_assessable_without_enough_or_any_readings(sbp, dbp):
    assert bp_threshold_check(sbp, dbp, False, DEFAULT) == "not assessable"
    if sbp is None or dbp is None:
        assert bp_threshold_check(sbp, dbp, True, DEFAULT) == "not assessable"


def test_program_can_set_its_own_threshold():
    assert bp_threshold_check(132, 78, True, {"systolic": 140, "diastolic": 90}) == "below threshold"


def test_output_is_always_a_known_category():
    for args in [(100, 60, True), (200, 120, True), (None, None, False)]:
        assert bp_threshold_check(*args, DEFAULT) in CATEGORIES


# --- Severe single readings ---------------------------------------------------

from conftest import readings  # noqa: E402
from openbp.bp_threshold import find_severe_readings  # noqa: E402

SEVERE = {"systolic": 180, "diastolic": 120}


@pytest.mark.parametrize("sbp, dbp, flagged", [
    (179, 119, False), (180, 90, True), (150, 120, True), (210, 130, True), (120, 80, False),
], ids=["just-below", "sbp-at", "dbp-at", "both", "normal"])
def test_severe_boundaries(sbp, dbp, flagged):
    found = find_severe_readings(readings([("2026-11-14 07:30", sbp, dbp)]), SEVERE)
    assert bool(found) is flagged


def test_severe_readings_listed_oldest_first_with_values():
    week = readings([("2026-11-14 19:00", 185, 100), ("2026-11-12 07:00", 120, 80),
                     ("2026-11-13 07:00", 150, 125)])
    assert find_severe_readings(week, SEVERE) == [
        {"reading_datetime": "2026-11-13 07:00", "systolic": 150, "diastolic": 125},
        {"reading_datetime": "2026-11-14 19:00", "systolic": 185, "diastolic": 100}]


def test_one_severe_reading_hidden_by_mean_is_still_found():
    rows = [(f"2026-11-{d:02d} 07:0{i}", 118, 74) for d in range(9, 16) for i in (0, 2)]
    week = readings(rows + [("2026-11-14 07:30", 192, 122)])
    assert week["systolic"].mean() < 130
    assert len(find_severe_readings(week, SEVERE)) == 1


def test_no_readings_no_severe():
    assert find_severe_readings(readings([]).iloc[0:0], SEVERE) == []
