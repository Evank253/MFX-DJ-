"""Compatibility validation (Layer 5): schema version, supported range, migration need, unknown fields."""
from .outcomes import VALID, VALID_WITH_WARNINGS, INCOMPATIBLE, REQUIRES_MIGRATION, INVALID
from .semantic import finding
from . import SUPPORTED_SCHEMA_MAJOR, SUPPORTED_SCHEMA_MINOR, SCHEMA_VERSION


def parse_version(v):
    try:
        a, b, c = (int(x) for x in v.split("."))
        return a, b, c
    except (AttributeError, ValueError):
        return None


def check_record(rec, registry, migrations=None):
    f = []
    rt = rec.get("record_type")
    fam = registry.family_by_record_type.get(rt)
    if fam is None:
        f.append(finding("ERROR", "UNKNOWN_RECORD_TYPE", "/record_type", f"record type {rt!r} is not supported"))
        return INCOMPATIBLE, f, []
    sid = rec.get("schema_id")
    ver = parse_version(rec.get("schema_version"))
    if ver is None:
        return INVALID, [finding("ERROR", "VERSION_UNPARSEABLE", "/schema_version", "schema_version is not MAJOR.MINOR.PATCH")], []
    major, minor, patch = ver
    status = VALID
    if major != SUPPORTED_SCHEMA_MAJOR or minor < SUPPORTED_SCHEMA_MINOR or minor > SUPPORTED_SCHEMA_MINOR:
        has_path = bool(migrations and migrations.has_path(sid, rec["schema_version"], SCHEMA_VERSION))
        if has_path and (major != SUPPORTED_SCHEMA_MAJOR or minor < SUPPORTED_SCHEMA_MINOR):
            status = REQUIRES_MIGRATION
            f.append(finding("WARNING", "MIGRATION_REQUIRED", "/schema_version",
                             f"schema {rec['schema_version']} requires migration to {SCHEMA_VERSION}"))
        else:
            reason = ("major version differs from supported" if major != SUPPORTED_SCHEMA_MAJOR
                      else "newer minor version than this validator supports (fail closed)" if minor > SUPPORTED_SCHEMA_MINOR
                      else "older version with no registered migration path")
            f.append(finding("ERROR", "VERSION_INCOMPATIBLE", "/schema_version", reason))
            return INCOMPATIBLE, f, []
    known = registry.known_properties_for_record_type(rt) or set()
    unknown = sorted(k for k in rec if k not in known)
    if unknown:
        f.append(finding("WARNING", "UNKNOWN_FIELDS_PRESERVED", "/", f"unknown fields preserved: {', '.join(unknown)}"))
    if status == VALID and f:
        status = VALID_WITH_WARNINGS
    if status == VALID and unknown:
        status = VALID_WITH_WARNINGS
    return status, f, unknown
