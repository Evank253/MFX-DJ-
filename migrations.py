"""Schema migration framework (MFX-DJ-SCHEMA-001 section 8.3).

Rules implemented:
- A migration is a registered, versioned transform with a MIG-* identifier and an
  implementation version. Test-only migrations live in tests/, never in the production catalog.
- migrate() never modifies its input. It works on a deep copy and returns the migrated copy
  separately, together with the preserved source snapshot.
- Every run produces a migration record that conforms to migrations/migration-record.schema.json
  (identifiers, versions, timestamps, status, validation result, affected records, changed,
  removed, transformed and lossy fields, source preservation and a recovery reference).
- Unknown fields are never silently discarded: removed fields are reported.
- A migrated copy that does not validate is discarded; the source remains the record of truth.
- rollback() returns the preserved source snapshot and a ROLLED_BACK migration record.
"""
import copy
import datetime as _dt
import hashlib
import json
import re
import uuid
from dataclasses import dataclass, field
from typing import Callable, List, Optional

from .outcomes import VALID, VALID_WITH_WARNINGS

MIG_ID_RE = re.compile(r"^MIG-[A-Z0-9-]+$")
RECOVERY_NS = uuid.UUID("6f1d2c3a-9b1e-4a5f-8c7d-0e1f2a3b4c5d")


@dataclass
class MigrationSpec:
    migration_id: str
    schema_id: str
    source_version: str
    destination_version: str
    migration_version: str
    transform: Callable[[dict], dict]
    lossy_fields: List[str] = field(default_factory=list)
    description: str = ""

    def __post_init__(self):
        if not MIG_ID_RE.match(self.migration_id):
            raise ValueError(f"migration id {self.migration_id!r} does not match MIG-[A-Z0-9-]+")


@dataclass
class MigrationRegistry:
    specs: List[MigrationSpec] = field(default_factory=list)

    def add(self, spec: MigrationSpec):
        if any(s.migration_id == spec.migration_id for s in self.specs):
            raise ValueError(f"duplicate migration id {spec.migration_id}")
        self.specs.append(spec)

    def plan(self, schema_id, source, destination):
        """Shortest chain of migrations from source to destination (breadth-first), or None."""
        if source == destination:
            return []
        frontier = [(source, [])]
        seen = {source}
        while frontier:
            cur, path = frontier.pop(0)
            for s in self.specs:
                if s.schema_id != schema_id or s.source_version != cur or s.destination_version in seen:
                    continue
                npath = path + [s]
                if s.destination_version == destination:
                    return npath
                seen.add(s.destination_version)
                frontier.append((s.destination_version, npath))
        return None

    def has_path(self, schema_id, source, destination):
        return self.plan(schema_id, source, destination) is not None


def _digest(obj) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


def _recovery_uuid(snapshot) -> str:
    return str(uuid.uuid5(RECOVERY_NS, "recovery:" + _digest(snapshot)))


def _iso(ts: _dt.datetime) -> str:
    return ts.astimezone(_dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _chain_id(ids):
    """Single migration keeps its id; a chain gets a combined MIG-CHAIN-* identifier."""
    if not ids:
        return "MIG-NONE"
    if len(ids) == 1:
        return ids[0]
    return "MIG-CHAIN-" + "-".join(m[len("MIG-"):] for m in ids)


def _record_for(result_status, migration_ids, record_id, schema_id, src, dst, mig_version,
                started, completed, validation_result, recovery_ref, changed, removed, transformed, lossy):
    return {
        "migration_id": _chain_id(migration_ids),
        "schema_id": schema_id,
        "source_version": src,
        "destination_version": dst,
        "migration_version": mig_version,
        "affected_record_ids": [record_id] if record_id else [],
        "migration_status": result_status,
        "started_at": _iso(started),
        "completed_at": _iso(completed) if completed else None,
        "validation_result": validation_result,
        "recovery_reference": recovery_ref,
        "changed_fields": changed,
        "removed_fields": removed,
        "transformed_values": transformed,
        "lossy_fields": lossy,
        "source_preserved": True,
    }


def migrate(record: dict, registry: MigrationRegistry, destination: str,
            validate: Callable[[dict], str], now: Optional[_dt.datetime] = None) -> dict:
    """Migrate a copy of `record` to `destination`. Returns {"status", "migrated", "source_snapshot", "migration_record"}.

    validate(record) must return an overall validation outcome string. A migrated copy is accepted
    only for VALID or VALID_WITH_WARNINGS.
    """
    started = now or _dt.datetime.now(_dt.timezone.utc)
    source_snapshot = copy.deepcopy(record)
    schema_id = record.get("schema_id")
    src = record.get("schema_version")
    record_id = record.get("id")
    recovery_ref = _recovery_uuid(source_snapshot)
    plan = registry.plan(schema_id, src, destination)
    if plan is None:
        rec = _record_for("FAILED", [], record_id, schema_id, src, destination, "0.1.0", started, started,
                          "NO_MIGRATION_PATH", recovery_ref, [], [], [], [])
        return {"status": "FAILED", "migrated": None, "source_snapshot": source_snapshot,
                "migration_record": rec, "reason": f"no migration path {src} -> {destination}"}
    working = copy.deepcopy(record)
    changed, removed, transformed, lossy, ids = [], [], [], [], []
    for spec in plan:
        before = copy.deepcopy(working)
        after = spec.transform(copy.deepcopy(working))
        ids.append(spec.migration_id)
        for k in sorted(set(before) | set(after)):
            if k not in after:
                removed.append(k)
            elif k not in before:
                changed.append(k)
            elif before[k] != after[k]:
                changed.append(k)
                transformed.append(k)
        lossy.extend(f for f in spec.lossy_fields if f not in lossy)
        working = after
        working["schema_version"] = spec.destination_version
    outcome = validate(working)
    completed = now or _dt.datetime.now(_dt.timezone.utc)
    if outcome not in (VALID, VALID_WITH_WARNINGS):
        rec = _record_for("FAILED", ids, record_id, schema_id, src, destination, plan[-1].migration_version,
                          started, completed, outcome, recovery_ref, changed, removed, transformed, lossy)
        return {"status": "FAILED", "migrated": None, "source_snapshot": source_snapshot,
                "migration_record": rec, "reason": f"migrated copy did not validate: {outcome}"}
    rec = _record_for("COMPLETED", ids, record_id, schema_id, src, destination, plan[-1].migration_version,
                      started, completed, outcome, recovery_ref, changed, removed, transformed, lossy)
    return {"status": "COMPLETED", "migrated": working, "source_snapshot": source_snapshot,
            "migration_record": rec, "reason": "migrated copy validated; source preserved unchanged"}


def rollback(result: dict, now: Optional[_dt.datetime] = None) -> dict:
    """Return the preserved source snapshot and a ROLLED_BACK migration record."""
    now = now or _dt.datetime.now(_dt.timezone.utc)
    rec = copy.deepcopy(result["migration_record"])
    rec["migration_status"] = "ROLLED_BACK"
    rec["completed_at"] = _iso(now)
    return {"record": copy.deepcopy(result["source_snapshot"]), "migration_record": rec}
