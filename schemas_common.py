"""Shared authoring helpers and reusable common definitions for MFX-DJ-SCHEMA-002.

These Python builders are an authoring convenience. The emitted JSON Schema
files under common/, schemas/, contracts/ and migrations/ are the authoritative
data-contract source.
"""

BASE = "https://schemas.mfx-dj.local"
DRAFT = "https://json-schema.org/draft/2020-12/schema"
VERSION = "0.1.0"

IDS = f"{BASE}/common/identifiers/{VERSION}"
TS = f"{BASE}/common/timestamps/{VERSION}"
VER = f"{BASE}/common/version/{VERSION}"
HASH = f"{BASE}/common/hash/{VERSION}"
LIFE = f"{BASE}/common/lifecycle/{VERSION}"
ENV = f"{BASE}/common/record-envelope/{VERSION}"
TIMING = f"{BASE}/common/timing/{VERSION}"
MIGREC = f"{BASE}/migrations/migration-record/{VERSION}"

UUID_PATTERN = r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
TS_PATTERN = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,9})?(Z|[+-]\d{2}:\d{2})$"
SEMVER_PATTERN = r"^(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)$"
SCHEMA_ID_PATTERN = r"^MFX-SCH-\d{3}$"
CONTRACT_ID_PATTERN = r"^MFX-CONTRACT-\d{3}$"
INTERFACE_ID_PATTERN = r"^MFX-API-\d{3}$"
MIME_PATTERN = r"^[a-z]+/[a-zA-Z0-9][a-zA-Z0-9.+-]*$"
FILENAME_PATTERN = r"^[^/\\\\\x00]+$"
HEX_PATTERN = r"^([0-9a-fA-F]{2})+$"
SHA256_VALUE_PATTERN = r"^[0-9a-f]{64}$"


def R(uri, name=None):
    return {"$ref": uri if name is None else f"{uri}#/$defs/{name}"}


def U():
    return R(IDS, "UUID")


def NU():
    return {"anyOf": [U(), {"type": "null"}]}


def TSV():
    return R(TS, "Timestamp")


def NULL(schema):
    return {"anyOf": [schema, {"type": "null"}]}


def S(min_len=None, max_len=None, pattern=None):
    d = {"type": "string"}
    if min_len is not None:
        d["minLength"] = min_len
    if max_len is not None:
        d["maxLength"] = max_len
    if pattern is not None:
        d["pattern"] = pattern
    return d


def E(*vals):
    return {"type": "string", "enum": list(vals)}


def I(lo=None, hi=None):
    d = {"type": "integer"}
    if lo is not None:
        d["minimum"] = lo
    if hi is not None:
        d["maximum"] = hi
    return d


def N(lo=None, hi=None, exclusive_lo=None):
    d = {"type": "number"}
    if lo is not None:
        d["minimum"] = lo
    if hi is not None:
        d["maximum"] = hi
    if exclusive_lo is not None:
        d["exclusiveMinimum"] = exclusive_lo
    return d


def B():
    return {"type": "boolean"}


def A(items, min_items=None, unique=False, max_items=None):
    d = {"type": "array", "items": items}
    if min_items is not None:
        d["minItems"] = min_items
    if max_items is not None:
        d["maxItems"] = max_items
    if unique:
        d["uniqueItems"] = True
    return d


def O(props, req=(), closed=False):
    d = {"type": "object", "properties": props, "required": list(req)}
    if closed:
        d["additionalProperties"] = False
    return d


def OBJ():
    return {"type": "object"}


def HASHREF():
    return R(HASH, "ContentHash")


# ---------------------------------------------------------------- common docs

def doc(kind, slug, title, description, body, extra=None):
    d = {
        "$schema": DRAFT,
        "$id": f"{BASE}/{kind}/{slug}/{VERSION}",
        "title": title,
        "description": description,
        "x-mfx-schema-version": VERSION,
        "x-mfx-kind": kind,
    }
    d.update(body)
    if extra:
        d.update(extra)
    return d


SHARED_LIFECYCLE = ["DRAFT", "ACTIVE", "ARCHIVED", "SUPERSEDED", "DELETED_PENDING", "DELETED"]
PRESERVATION_STATUSES = ["PROPOSED", "REGISTERED", "HASHED", "VERIFIED", "PRESERVED", "ARCHIVED", "MISSING", "CORRUPTED", "QUARANTINED"]
INTEGRITY_STATUSES = ["NOT_CHECKED", "VERIFIED", "MISMATCH", "MISSING", "UNREADABLE", "INCOMPLETE", "UNSUPPORTED"]
AVAILABILITY_STATUSES = ["AVAILABLE", "MISSING", "UNREADABLE", "OFFLINE", "UNKNOWN"]
PERMISSION_CATEGORIES = ["PROJECT_READ", "PROJECT_MODIFY", "ASSET_READ", "ASSET_CREATE", "AUDIO_RECORD", "AI_EXECUTE",
                         "VOICE_MODEL_ACCESS", "EXPORT", "SHARE", "DELETE", "RESTORE"]
AUDIO_SYNC = ["LOCKED", "UNLOCKED", "DRIFTING", "UNAVAILABLE"]
SAMPLE_RATES_MIN_MAX = (8000, 384000)


def common_documents():
    docs = {}
    docs["common/identifiers.schema.json"] = doc(
        "common", "identifiers", "MFX Shared Identifiers",
        "Canonical identifier types. UUID is the only identifier representation for record identities; "
        "UserId is UUID or identity-provider subject; ModelId is string.",
        {"type": "object", "$defs": {
            "UUID": {"type": "string", "pattern": UUID_PATTERN, "description": "RFC 4122 UUID textual form."},
            "NullableUUID": {"anyOf": [R(IDS, "UUID"), {"type": "null"}]},
            "UserId": {"type": "string", "minLength": 1, "maxLength": 128},
            "ModelId": {"type": "string", "minLength": 1, "maxLength": 128},
            **{k: R(IDS, "UUID") for k in [
                "ProjectId", "AssetId", "RevisionId", "TrackId", "EventId", "OperationId", "JobId", "DeviceId",
                "SessionId", "PluginId", "TransformationId", "AuthorizationId", "TimelineId", "ChannelId",
                "InstrumentId", "VocalSessionId", "PreservationId", "AudioClockId", "SyncId", "ConflictId"]},
        }})
    docs["common/timestamps.schema.json"] = doc(
        "common", "timestamps", "MFX Shared Timestamps",
        "ISO 8601 UTC-offset timestamps. Timezone designator is mandatory. Calendar validity is checked by the semantic validator.",
        {"type": "object", "$defs": {
            "Timestamp": {"type": "string", "pattern": TS_PATTERN, "description": "e.g. 2026-12-11T12:00:00Z"},
            "NullableTimestamp": {"anyOf": [{"$ref": "#/$defs/Timestamp"}, {"type": "null"}]},
        }})
    docs["common/version.schema.json"] = doc(
        "common", "version", "MFX Semantic Version",
        "MAJOR.MINOR.PATCH version strings. Schema, interface, project revision, artifact, application, component, plugin and model versions are independent identities.",
        {"type": "object", "$defs": {
            "Version": {"type": "string", "pattern": SEMVER_PATTERN},
            "SchemaId": {"type": "string", "pattern": SCHEMA_ID_PATTERN},
            "ContractId": {"type": "string", "pattern": CONTRACT_ID_PATTERN},
            "InterfaceId": {"type": "string", "pattern": INTERFACE_ID_PATTERN},
        }})
    docs["common/hash.schema.json"] = doc(
        "common", "hash", "MFX Content Hash",
        "Content hash object. SHA-256 is the only algorithm with defined digest format in version 0.1.0. "
        "Other algorithm names are structurally accepted and reported as UNSUPPORTED by the integrity layer.",
        {"type": "object", "$defs": {
            "ContentHash": {
                "type": "object",
                "properties": {
                    "algorithm": {"type": "string", "minLength": 1, "maxLength": 32},
                    "value": {"type": "string", "minLength": 1},
                    "encoding": {"const": "hex"},
                },
                "required": ["algorithm", "value", "encoding"],
                "additionalProperties": False,
                "if": {"properties": {"algorithm": {"const": "SHA-256"}}, "required": ["algorithm"]},
                "then": {"properties": {"value": {"type": "string", "pattern": SHA256_VALUE_PATTERN}}},
            },
            "Sha256Digest": {"type": "string", "pattern": SHA256_VALUE_PATTERN},
        }})
    docs["common/lifecycle.schema.json"] = doc(
        "common", "lifecycle", "MFX Lifecycle",
        "Shared lifecycle and status vocabularies. Families may define specialised lifecycle states that refine the envelope's lifecycle_status string.",
        {"type": "object", "$defs": {
            "LifecycleStatus": {"type": "string", "enum": SHARED_LIFECYCLE},
            "PreservationStatus": {"type": "string", "enum": PRESERVATION_STATUSES},
            "IntegrityStatus": {"type": "string", "enum": INTEGRITY_STATUSES},
            "AvailabilityStatus": {"type": "string", "enum": AVAILABILITY_STATUSES},
            "PermissionCategory": {"type": "string", "enum": PERMISSION_CATEGORIES},
            "AudioSynchronizationState": {"type": "string", "enum": AUDIO_SYNC},
        }})
    docs["common/record-envelope.schema.json"] = doc(
        "common", "record-envelope", "MFX Universal Record Envelope",
        "Universal envelope for persistent records. id is the canonical record identity. Family identifiers (project_id, asset_id, "
        "timeline_id, preservation_id) are aliases only where the architecture defines them, and must equal id (semantic validator). "
        "lifecycle_status is a string here; each family constrains it to its allowed state set.",
        {"type": "object",
         "properties": {
             "id": R(IDS, "UUID"),
             "record_type": {"type": "string", "pattern": "^[A-Z][A-Z0-9_]*$"},
             "schema_id": R(VER, "SchemaId"),
             "schema_version": R(VER, "Version"),
             "owner_id": R(IDS, "UserId"),
             "created_at": R(TS, "Timestamp"),
             "updated_at": R(TS, "Timestamp"),
             "revision_id": R(IDS, "UUID"),
             "lifecycle_status": {"type": "string", "minLength": 1},
             "metadata": {"type": "object"},
         },
         "required": ["id", "record_type", "schema_id", "schema_version", "owner_id", "created_at", "updated_at", "lifecycle_status"],
         "additionalProperties": True})
    docs["common/timing.schema.json"] = doc(
        "common", "timing", "MFX Timing Primitives",
        "Exact timing primitives. Audio positions are integer samples scoped to an audio_clock_id and sample_rate. Musical positions are integer MFX_TICKS "
        "at a declared ticks-per-quarter-note (PPQ). No floating-point time values are defined. Conversion rules are in mfx/timing.py and the timing specification in reports/.",
        {"type": "object", "$defs": {
            "SampleRate": {"type": "integer", "minimum": SAMPLE_RATES_MIN_MAX[0], "maximum": SAMPLE_RATES_MIN_MAX[1]},
            "SamplePosition": {"type": "integer", "minimum": 0},
            "MfxTicks": {"type": "integer", "minimum": 0, "description": "Integer ticks at the declared PPQ."},
            "Ppq": {"type": "integer", "minimum": 1, "maximum": 65535},
            "AudioPosition": {
                "type": "object",
                "properties": {
                    "audio_clock_id": R(IDS, "UUID"),
                    "sample_rate": {"$ref": "#/$defs/SampleRate"},
                    "sample_position": {"$ref": "#/$defs/SamplePosition"},
                },
                "required": ["audio_clock_id", "sample_rate", "sample_position"],
                "additionalProperties": False,
                "description": "Sample position is meaningful only within audio_clock_id and sample_rate.",
            },
            "TempoMapEntry": {
                "type": "object",
                "properties": {"start_tick": {"$ref": "#/$defs/MfxTicks"},
                               "microseconds_per_quarter": {"type": "integer", "minimum": 1}},
                "required": ["start_tick", "microseconds_per_quarter"],
                "additionalProperties": False,
            },
            "TimeSignatureEntry": {
                "type": "object",
                "properties": {"start_tick": {"$ref": "#/$defs/MfxTicks"},
                               "numerator": {"type": "integer", "minimum": 1, "maximum": 64},
                               "denominator": {"type": "integer", "enum": [1, 2, 4, 8, 16, 32, 64]}},
                "required": ["start_tick", "numerator", "denominator"],
                "additionalProperties": False,
            },
            "RoundingPolicy": {"type": "string", "enum": ["HALF_UP", "HALF_EVEN", "FLOOR", "CEILING"]},
            "ConversionSpec": {
                "type": "object",
                "properties": {
                    "sample_rate": {"$ref": "#/$defs/SampleRate"},
                    "ppq": {"$ref": "#/$defs/Ppq"},
                    "tempo_map_version": {"type": "integer", "minimum": 1},
                    "rounding_policy": {"$ref": "#/$defs/RoundingPolicy"},
                },
                "required": ["sample_rate", "ppq", "tempo_map_version", "rounding_policy"],
                "additionalProperties": False,
            },
        }})
    return docs


def envelope_props_ref():
    return {"$ref": ENV}
