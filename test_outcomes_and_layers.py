"""Outcome aggregation, standalone scope, timing conversion, and timestamp semantics."""
import datetime as dt
from fractions import Fraction

import pytest

from mfx import outcomes as O
from mfx.semantic import parse_timestamp
from mfx import timing as T


# ---- aggregation ---------------------------------------------------------------
def test_not_checked_is_never_reported_as_valid():
    assert O.aggregate([O.VALID, O.NOT_CHECKED]) == O.NOT_CHECKED
    assert O.aggregate([O.NOT_CHECKED]) != O.VALID


def test_empty_applicable_set_is_not_checked():
    assert O.aggregate([]) == O.NOT_CHECKED
    assert O.aggregate([O.NOT_APPLICABLE, O.NOT_APPLICABLE]) == O.NOT_CHECKED


def test_not_applicable_is_ignored():
    assert O.aggregate([O.VALID, O.NOT_APPLICABLE]) == O.VALID


@pytest.mark.parametrize("statuses,expected", [
    ([O.VALID, O.VALID_WITH_WARNINGS], O.VALID_WITH_WARNINGS),
    ([O.VALID, O.BLOCKED], O.BLOCKED),
    ([O.BLOCKED, O.INVALID], O.INVALID),
    ([O.REQUIRES_MIGRATION, O.INCOMPATIBLE], O.INCOMPATIBLE),
    ([O.INCOMPATIBLE, O.INVALID], O.INVALID),
])
def test_severity_order(statuses, expected):
    assert O.aggregate(statuses) == expected


def test_seven_outcomes_are_defined():
    assert set(O.OUTCOMES) == {"VALID", "VALID_WITH_WARNINGS", "INVALID", "INCOMPATIBLE",
                               "REQUIRES_MIGRATION", "BLOCKED", "NOT_CHECKED"}


def test_is_pass_only_for_valid_outcomes():
    assert O.is_pass("VALID") and O.is_pass("VALID_WITH_WARNINGS")
    for s in ("INVALID", "INCOMPATIBLE", "REQUIRES_MIGRATION", "BLOCKED", "NOT_CHECKED"):
        assert not O.is_pass(s)


# ---- standalone scope -----------------------------------------------------------
def test_standalone_record_is_not_valid_because_cross_reference_not_checked(validator):
    rec = {"id": "7c9e6679-7425-40de-944b-e07fc1f90ae7", "record_type": "PROJECT_REVISION", "schema_id": "MFX-SCH-001",
           "schema_version": "0.1.0", "owner_id": "7c9e6679-7425-40de-944b-e07fc1f90ae8",
           "created_at": "2026-12-10T12:00:00Z", "updated_at": "2026-12-10T12:00:00Z",
           "lifecycle_status": "ACTIVE", "project_id": "7c9e6679-7425-40de-944b-e07fc1f90ae9",
           "revision_id": "7c9e6679-7425-40de-944b-e07fc1f90aea", "parent_revision_id": None}
    out = validator.validate_record(rec, now=dt.datetime(2026, 12, 11, tzinfo=dt.timezone.utc))
    assert out["layers"]["cross_reference"]["status"] == O.NOT_CHECKED
    assert out["overall"] != O.VALID


def test_valid_reference_bundle_is_valid_in_bundle_mode(validator, root):
    import json
    b = json.loads((root / "fixtures/valid/dj-reference-bundle.json").read_text())
    out = validator.validate_bundle(b["records"], authorizations=b["authorizations"],
                                    now=dt.datetime(2026, 12, 11, tzinfo=dt.timezone.utc))
    assert out["bundle_overall"] == O.VALID
    assert out["reconstruction"]["outcome"] == "COMPLETE"


def test_bundle_without_authorization_decisions_is_not_checked(validator, root):
    import json
    b = json.loads((root / "fixtures/valid/dj-reference-bundle.json").read_text())
    out = validator.validate_bundle(b["records"], authorizations=None,
                                    now=dt.datetime(2026, 12, 11, tzinfo=dt.timezone.utc))
    assert out["bundle_overall"] == O.NOT_CHECKED


# ---- timing (SCHEMA-001 section 4.5 / 10 / 14; INTERFACE-002 section 11.7) ------------
TEMPO_500 = [{"start_tick": 0, "microseconds_per_quarter": 500000}]


def test_constant_tempo_exact_conversion():
    r = T.ticks_to_samples(960, 48000, 960, TEMPO_500)
    assert r["samples"] == 24000 and r["exact"] is True and r["residual"] == "0/1"


def test_rounding_policies_differ_and_report_residual():
    tm = [{"start_tick": 0, "microseconds_per_quarter": 470588}]
    up = T.ticks_to_samples(1, 48000, 960, tm, rounding="HALF_UP")["samples"]
    down = T.ticks_to_samples(1, 48000, 960, tm, rounding="FLOOR")["samples"]
    # 1 tick at 470588 us/quarter, PPQ 960, 48 kHz = 23.529... samples
    assert up == 24 and down == 23


def test_variable_tempo_map_is_not_constant_bpm():
    tm = [{"start_tick": 0, "microseconds_per_quarter": 500000},
          {"start_tick": 960, "microseconds_per_quarter": 250000}]
    assert T.ticks_to_samples(1920, 48000, 960, tm)["samples"] == 24000 + 12000


def test_inverse_conversion_round_trips_for_exact_values():
    tm = [{"start_tick": 0, "microseconds_per_quarter": 500000},
          {"start_tick": 960, "microseconds_per_quarter": 250000}]
    s = T.ticks_to_samples(1920, 48000, 960, tm)["samples"]
    back = T.samples_to_ticks(s, 48000, 960, tm)
    assert back["ticks"] == 1920 and back["exact"] is True


def test_tempo_map_must_start_at_zero():
    with pytest.raises(T.TimingError):
        T.validate_tempo_map([{"start_tick": 10, "microseconds_per_quarter": 500000}])


def test_different_clocks_cannot_be_combined_implicitly():
    a = {"audio_clock_id": "7c9e6679-7425-40de-944b-e07fc1f90ae1", "sample_rate": 48000, "sample_position": 10}
    b = {"audio_clock_id": "7c9e6679-7425-40de-944b-e07fc1f90ae2", "sample_rate": 48000, "sample_position": 10}
    with pytest.raises(T.TimingError):
        T.require_same_clock(a, b)


# ---- timestamps --------------------------------------------------------------------
def test_valid_timestamp_parses():
    assert parse_timestamp("2026-12-10T12:00:00Z") is not None


@pytest.mark.parametrize("bad", ["2026-13-45T25:00:00Z", "2026-12-10 12:00:00", "not-a-time", None, ""])
def test_invalid_timestamps_rejected(bad):
    assert parse_timestamp(bad) is None
