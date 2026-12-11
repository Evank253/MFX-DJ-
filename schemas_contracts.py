"""Builders for the 18 shared interface payload contracts (MFX-CONTRACT-001 .. 018)
and the migration-record support schema.
"""
from schemas_common import *  # noqa: F401,F403
from schemas_common import R, U, NU, NULL, S, E, I, N, B, A, O, OBJ, HASHREF, TSV, IDS, TS, TIMING, HASH, LIFE, ENV, VER, BASE, DRAFT, VERSION, PERMISSION_CATEGORIES, MIGREC

FAM = lambda slug: f"{BASE}/schemas/{slug}/{VERSION}"  # noqa: E731
CON = lambda slug: f"{BASE}/contracts/{slug}/{VERSION}"  # noqa: E731
LC = R(LIFE, "LifecycleStatus")
PERM = R(LIFE, "PermissionCategory")
USER = R(IDS, "UserId")
INTERFACE_ID = R(VER, "InterfaceId")


def contract(cid, slug, title, description, required, optional, error_behavior, compatibility, body, extra_allof=None):
    d = {
        "$schema": DRAFT,
        "$id": CON(slug),
        "title": title,
        "description": description,
        "x-mfx-contract-id": cid,
        "x-mfx-contract-version": VERSION,
        "x-mfx-steward": CONTRACT_STEWARD[cid],
        "x-mfx-description": description,
        "x-mfx-required-properties": required,
        "x-mfx-optional-properties": optional,
        "x-mfx-error-behavior": error_behavior,
        "x-mfx-compatibility": compatibility,
        "x-mfx-examples": {"valid": f"fixtures/valid/contracts/{slug}.json", "invalid": f"fixtures/invalid/contracts/{slug}.json"},
        "type": "object",
    }
    d.update(body)
    if extra_allof:
        d["allOf"] = extra_allof
    return d


CONTRACT_STEWARD = {
    "MFX-CONTRACT-001": "MFX-CORE", "MFX-CONTRACT-002": "MFX-CORE", "MFX-CONTRACT-003": "MFX-CORE",
    "MFX-CONTRACT-004": "MFX-CORE", "MFX-CONTRACT-005": "MFX-CORE", "MFX-CONTRACT-006": "MFX-CORE",
    "MFX-CONTRACT-007": "MFX-AUDIO", "MFX-CONTRACT-008": "MFX-AUDIO", "MFX-CONTRACT-009": "MFX-AUDIO",
    "MFX-CONTRACT-010": "MFX-PROJECT", "MFX-CONTRACT-011": "MFX-ARTIFACT-REGISTRY", "MFX-CONTRACT-012": "MFX-PRESERVE",
    "MFX-CONTRACT-013": "MFX-TIMELINE", "MFX-CONTRACT-014": "MFX-CORE (provisional; RENDER-API steward per INTERFACE-002 section 3)", "MFX-CONTRACT-015": "MFX-AI-DIRECTOR",
    "MFX-CONTRACT-016": "MFX-PLUGIN", "MFX-CONTRACT-017": "MFX-CORE (provisional; not assigned in INTERFACE-002)", "MFX-CONTRACT-018": "UNRESOLVED (MFX-SYNC-API per OWNERSHIP-001 section 7; not registered in INTERFACE-002)",
}
COMPAT = "Additive optional properties are MINOR changes. Removing or retyping required properties is MAJOR. Unknown properties are preserved and reported."


def build_contracts():
    out = {}
    # 001 Universal request
    out["contracts/universal-request.schema.json"] = contract(
        "MFX-CONTRACT-001", "universal-request", "MFX-CONTRACT-001 Universal Request",
        "Universal request envelope for all interface operations.",
        ["request_id", "interface_id", "interface_version", "operation", "requester_id", "correlation_id", "timestamp", "payload"],
        ["project_id", "session_id", "authorization_context", "idempotency_key"],
        "Malformed requests are rejected with a MFX-CONTRACT-003 structured error; no state change occurs.", COMPAT,
        {"properties": {
            "request_id": U(), "interface_id": INTERFACE_ID, "interface_version": R(VER, "Version"),
            "operation": S(1, 128, r"^[a-z][a-z0-9_]*$"), "requester_id": USER, "correlation_id": U(),
            "timestamp": TSV(), "payload": OBJ(), "project_id": U(), "session_id": U(),
            "authorization_context": OBJ(), "idempotency_key": S(1, 128)},
         "required": ["request_id", "interface_id", "interface_version", "operation", "requester_id", "correlation_id", "timestamp", "payload"]})
    # 002 Universal response
    out["contracts/universal-response.schema.json"] = contract(
        "MFX-CONTRACT-002", "universal-response", "MFX-CONTRACT-002 Universal Response",
        "Universal response envelope. ACCEPTED does not mean COMPLETED.",
        ["request_id", "status", "timestamp", "correlation_id"], ["result", "error", "job_id"],
        "FAILED and REJECTED responses must carry an error object.", COMPAT,
        {"properties": {
            "request_id": U(), "status": E("ACCEPTED", "COMPLETED", "REJECTED", "FAILED", "PENDING", "PARTIAL", "CANCELLED"),
            "timestamp": TSV(), "correlation_id": U(), "result": OBJ(),
            "error": R(CON("structured-error"), None), "job_id": U()},
         "required": ["request_id", "status", "timestamp", "correlation_id"]},
        extra_allof=[{"if": {"properties": {"status": {"enum": ["FAILED", "REJECTED"]}}, "required": ["status"]},
                      "then": {"required": ["error"]}},
                     {"if": {"properties": {"status": {"const": "COMPLETED"}}, "required": ["status"]},
                      "then": {"not": {"required": ["error"]}}}])
    # 003 Structured error
    out["contracts/structured-error.schema.json"] = contract(
        "MFX-CONTRACT-003", "structured-error", "MFX-CONTRACT-003 Structured Error",
        "Structured error record required by every interface.",
        ["error_id", "error_code", "category", "originating_interface", "originating_component", "operation", "timestamp",
         "recoverable", "retry_allowed", "diagnostic_reference"], [],
        "Errors are themselves contract-validated. retry_allowed=true requires recoverable=true.", COMPAT,
        {"properties": {
            "error_id": U(), "error_code": S(3, 64, r"^[A-Z][A-Z0-9_]+$"),
            "category": E("INVALID_INPUT", "INVALID_STATE", "UNAUTHORIZED", "FORBIDDEN", "NOT_FOUND", "RESOURCE_UNAVAILABLE",
                          "DEPENDENCY_FAILURE", "TIMEOUT", "CONFLICT", "INTEGRITY_FAILURE", "INCOMPATIBLE_VERSION",
                          "UNSUPPORTED_OPERATION", "PROCESSING_FAILURE", "INTERNAL_FAILURE"),
            "originating_interface": INTERFACE_ID, "originating_component": S(1, 128), "operation": S(1, 128),
            "timestamp": TSV(), "recoverable": B(), "retry_allowed": B(), "diagnostic_reference": S(1, 256)},
         "required": ["error_id", "error_code", "category", "originating_interface", "originating_component", "operation",
                      "timestamp", "recoverable", "retry_allowed", "diagnostic_reference"]},
        extra_allof=[{"if": {"properties": {"retry_allowed": {"const": True}}, "required": ["retry_allowed"]},
                      "then": {"properties": {"recoverable": {"const": True}}}}])
    # 004 Event
    out["contracts/event.schema.json"] = contract(
        "MFX-CONTRACT-004", "event", "MFX-CONTRACT-004 Event Envelope",
        "Event envelope published on MFX-API-002 EVENT-BUS.",
        ["event_id", "event_type", "event_version", "source_component", "timestamp", "correlation_id", "payload"],
        ["destination_component", "project_id", "session_id", "causation_id", "authorization_context"],
        "Events that fail validation are rejected at publication and recorded as a structured error.", COMPAT,
        {"properties": {
            "event_id": U(), "event_type": S(1, 128, r"^[A-Z][A-Z0-9_.]*$"), "event_version": R(VER, "Version"),
            "source_component": S(1, 128), "destination_component": S(1, 128), "timestamp": TSV(),
            "correlation_id": U(), "causation_id": U(), "project_id": U(), "session_id": U(),
            "authorization_context": OBJ(), "payload": OBJ()},
         "required": ["event_id", "event_type", "event_version", "source_component", "timestamp", "correlation_id", "payload"]})
    # 005 Authorization request
    out["contracts/authorization-request.schema.json"] = contract(
        "MFX-CONTRACT-005", "authorization-request", "MFX-CONTRACT-005 Authorization Request",
        "Request for an authorization decision. Schema validity of a request is not authorization.",
        ["authorization_request_id", "requester_id", "requesting_component", "operation", "target_resource", "target_resource_id",
         "project_id", "requested_scope", "policy_version", "timestamp", "context"], [],
        "Authorization requests that cannot be evaluated fail closed (BLOCKED).", COMPAT,
        {"properties": {
            "authorization_request_id": U(), "requester_id": USER, "requesting_component": S(1, 128), "operation": S(1, 128),
            "target_resource": E("PROJECT", "ASSET", "TIMELINE", "RENDER_JOB", "AI_OPERATION", "VOICE_MODEL", "PLUGIN",
                                 "PRESERVATION_RECORD", "SYNCHRONIZATION_RECORD"),
            "target_resource_id": U(), "project_id": U(),
            "requested_scope": A(PERM, min_items=1, unique=True), "policy_version": R(VER, "Version"),
            "timestamp": TSV(), "context": OBJ()},
         "required": ["authorization_request_id", "requester_id", "requesting_component", "operation", "target_resource",
                      "target_resource_id", "project_id", "requested_scope", "policy_version", "timestamp", "context"]})
    # 006 Authorization decision
    out["contracts/authorization-decision.schema.json"] = contract(
        "MFX-CONTRACT-006", "authorization-decision", "MFX-CONTRACT-006 Authorization Decision",
        "Authorization decision record. Only an APPROVED, unexpired, unrevoked decision with matching scope authorizes execution.",
        ["authorization_id", "decision", "decision_scope", "requester_id", "operation", "target_resource", "policy_version",
         "decision_timestamp", "expiration", "revocation_status"], ["authorization_request_id"],
        "Expired, revoked, denied or invalid decisions block execution (BLOCKED).", COMPAT,
        {"properties": {
            "authorization_id": U(), "authorization_request_id": U(),
            "decision": E("PENDING", "APPROVED", "DENIED", "REVOKED", "EXPIRED", "INVALID"),
            "decision_scope": A(PERM, unique=True), "requester_id": USER, "operation": S(1, 128),
            "target_resource": S(1, 128), "policy_version": R(VER, "Version"), "decision_timestamp": TSV(),
            "expiration": NULL(TSV()), "revocation_status": E("ACTIVE", "REVOKED")},
         "required": ["authorization_id", "decision", "decision_scope", "requester_id", "operation", "target_resource",
                      "policy_version", "decision_timestamp", "expiration", "revocation_status"]},
        extra_allof=[{"if": {"properties": {"decision": {"const": "APPROVED"}}, "required": ["decision"]},
                      "then": {"required": ["expiration"], "properties": {"expiration": TSV(), "revocation_status": {"const": "ACTIVE"},
                                                                          "decision_scope": {"minItems": 1}}}}])
    # 007 Audio device configuration
    out["contracts/audio-device-config.schema.json"] = contract(
        "MFX-CONTRACT-007", "audio-device-config", "MFX-CONTRACT-007 Audio Device Configuration",
        "Audio device configuration payload. Reuses the AUDIO_DEVICE record body from MFX-SCH-004.",
        ["record_type", "device_id", "device_name", "device_type", "supported_sample_rates", "supported_channel_counts",
         "supported_formats", "current_configuration", "device_status", "capability_profile", "lifecycle_status", "id"],
        ["manufacturer"],
        "Sample rates unsupported by the device are rejected (INVALID_INPUT).", COMPAT,
        {"allOf": [{"$ref": FAM("audio") + "#/$defs/AudioDeviceBody"}],
         "required": ["id", "record_type"]})
    # 008 Audio channel configuration
    out["contracts/audio-channel-config.schema.json"] = contract(
        "MFX-CONTRACT-008", "audio-channel-config", "MFX-CONTRACT-008 Audio Channel Configuration",
        "Audio channel configuration payload. Reuses the AUDIO_CHANNEL record body from MFX-SCH-004.",
        ["record_type", "channel_id", "project_id", "channel_type", "input_routes", "output_routes", "gain", "volume", "mute",
         "solo", "channel_status", "lifecycle_status", "id"], ["source_asset_id", "processing_chain_id"],
        "Routing graphs with self-loops are rejected (INVALID_INPUT).", COMPAT,
        {"allOf": [{"$ref": FAM("audio") + "#/$defs/AudioChannelBody"}], "required": ["id", "record_type"]})
    # 009 Audio timing reference
    out["contracts/audio-timing-reference.schema.json"] = contract(
        "MFX-CONTRACT-009", "audio-timing-reference", "MFX-CONTRACT-009 Audio Timing Reference",
        "Audio timing reference. Positions are integer samples within audio_clock_id and sample_rate; no implicit cross-clock arithmetic.",
        ["record_type", "id", "audio_clock_id", "sample_position", "sample_rate", "buffer_position", "playback_position",
         "processing_latency_samples", "timestamp", "synchronization_state", "lifecycle_status"], [],
        "Timing references lacking a clock domain are rejected (INVALID_INPUT).", COMPAT,
        {"allOf": [{"$ref": FAM("audio") + "#/$defs/AudioTimingBody"}], "required": ["id", "record_type"]})
    # 010 Project operation
    out["contracts/project-operation.schema.json"] = contract(
        "MFX-CONTRACT-010", "project-operation", "MFX-CONTRACT-010 Project Operation",
        "Project operation request. Revision-creating operations require an idempotency key.",
        ["operation", "project_id", "base_revision_id", "requested_changes"], ["idempotency_key"],
        "Revision conflicts return CONFLICT; repeated idempotency keys must not create duplicate revisions.", COMPAT,
        {"properties": {
            "operation": E("CREATE_PROJECT", "UPDATE_PROJECT", "CREATE_REVISION", "ARCHIVE_PROJECT", "REQUEST_PROJECT_DELETION", "RESTORE_PROJECT"),
            "project_id": U(), "base_revision_id": NULL(U()), "requested_changes": OBJ(), "idempotency_key": S(1, 128)},
         "required": ["operation", "project_id", "base_revision_id", "requested_changes"]},
        extra_allof=[{"if": {"properties": {"operation": {"const": "CREATE_REVISION"}}, "required": ["operation"]},
                      "then": {"required": ["idempotency_key"]}}])
    # 011 Asset registration
    out["contracts/asset-registration.schema.json"] = contract(
        "MFX-CONTRACT-011", "asset-registration", "MFX-CONTRACT-011 Asset Registration",
        "Asset registration request. ORIGINAL assets have no source assets; DERIVED and RENDERED assets must declare lineage.",
        ["asset_candidate", "project_id", "owner_id", "revision_id", "idempotency_key"], [],
        "Registration with an unavailable or mismatching hash is rejected (INTEGRITY_FAILURE).", COMPAT,
        {"properties": {
            "asset_candidate": {"type": "object", "properties": {
                "asset_type": E("AUDIO", "VIDEO", "STEM", "SAMPLE", "MIDI", "VOCAL", "BEAT_PATTERN", "INSTRUMENT_PRESET",
                                "EFFECT_PRESET", "PROJECT", "RENDER", "AI_ARTIFACT", "VISUAL", "OTHER"),
                "media_type": S(3, 128), "filename": S(1, 255), "content_hash": HASHREF(), "hash_algorithm": S(1, 32),
                "size_bytes": I(0), "storage_reference": S(1, 2048),
                "source_classification": E("ORIGINAL", "DERIVED", "GENERATED", "CONFIGURATION", "RENDERED", "REFERENCE"),
                "source_asset_ids": A(U(), unique=True)},
                "required": ["asset_type", "media_type", "filename", "content_hash", "hash_algorithm", "size_bytes",
                             "storage_reference", "source_classification", "source_asset_ids"]},
            "project_id": U(), "owner_id": USER, "revision_id": U(), "idempotency_key": S(1, 128)},
         "required": ["asset_candidate", "project_id", "owner_id", "revision_id", "idempotency_key"]},
        extra_allof=[{"if": {"properties": {"asset_candidate": {"properties": {"source_classification": {"const": "ORIGINAL"}},
                                                                  "required": ["source_classification"]}},
                             "required": ["asset_candidate"]},
                      "then": {"properties": {"asset_candidate": {"properties": {"source_asset_ids": {"maxItems": 0}}}}}}])
    # 012 Preservation operation
    out["contracts/preservation-operation.schema.json"] = contract(
        "MFX-CONTRACT-012", "preservation-operation", "MFX-CONTRACT-012 Preservation Operation",
        "Preservation operation request. Operation names follow MFX-API-008 (MFX-DJ-INTERFACE-002 section 8.3).",
        ["operation", "project_id", "requester_id", "request_parameters"], ["artifact_id", "revision_id", "idempotency_key"],
        "Preservation mismatches are reported as INTEGRITY_FAILURE and must not overwrite valid source revisions.", COMPAT,
        {"properties": {
            "operation": E("create_checkpoint", "create_revision", "get_revision", "compare_revisions", "register_transformation",
                           "verify_integrity", "create_manifest", "validate_manifest", "inventory_dependencies",
                           "reconstruct_project", "recover_project", "archive_artifact", "request_deletion"),
            "project_id": U(), "requester_id": USER, "artifact_id": U(), "revision_id": U(),
            "request_parameters": OBJ(), "idempotency_key": S(1, 128)},
         "required": ["operation", "project_id", "requester_id", "request_parameters"]})
    # 013 Timeline event
    out["contracts/timeline-event.schema.json"] = contract(
        "MFX-CONTRACT-013", "timeline-event", "MFX-CONTRACT-013 Timeline Event",
        "Timeline event payload. Uses integer MFX_TICKS canonical positions.",
        ["event_id", "track_id", "event_type", "start_ticks", "end_ticks", "time_representation", "revision_id"],
        ["source_position", "source_asset_id", "processing_reference"],
        "Events with end before start are rejected (INVALID_INPUT).", COMPAT,
        {"$ref": FAM("timeline") + "#/$defs/TimelineEvent"})
    # 014 Render job request
    out["contracts/render-job-request.schema.json"] = contract(
        "MFX-CONTRACT-014", "render-job-request", "MFX-CONTRACT-014 Render Job Request",
        "Request to create a render job. Requires an authorization_id; output is not present until COMPLETED.",
        ["project_id", "source_revision_id", "source_asset_ids", "render_type", "output_format", "sample_rate", "bit_depth",
         "channel_configuration", "processing_configuration", "requester_id", "authorization_id"],
        ["idempotency_key"], "Requests referencing unavailable source assets are rejected or returned PARTIAL with explicit missing references.", COMPAT,
        {"properties": {
            "project_id": U(), "source_revision_id": U(), "source_asset_ids": A(U(), min_items=1, unique=True),
            "render_type": E("AUDIO", "STEMS", "MASTER", "VOCAL", "VIDEO", "VISUAL", "ALTERNATE_MIX", "PREVIEW"),
            "output_format": S(1, 32, r"^[a-z0-9]+$"), "sample_rate": R(TIMING, "SampleRate"),
            "bit_depth": NULL({"type": "integer", "enum": [16, 24, 32]}),
            "channel_configuration": O({"channel_count": I(1, 64), "channel_layout": S(1, 64)}, ["channel_count"]),
            "processing_configuration": OBJ(), "requester_id": USER, "authorization_id": U(), "idempotency_key": S(1, 128)},
         "required": ["project_id", "source_revision_id", "source_asset_ids", "render_type", "output_format", "sample_rate",
                      "bit_depth", "channel_configuration", "processing_configuration", "requester_id", "authorization_id"]})
    # 015 AI operation request
    out["contracts/ai-operation-request.schema.json"] = contract(
        "MFX-CONTRACT-015", "ai-operation-request", "MFX-CONTRACT-015 AI Operation Request",
        "AI operation request. Consequential requested actions require an authorization reference.",
        ["project_id", "requester_id", "provider_id", "model_id", "model_version", "task_type", "input_references", "requested_actions",
         "authorization_reference"], ["idempotency_key"],
        "Requests with consequential actions but no authorization are rejected (UNAUTHORIZED). Credentials are rejected.", COMPAT,
        {"properties": {
            "project_id": U(), "requester_id": USER, "provider_id": S(1, 128), "model_id": R(IDS, "ModelId"),
            "model_version": R(VER, "Version"),
            "task_type": E("PROMPT_TO_MIX", "AI_DJ", "PRODUCER", "ARRANGER", "REMIX", "STEMS", "VOCAL", "MASTERING", "ANALYSIS"),
            "input_references": A(O({"reference_type": S(1, 64), "reference_id": U()}, ["reference_type", "reference_id"])),
            "requested_actions": A(O({"action_id": U(), "action_type": S(1, 64), "target_id": U(), "consequential": B()},
                                     ["action_id", "action_type", "target_id", "consequential"])),
            "authorization_reference": NULL(U()), "idempotency_key": S(1, 128)},
         "required": ["project_id", "requester_id", "provider_id", "model_id", "model_version", "task_type", "input_references",
                      "requested_actions", "authorization_reference"]},
        extra_allof=[{"if": {"properties": {"requested_actions": {"contains": {"properties": {"consequential": {"const": True}},
                                                                             "required": ["consequential"]}}},
                             "required": ["requested_actions"]},
                      "then": {"properties": {"authorization_reference": U()}}}])
    # 016 Plugin manifest
    out["contracts/plugin-manifest.schema.json"] = contract(
        "MFX-CONTRACT-016", "plugin-manifest", "MFX-CONTRACT-016 Plugin Manifest",
        "Plugin manifest submitted for inspection and validation. Lifecycle state is not part of the manifest.",
        ["plugin_id", "publisher_id", "plugin_name", "version", "interface_version", "category", "supported_platforms",
         "dependencies", "permissions", "input_contract", "output_contract", "resource_requirements"], [],
        "Manifests with unsupported platforms or self-dependencies are rejected (UNSUPPORTED_OPERATION / INVALID_INPUT).", COMPAT,
        {"properties": {
            "plugin_id": U(), "publisher_id": S(1, 128), "plugin_name": S(1, 128), "version": R(VER, "Version"),
            "interface_version": R(VER, "Version"),
            "category": E("EFFECT", "INSTRUMENT", "ANALYZER", "PROVIDER", "OTHER"),
            "supported_platforms": A(E("WINDOWS", "ANDROID", "IOS", "WEB"), min_items=1, unique=True),
            "dependencies": A({"$ref": FAM("plugin") + "#/$defs/PluginDependency"}),
            "permissions": A(PERM, unique=True),
            "input_contract": {"$ref": FAM("plugin") + "#/$defs/ContractRef"},
            "output_contract": {"$ref": FAM("plugin") + "#/$defs/ContractRef"},
            "resource_requirements": OBJ()},
         "required": ["plugin_id", "publisher_id", "plugin_name", "version", "interface_version", "category", "supported_platforms",
                      "dependencies", "permissions", "input_contract", "output_contract", "resource_requirements"]})
    # 017 Background job status
    out["contracts/background-job-status.schema.json"] = contract(
        "MFX-CONTRACT-017", "background-job-status", "MFX-CONTRACT-017 Background Job Status",
        "Status record for background jobs. COMPLETED requires progress 1; FAILED requires an error reference.",
        ["job_id", "job_type", "requester_id", "job_status", "progress", "created_at", "updated_at", "error_reference", "output_references"],
        ["project_id"], "Failed jobs carry an error reference; job completion is never inferred from acceptance.", COMPAT,
        {"properties": {
            "job_id": U(), "job_type": E("RENDER", "ANALYSIS", "PRESERVATION", "RECONSTRUCTION", "MEDIA_INGEST", "STEM_SEPARATION",
                                         "AI_OPERATION", "SYNCHRONIZATION", "WAVEFORM"),
            "project_id": NULL(U()), "requester_id": USER,
            "job_status": E("QUEUED", "RUNNING", "COMPLETED", "FAILED", "CANCELLED"),
            "progress": N(0, 1), "created_at": TSV(), "updated_at": TSV(), "error_reference": NULL(U()),
            "output_references": A(U())},
         "required": ["job_id", "job_type", "requester_id", "job_status", "progress", "created_at", "updated_at", "error_reference", "output_references"]},
        extra_allof=[{"if": {"properties": {"job_status": {"const": "COMPLETED"}}, "required": ["job_status"]},
                      "then": {"properties": {"progress": {"const": 1}}}},
                     {"if": {"properties": {"job_status": {"const": "FAILED"}}, "required": ["job_status"]},
                      "then": {"properties": {"error_reference": U()}}}])
    # 018 Synchronization conflict
    out["contracts/synchronization-conflict.schema.json"] = contract(
        "MFX-CONTRACT-018", "synchronization-conflict", "MFX-CONTRACT-018 Synchronization Conflict",
        "Synchronization conflict payload. Both revisions must be retained; source and destination must differ.",
        ["record_type", "id", "conflict_id", "project_id", "source_revision_id", "destination_revision_id", "affected_record_ids",
         "conflict_type", "detection_timestamp", "resolution_status", "resolution_reference", "lifecycle_status"], [],
        "Conflicts with identical source and destination revisions are rejected (INVALID_STATE).", COMPAT,
        {"allOf": [{"$ref": FAM("synchronization") + "#/$defs/SyncConflictBody"}], "required": ["id", "record_type"]})
    return out


def migration_record_schema():
    return {
        "$schema": DRAFT,
        "$id": MIGREC,
        "title": "MFX Migration Record (supporting record, not one of the 18 families)",
        "description": "Records one schema migration run (MFX-DJ-SCHEMA-001 section 28.2). Source records are never overwritten.",
        "type": "object",
        "x-mfx-schema-version": VERSION,
        "x-mfx-kind": "migrations",
        "properties": {
            "migration_id": S(1, 128, r"^MIG-[A-Z0-9-]+$"),
            "schema_id": R(VER, "SchemaId"),
            "source_version": R(VER, "Version"),
            "destination_version": R(VER, "Version"),
            "migration_version": R(VER, "Version"),
            "affected_record_ids": A(U(), unique=True),
            "migration_status": E("PROPOSED", "VALIDATED", "AUTHORIZED", "EXECUTING", "COMPLETED", "FAILED", "ROLLED_BACK", "QUARANTINED"),
            "started_at": TSV(),
            "completed_at": NULL(TSV()),
            "validation_result": S(1, 64),
            "recovery_reference": NULL(U()),
            "changed_fields": A(S(1, 256)),
            "removed_fields": A(S(1, 256)),
            "transformed_values": A(S(1, 256)),
            "lossy_fields": A(S(1, 256)),
            "source_preserved": {"type": "boolean"},
        },
        "required": ["migration_id", "schema_id", "source_version", "destination_version", "migration_version",
                     "affected_record_ids", "migration_status", "started_at", "completed_at", "validation_result", "recovery_reference"],
        "additionalProperties": True,
    }
