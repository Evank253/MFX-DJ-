"""Builds the valid reference bundle (fixtures/valid/dj-reference-bundle.json) and its content files.

All identifiers are deterministic UUIDv5 values. Hashes are computed from the generated content.
Output is data; this script is an authoring aid and is recorded in the manifest.
"""
import hashlib, json, pathlib, struct, uuid, math

ROOT = pathlib.Path(__file__).resolve().parents[2]
NS = uuid.UUID("6f1d2c3a-9b1e-4a5f-8c7d-0e1f2a3b4c5d")
CONTENT = ROOT / "fixtures" / "content"
NOW_ISO = "2026-12-10T12:00:00Z"
TS = "2026-12-10T12:00:00Z"
EXP = "2027-12-31T23:59:59Z"


def U(name):
    return str(uuid.uuid5(NS, name))


def wav_bytes(seconds=0.05, rate=8000, freq=440.0):
    n = int(seconds * rate)
    frames = b"".join(struct.pack("<h", int(3000 * math.sin(2 * math.pi * freq * i / rate))) for i in range(n))
    data_len = len(frames)
    hdr = b"RIFF" + struct.pack("<I", 36 + data_len) + b"WAVEfmt " + struct.pack("<IHHIIHH", 16, 1, 1, rate, rate * 2, 2, 16) + b"data" + struct.pack("<I", data_len)
    return hdr + frames


def write_content(rel, data):
    p = CONTENT / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data)
    return hashlib.sha256(data).hexdigest(), len(data)


def chash(hexval):
    return {"algorithm": "SHA-256", "value": hexval, "encoding": "hex"}


def env(rt, schema_id, rid, owner, body):
    rec = {"id": rid, "record_type": rt, "schema_id": schema_id, "schema_version": "0.1.0",
           "owner_id": owner, "created_at": TS, "updated_at": TS, "lifecycle_status": "ACTIVE"}
    rec.update(body)
    return rec


def build():
    OWNER = U("user:producer-1")
    P, RV, RV2 = U("project:reference"), U("revision:r1"), U("revision:r2")
    A1, A2, A3 = U("asset:track-a"), U("asset:stem-a-vocals"), U("asset:master-render")
    TL, MS = U("timeline:main"), U("midi:seq-1")
    TR_TRACK, TR_MIDI = U("track:audio-1"), U("track:midi-1")
    AUTH_RENDER, AUTH_AI = U("auth:render-export"), U("auth:ai-none")
    VMA_ID, VMA_REC = U("vma:auth-1"), U("vma:auth-1-record")
    TRANS = U("transformation:stem-split")
    PR1, PR2 = U("preservation:a1"), U("preservation:a2")
    SY, SC = U("sync:1"), U("conflict:1")
    JOB = U("job:render-1")

    # content files
    h1, s1 = write_content("audio/track-a.wav", wav_bytes(0.05, 8000, 440.0))
    h2, s2 = write_content("derived/stem-a-vocals.wav", wav_bytes(0.05, 8000, 660.0))
    h3, s3 = write_content("render/master-render.wav", wav_bytes(0.05, 8000, 330.0))

    recs = []
    recs.append(env("USER_OWNERSHIP", "MFX-SCH-002", OWNER, OWNER, {
        "user_id": OWNER, "identity_provider": "local-test", "provider_subject": "producer-1",
        "account_status": "ACTIVE",
        "ownership_relationships": [{"owned_resource_id": P, "owned_resource_type": "PROJECT", "ownership_role": "OWNER"}],
        "permission_assignments": [{"permission": "PROJECT_MODIFY", "policy_reference": "policy:default", "scope_project_id": P}],
    }))
    recs.append(env("PROJECT", "MFX-SCH-001", P, OWNER, {
        "project_id": P, "project_name": "Reference Project", "project_type": "DJ_PERFORMANCE",
        "current_revision_id": RV, "schema_versions": {"MFX-SCH-001": "0.1.0", "MFX-SCH-003": "0.1.0"},
        "sample_rate": 48000, "channel_configuration": {"channel_count": 2, "channel_layout": "STEREO"},
        "asset_manifest_reference": "manifest:reference-v1", "platform_requirements": {"WINDOWS": {"minimum_os": "Windows 11"}},
    }))
    recs.append(env("PROJECT_REVISION", "MFX-SCH-001", RV, OWNER, {
        "project_id": P, "revision_id": RV, "parent_revision_id": None,
    }))
    recs.append(env("ASSET", "MFX-SCH-003", A1, OWNER, {
        "asset_id": A1, "project_id": P, "asset_type": "AUDIO", "media_type": "audio/wav", "filename": "track-a.wav",
        "content_hash": chash(h1), "hash_algorithm": "SHA-256", "size_bytes": s1,
        "storage_reference": "local://audio/track-a.wav", "source_classification": "ORIGINAL",
        "source_asset_ids": [], "revision_id": RV, "preservation_status": "VERIFIED", "availability_status": "AVAILABLE",
    }))
    recs.append(env("ASSET", "MFX-SCH-003", A2, OWNER, {
        "asset_id": A2, "project_id": P, "asset_type": "STEM", "media_type": "audio/wav", "filename": "stem-a-vocals.wav",
        "content_hash": chash(h2), "hash_algorithm": "SHA-256", "size_bytes": s2,
        "storage_reference": "local://derived/stem-a-vocals.wav", "source_classification": "DERIVED",
        "source_asset_ids": [A1], "revision_id": RV, "preservation_status": "VERIFIED", "availability_status": "AVAILABLE",
    }))
    recs.append(env("ASSET", "MFX-SCH-003", A3, OWNER, {
        "asset_id": A3, "project_id": P, "asset_type": "RENDER", "media_type": "audio/wav", "filename": "master-render.wav",
        "content_hash": chash(h3), "hash_algorithm": "SHA-256", "size_bytes": s3,
        "storage_reference": "local://render/master-render.wav", "source_classification": "RENDERED",
        "source_asset_ids": [A1], "revision_id": RV, "preservation_status": "VERIFIED", "availability_status": "AVAILABLE",
    }))
    return recs, dict(P=P, RV=RV, A1=A1, A2=A2, A3=A3, OWNER=OWNER, TL=TL, MS=MS, TR_TRACK=TR_TRACK,
                      TR_MIDI=TR_MIDI, AUTH_RENDER=AUTH_RENDER, AUTH_AI=AUTH_AI, VMA_ID=VMA_ID, VMA_REC=VMA_REC,
                      TRANS=TRANS, PR1=PR1, PR2=PR2, SY=SY, SC=SC, JOB=JOB, RV2=RV2, h1=h1, h2=h2, h3=h3)


def add_rest(recs, I, OWNER):
    P, RV, RV2 = I["P"], I["RV"], I["RV2"]
    A1, A2, A3 = I["A1"], I["A2"], I["A3"]
    TRANS = I["TRANS"]
    TL, MS, TRK, TRKM = I["TL"], I["MS"], I["TR_TRACK"], I["TR_MIDI"]
    CH, DEV, TIM, DK, MX = U("channel:1"), U("device:out-1"), U("clock:1"), U("deck:1"), U("mixer:1")
    MA, BP, INS, FX, PL = U("analysis:a1"), U("beatpad:1"), U("instrument:1"), U("effects:1"), U("plugin:1")
    AI, VS, RJ = U("ai:op-1"), U("vocal:1"), I["JOB"]
    recs.append(env("AUDIO_DEVICE", "MFX-SCH-004", DEV, OWNER, {
        "device_id": DEV, "device_name": "Test Output", "manufacturer": "MFX Test", "device_type": "OUTPUT",
        "supported_sample_rates": [44100, 48000], "supported_channel_counts": [2], "supported_formats": ["PCM_S24"],
        "current_configuration": None, "device_status": "AVAILABLE", "capability_profile": {"latency_ms": 5},
    }))
    recs.append(env("AUDIO_CHANNEL", "MFX-SCH-004", CH, OWNER, {
        "channel_id": CH, "project_id": P, "channel_type": "MASTER",
        "input_routes": [], "output_routes": [{"endpoint_type": "DEVICE", "endpoint_id": DEV}],
        "gain": 0.0, "volume": 1.0, "mute": False, "solo": False, "channel_status": "ACTIVE",
    }))
    recs.append(env("AUDIO_TIMING", "MFX-SCH-004", TIM, OWNER, {
        "audio_clock_id": TIM, "sample_position": 0, "sample_rate": 48000, "buffer_position": 0,
        "playback_position": 0, "processing_latency_samples": 256, "timestamp": TS,
        "synchronization_state": "LOCKED",
    }))
    recs.append(env("TIMELINE", "MFX-SCH-008", TL, OWNER, {
        "timeline_id": TL, "project_id": P, "name": "Main arrangement", "timebase": "MFX_TICKS",
        "ticks_per_quarter_note": 960, "tempo_map_version": 1, "revision_id": RV,
        "tracks": [
            {"track_id": TRK, "name": "Audio 1", "track_type": "AUDIO",
             "events": [{"event_id": U("event:clip-1"), "track_id": TRK, "revision_id": RV, "event_type": "CLIP", "start_ticks": 0, "end_ticks": 1920,
                         "time_representation": "MUSICAL_BEAT", "source_asset_id": A1}]},
            {"track_id": TRKM, "name": "MIDI 1", "track_type": "MIDI", "events": []},
        ],
        "tempo_map": [{"start_tick": 0, "microseconds_per_quarter": 500000}],
        "time_signature_map": [{"start_tick": 0, "numerator": 4, "denominator": 4}],
    }))
    recs.append(env("MIDI_SEQUENCE", "MFX-SCH-009", MS, OWNER, {
        "sequence_id": MS, "project_id": P, "track_id": TRKM, "events": [],
        "tempo_reference": {"timeline_id": TL, "tempo_map_version": 1},
        "channel_configuration": {"channel_representation": "ZERO_BASED_0_15"},
    }))
    recs.append(env("DECK", "MFX-SCH-005", DK, OWNER, {
        "deck_id": DK, "project_id": P, "deck_number": 1, "loaded_asset_id": A1, "playback_position": None,
        "tempo": 120.0, "pitch_adjustment": 0.0, "cue_points": [], "loop_configuration": None,
        "synchronization_state": "LOCKED", "playback_state": "LOADED",
    }))
    recs.append(env("MIXER", "MFX-SCH-006", MX, OWNER, {
        "mixer_id": MX, "project_id": P,
        "channel_assignments": [{"channel_id": CH, "deck_id": DK, "crossfader_assignment": "A", "equalizer": {},
                                 "filter": {}, "gain": 0.0, "mute": False, "routing": {}, "solo": False, "volume": 1.0}],
        "crossfader_configuration": {"curve": "LINEAR", "position": 0.0},
        "master_output": {"channel_count": 2, "route_id": DEV},
        "cue_configuration": {"cue_channel_ids": [], "enabled": False},
        "effects_assignments": [],
    }))
    recs.append(env("MUSIC_ANALYSIS", "MFX-SCH-007", MA, OWNER, {
        "analysis_id": MA, "asset_id": A1, "analysis_engine": "reference-analyzer", "engine_version": "1.0.0",
        "analysis_timestamp": TS, "analysis_status": "COMPLETED", "analysis_revision": 1, "supersedes_analysis_id": None,
        "bpm": {"value": 124.0, "confidence": 0.82, "estimated": True},
    }))
    recs.append(env("BEAT_PAD_CONFIGURATION", "MFX-SCH-010", BP, OWNER, {
        "pad_configuration_id": BP, "project_id": P, "layout": {"columns": 4, "rows": 4},
        "pad_assignments": [], "input_mappings": [], "sequencer_configuration": {"patterns": []},
    }))
    recs.append(env("INSTRUMENT", "MFX-SCH-011", INS, OWNER, {
        "instrument_id": INS, "instrument_type": "SAMPLER", "instrument_version": "1.0.0", "project_id": P,
        "preset_reference": None, "preset_required": False,
        "input_configuration": {"input_channels": 0, "midi_input": False},
        "output_configuration": {"output_channels": 2}, "parameter_state": {}, "dependencies": [],
    }))
    recs.append(env("EFFECTS_CHAIN", "MFX-SCH-014", FX, OWNER, {
        "effects_chain_id": FX, "project_id": P, "revision_id": RV, "processing_order": [], "effect_instances": [],
    }))
    recs.append(env("PLUGIN", "MFX-SCH-015", PL, OWNER, {
        "plugin_id": PL, "publisher_id": "publisher:test", "plugin_name": "Reference Gain", "version": "1.0.0",
        "interface_version": "1.0.0", "category": "EFFECT", "supported_platforms": ["WINDOWS"], "dependencies": [],
        "permissions": [], "input_contract": {"contract_id": "MFX-CONTRACT-016", "contract_version": "0.1.0"},
        "output_contract": {"contract_id": "MFX-CONTRACT-016", "contract_version": "0.1.0"},
        "resource_requirements": {}, "lifecycle_status": "VALIDATED",
    }))
    recs.append(env("AI_OPERATION", "MFX-SCH-013", AI, OWNER, {
        "operation_id": AI, "project_id": P, "requester_id": str(OWNER), "provider_id": "provider:test",
        "model_id": "model:reference", "model_version": "1.0.0", "task_type": "PROMPT_TO_MIX",
        "input_references": [], "proposed_actions": [], "authorization_reference": None,
        "execution_status": "PROPOSED", "output_references": [],
    }))
    AI2 = U("ai:op-2-authorized")
    recs.append(env("AI_OPERATION", "MFX-SCH-013", AI2, OWNER, {
        "operation_id": AI2, "project_id": P, "requester_id": str(OWNER), "provider_id": "provider:test",
        "model_id": "model:reference", "model_version": "1.0.0", "task_type": "PROMPT_TO_MIX",
        "input_references": [{"reference_id": TL, "reference_type": "TIMELINE"}],
        "proposed_actions": [{"action_id": U("ai-action:1"), "action_type": "SET_CROSSFADER", "target_type": "TIMELINE",
                              "target_id": TL, "consequential": True}],
        "authorization_reference": I["AUTH_AI"], "execution_status": "AUTHORIZED",
        "output_references": [],
    }))
    recs.append(env("VOICE_MODEL_AUTHORIZATION", "MFX-SCH-012", I["VMA_REC"], OWNER, {
        "model_id": "voice-model:test", "model_owner_id": str(OWNER), "authorization_id": I["VMA_ID"],
        "authorized_scope": ["VOICE_TRANSFORMATION"], "permitted_purpose": "Reference vocal transformation",
        "expiration": EXP, "revocation_status": "ACTIVE", "model_version": "1.0.0",
    }))
    recs.append(env("VOCAL_SESSION", "MFX-SCH-012", VS, OWNER, {
        "vocal_session_id": VS, "project_id": P,
        "recording_references": [{"recording_id": U("recording:take-source"), "source_asset_id": A1, "recording_format": "wav", "sample_rate": 48000, "channel_count": 2, "recording_timestamp": TS, "source_identity": {"identity_reference": "source:producer-1", "consent_reference": None}}],
        "takes": [], "processing_configuration": {"categories": [], "voice_model_authorization_ids": []},
        "timeline_reference": TL,
    }))
    recs.append(env("TRANSFORMATION_RECORD", "MFX-SCH-017", TRANS, OWNER, {
        "transformation_id": TRANS, "operation_id": U("operation:stem-split"), "source_artifact_ids": [A1],
        "output_artifact_ids": [A2], "producing_component": "MFX-PRESERVE-TEST", "component_version": "0.1.0",
        "operation_version": "0.1.0", "parameters_reference": None, "requester_id": str(OWNER),
        "authorization_id": None, "execution_status": "COMPLETED", "created_at": TS, "completed_at": TS,
    }))
    recs.append(env("PRESERVATION_RECORD", "MFX-SCH-017", I["PR1"], OWNER, {
        "preservation_id": I["PR1"], "project_id": P, "artifact_id": A1, "revision_id": RV,
        "content_hash": chash(I["h1"]), "hash_algorithm": "SHA-256", "source_references": [],
        "transformation_id": None, "storage_reference": "local://audio/track-a.wav",
        "preservation_status": "PRESERVED", "integrity_status": "VERIFIED", "timestamp": TS,
    }))
    recs.append(env("PRESERVATION_RECORD", "MFX-SCH-017", I["PR2"], OWNER, {
        "preservation_id": I["PR2"], "project_id": P, "artifact_id": A2, "revision_id": RV,
        "content_hash": chash(I["h2"]), "hash_algorithm": "SHA-256", "source_references": [A1],
        "transformation_id": I["TRANS"], "storage_reference": "local://derived/stem-a-vocals.wav",
        "preservation_status": "PRESERVED", "integrity_status": "VERIFIED", "timestamp": TS,
    }))
    recs.append(env("RENDER_JOB", "MFX-SCH-016", RJ, OWNER, {
        "job_id": RJ, "project_id": P, "source_revision_id": RV, "source_asset_ids": [A1], "render_type": "AUDIO",
        "output_format": "wav", "sample_rate": 48000, "bit_depth": 24,
        "channel_configuration": {"channel_count": 2, "channel_layout": "STEREO"},
        "processing_configuration": {}, "requester_id": str(OWNER), "authorization_id": I["AUTH_RENDER"],
        "job_status": "COMPLETED", "output_asset_id": A3, "error_reference": None,
    }))
    recs.append(env("SYNC_CONFLICT", "MFX-SCH-018", SC_ID := I["SC"], OWNER, {
        "conflict_id": SC_ID, "project_id": P, "source_revision_id": RV, "destination_revision_id": RV2,
        "affected_record_ids": [TL], "conflict_type": "TIMELINE_DIVERGENCE",
        "detection_timestamp": TS, "resolution_status": "UNRESOLVED", "resolution_reference": None,
    }))
    recs.append(env("SYNCHRONIZATION_RECORD", "MFX-SCH-018", I["SY"], OWNER, {
        "sync_id": I["SY"], "project_id": P, "source_device_id": DEV, "destination_device_id": U("device:laptop-2"),
        "source_revision_id": RV, "destination_revision_id": RV2, "synchronization_status": "CONFLICT",
        "conflict_policy": "MANUAL_RESOLUTION_REQUIRED", "timestamp": TS, "conflict_ids": [SC_ID],
        "asset_transfers": [],
    }))
    recs.append(env("PROJECT_REVISION", "MFX-SCH-001", RV2, OWNER, {
        "project_id": P, "revision_id": RV2, "parent_revision_id": RV,
    }))
    return recs


def authorizations(I):
    return [
        {"authorization_id": I["AUTH_RENDER"], "decision": "APPROVED", "revocation_status": "ACTIVE",
         "expiration": EXP, "requester_id": str(I["OWNER"]), "target_resource": "RENDER_JOB",
         "decision_scope": ["EXPORT"]},
        {"authorization_id": I["AUTH_AI"], "decision": "APPROVED", "revocation_status": "ACTIVE",
         "expiration": EXP, "requester_id": str(I["OWNER"]), "target_resource": "AI_OPERATION",
         "decision_scope": ["AI_EXECUTE"]},
        {"authorization_id": I["VMA_ID"], "decision": "APPROVED", "revocation_status": "ACTIVE",
         "expiration": EXP, "requester_id": str(I["OWNER"]), "target_resource": "VOICE_MODEL",
         "decision_scope": ["VOICE_TRANSFORMATION"]},
    ]


def bundle():
    recs, ids = build()
    add_rest(recs, ids, ids["OWNER"])
    return {
        "bundle_id": "dj-reference-bundle",
        "description": "Valid reference bundle covering all 24 record types. Test fixture, not a production project.",
        "reference_time": "2026-12-11T00:00:00Z",
        "content_root": "fixtures/content",
        "authorizations": authorizations(ids),
        "records": recs,
    }


if __name__ == "__main__":
    out = ROOT / "fixtures" / "valid" / "dj-reference-bundle.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    b = bundle()
    out.write_text(json.dumps(b, indent=2) + "\n", encoding="utf-8")
    print(len(b["records"]), "records written to", out.relative_to(ROOT))
