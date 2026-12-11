"""Schema document checks: Draft 2020-12 meta-validity, $ref resolution, ownership, and coverage."""
import json
import re

import pytest
from jsonschema import Draft202012Validator
from referencing import Resource
from referencing.jsonschema import DRAFT202012

from mfx.registry import SchemaRegistry

OWNERSHIP_001_SECTION_7 = {
    "MFX-SCH-001": "MFX-PROJECT", "MFX-SCH-002": "MFX-CORE", "MFX-SCH-003": "MFX-ARTIFACT-REGISTRY",
    "MFX-SCH-004": "MFX-AUDIO", "MFX-SCH-005": "MFX-DECK", "MFX-SCH-006": "MFX-MIX",
    "MFX-SCH-007": "MFX-BEAT", "MFX-SCH-008": "MFX-TIMELINE", "MFX-SCH-009": "MFX-MIDI",
    "MFX-SCH-010": "MFX-PAD-SEQUENCER", "MFX-SCH-011": "MFX-INSTRUMENTS", "MFX-SCH-012": "MFX-VOICE-STUDIO",
    "MFX-SCH-013": "MFX-AI-DIRECTOR", "MFX-SCH-014": "MFX-FX", "MFX-SCH-015": "MFX-PLUGIN",
    "MFX-SCH-016": "MFX-RENDER-API", "MFX-SCH-017": "MFX-PRESERVE", "MFX-SCH-018": "MFX-SYNC-API",
}
RECORD_TYPES = {
    "AI_OPERATION", "ASSET", "AUDIO_CHANNEL", "AUDIO_DEVICE", "AUDIO_TIMING", "BEAT_PAD_CONFIGURATION", "DECK",
    "EFFECTS_CHAIN", "INSTRUMENT", "MIDI_SEQUENCE", "MIXER", "MUSIC_ANALYSIS", "PLUGIN", "PRESERVATION_RECORD",
    "PROJECT", "PROJECT_REVISION", "RENDER_JOB", "SYNCHRONIZATION_RECORD", "SYNC_CONFLICT", "TIMELINE",
    "TRANSFORMATION_RECORD", "USER_OWNERSHIP", "VOCAL_SESSION", "VOICE_MODEL_AUTHORIZATION",
}


def _all_docs(registry):
    return list(registry.docs.items())


def _walk_refs(node):
    if isinstance(node, dict):
        for k, v in node.items():
            if k == "$ref" and isinstance(v, str):
                yield v
            else:
                yield from _walk_refs(v)
    elif isinstance(node, list):
        for x in node:
            yield from _walk_refs(x)


def test_document_count(registry):
    assert len(registry.docs) == 44          # 7 common + 18 families + 18 contracts + 1 migration record
    assert len(registry.family_by_schema_id) == 18
    assert len(registry.contract_by_id) == 18


def test_every_document_is_valid_draft_2020_12(registry):
    for uri, doc in _all_docs(registry):
        assert doc["$schema"] == "https://json-schema.org/draft/2020-12/schema", uri
        Draft202012Validator.check_schema(doc)


def test_every_document_namespace(registry):
    for uri in registry.docs:
        assert uri.startswith("https://schemas.mfx-dj.local/"), uri


def test_every_reference_resolves_offline(registry):
    unresolved = []
    for uri, doc in _all_docs(registry):
        resolver = registry.referencing.resolver(uri)
        for ref in set(_walk_refs(doc)):
            try:
                resolver.lookup(ref)
            except Exception as exc:  # noqa: BLE001 - record every failure
                unresolved.append((uri, ref, type(exc).__name__))
    assert unresolved == []


def test_family_owners_match_ownership_registry(registry):
    got = {}
    for uri, doc in registry.docs.items():
        if "x-mfx-schema-id" in doc:
            got[doc["x-mfx-schema-id"]] = doc["x-mfx-owner"]
    for sid, owner in OWNERSHIP_001_SECTION_7.items():
        assert got[sid] == owner, sid


def test_render_and_sync_ownership_conflicts_are_flagged(registry):
    by_id = {d["x-mfx-schema-id"]: d for d in registry.docs.values() if "x-mfx-schema-id" in d}
    assert by_id["MFX-SCH-016"]["x-mfx-owner-status"] == "CONFLICT_UNRESOLVED"
    assert by_id["MFX-SCH-018"]["x-mfx-owner-status"] == "CONFLICT_UNRESOLVED"


def test_record_type_coverage(registry):
    assert set(registry.family_by_record_type) == RECORD_TYPES


def test_record_type_names_are_unique_across_families(registry):
    seen = {}
    for uri, doc in registry.docs.items():
        for rt in doc.get("x-mfx-record-types", []):
            assert rt not in seen, (rt, seen.get(rt), uri)
            seen[rt] = uri


def test_every_family_declares_properties(registry):
    for uri, doc in registry.docs.items():
        if "x-mfx-schema-id" in doc:
            assert "properties" in doc, uri


def test_common_documents_present(registry):
    names = {u.rsplit("/", 2)[-2] for u in registry.docs if "/common/" in u}
    assert {"identifiers", "timestamps", "version", "hash", "record-envelope", "lifecycle", "timing"} <= names


def test_envelope_identity_is_canonical(registry):
    env = registry.docs[registry.envelope_uri]
    assert "id" in env["required"]
    assert "UUID" in json.dumps(env["properties"]["id"])
    assert "record_type" in env["required"] and "schema_version" in env["required"]


def test_every_family_declares_its_version(registry):
    for uri, doc in registry.docs.items():
        if "x-mfx-schema-id" in doc:
            assert doc["x-mfx-schema-version"] == "0.1.0", uri


def test_family_schema_ids_are_unique(registry):
    ids = [d["x-mfx-schema-id"] for d in registry.docs.values() if "x-mfx-schema-id" in d]
    assert len(ids) == len(set(ids)) == 18


def test_families_reuse_common_identifier_definitions(registry):
    # A family must reference common identifiers, not redefine UUID inline.
    uuid_inline = re.compile(r"\[0-9a-fA-F\]\{8\}-")
    for uri, doc in registry.docs.items():
        if "x-mfx-schema-id" in doc:
            text = json.dumps({k: v for k, v in doc.items() if k != "$defs"})
            assert not uuid_inline.search(text), uri
