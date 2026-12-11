"""Migration framework: test-only migrations, lossless tracking, source preservation, rollback, records."""
import copy
import datetime as dt
import json

import pytest
from jsonschema import Draft202012Validator, FormatChecker

from mfx.migrations import MigrationRegistry, MigrationSpec, migrate, rollback
from mfx.outcomes import VALID, VALID_WITH_WARNINGS, INVALID

NOW = dt.datetime(2026, 12, 11, tzinfo=dt.timezone.utc)
PROJECT_ID = "7c9e6679-7425-40de-944b-e07fc1f90ae7"


def _legacy_project():
    return {
        "id": PROJECT_ID, "record_type": "PROJECT", "schema_id": "MFX-SCH-001", "schema_version": "0.0.9",
        "owner_id": "7c9e6679-7425-40de-944b-e07fc1f90ae8", "created_at": "2026-12-01T00:00:00Z",
        "updated_at": "2026-12-01T00:00:00Z", "lifecycle_status": "ACTIVE",
        "project_id": PROJECT_ID, "project_title": "Legacy title", "project_type": "DJ_PERFORMANCE",
        "current_revision_id": "7c9e6679-7425-40de-944b-e07fc1f90ae9", "sample_rate": 48000,
        "schema_versions": {"MFX-SCH-001": "0.1.0"},
        "channel_configuration": {"channel_count": 2, "channel_layout": "STEREO"},
        "asset_manifest_reference": "manifest:legacy", "platform_requirements": {"WINDOWS": {}},
        "legacy_color": "blue",
    }


def _rename_title(rec):
    rec["project_name"] = rec.pop("project_title")
    return rec


def _drop_color(rec):
    rec.pop("legacy_color", None)
    return rec


@pytest.fixture()
def test_registry():
    reg = MigrationRegistry()
    reg.add(MigrationSpec("MIG-TEST-RENAME-001", "MFX-SCH-001", "0.0.9", "0.1.0", "0.1.0",
                          _rename_title, lossy_fields=["legacy_color"], description="test-only rename"))
    return reg


def _validate_with(validator):
    """Migration acceptance uses record-local layers; cross-references need a bundle (see Validator.local_outcome)."""
    def f(rec):
        return validator.local_outcome(rec, now=NOW)
    return f


def test_migration_id_must_follow_pattern():
    with pytest.raises(ValueError):
        MigrationSpec("bad id", "MFX-SCH-001", "0.0.9", "0.1.0", "0.1.0", lambda r: r)


def test_duplicate_migration_id_rejected(test_registry):
    with pytest.raises(ValueError):
        test_registry.add(MigrationSpec("MIG-TEST-RENAME-001", "MFX-SCH-001", "0.0.8", "0.0.9", "0.1.0", lambda r: r))


def test_plan_finds_chain_and_reports_absence(test_registry):
    assert len(test_registry.plan("MFX-SCH-001", "0.0.9", "0.1.0")) == 1
    assert test_registry.plan("MFX-SCH-001", "0.0.8", "0.1.0") is None


def test_migration_produces_validated_copy_and_preserves_source(test_registry, validator):
    source = _legacy_project()
    before = copy.deepcopy(source)
    result = migrate(source, test_registry, "0.1.0", _validate_with(validator), now=NOW)
    assert source == before, "migration mutated its input"
    assert result["status"] == "COMPLETED"
    assert result["migrated"]["project_name"] == "Legacy title"
    assert result["migrated"]["schema_version"] == "0.1.0"
    assert result["source_snapshot"] == before


def test_migration_reports_changes_and_lossy_fields(test_registry, validator):
    result = migrate(_legacy_project(), test_registry, "0.1.0", _validate_with(validator), now=NOW)
    rec = result["migration_record"]
    assert "project_title" in rec["removed_fields"]
    assert "project_name" in rec["changed_fields"]
    assert rec["lossy_fields"] == ["legacy_color"]
    assert rec["source_preserved"] is True


def test_migration_record_conforms_to_supporting_schema(test_registry, validator, registry):
    result = migrate(_legacy_project(), test_registry, "0.1.0", _validate_with(validator), now=NOW)
    schema = registry.docs["https://schemas.mfx-dj.local/migrations/migration-record/0.1.0"]
    v = Draft202012Validator(schema, registry=registry.referencing, format_checker=FormatChecker())
    errors = [e.message for e in v.iter_errors(result["migration_record"])]
    assert errors == []


def test_failed_migration_discards_copy_and_keeps_source(test_registry, validator):
    bad = _legacy_project()
    reg = MigrationRegistry()
    reg.add(MigrationSpec("MIG-TEST-BREAK-001", "MFX-SCH-001", "0.0.9", "0.1.0", "0.1.0",
                          lambda r: {**r, "project_type": "BOGUS"}))
    result = migrate(bad, reg, "0.1.0", _validate_with(validator), now=NOW)
    assert result["status"] == "FAILED"
    assert result["migrated"] is None
    assert result["source_snapshot"] == bad
    assert result["migration_record"]["migration_status"] == "FAILED"


def test_no_path_fails_closed(validator):
    result = migrate(_legacy_project(), MigrationRegistry(), "0.1.0", _validate_with(validator), now=NOW)
    assert result["status"] == "FAILED"
    assert result["migration_record"]["validation_result"] == "NO_MIGRATION_PATH"


def test_rollback_returns_preserved_source(test_registry, validator):
    source = _legacy_project()
    result = migrate(source, test_registry, "0.1.0", _validate_with(validator), now=NOW)
    back = rollback(result, now=NOW)
    assert back["record"] == source
    assert back["migration_record"]["migration_status"] == "ROLLED_BACK"


def test_production_catalog_is_empty_at_first_version():
    from mfx.migration_catalog import production_registry
    assert production_registry().specs == []
