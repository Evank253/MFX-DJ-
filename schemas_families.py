"""Builders for the 18 canonical family schemas (MFX-SCH-001 .. MFX-SCH-018)."""
from schemas_common import *  # noqa: F401,F403
from schemas_common import R, U, NU, NULL, S, E, I, N, B, A, O, OBJ, HASHREF, TSV, IDS, TS, TIMING, HASH, LIFE, ENV, VER, BASE, DRAFT, VERSION, PERMISSION_CATEGORIES, AUDIO_SYNC, FILENAME_PATTERN, MIME_PATTERN, HEX_PATTERN, PRESERVATION_STATUSES, INTEGRITY_STATUSES, AVAILABILITY_STATUSES, SHARED_LIFECYCLE

LC = R(LIFE, "LifecycleStatus")
PRES = R(LIFE, "PreservationStatus")
INTEG = R(LIFE, "IntegrityStatus")
AVAIL = R(LIFE, "AvailabilityStatus")
PERM = R(LIFE, "PermissionCategory")
SYNCSTATE = R(LIFE, "AudioSynchronizationState")
SR = R(TIMING, "SampleRate")
MT = R(TIMING, "MfxTicks")
TEMPO = R(TIMING, "TempoMapEntry")
TSIG = R(TIMING, "TimeSignatureEntry")
APOS = R(TIMING, "AudioPosition")
PPQ = R(TIMING, "Ppq")


def family(slug, schema_id, title, description, owner, types, defs, owner_status="PROPOSED_PER_OWNERSHIP_001",
           owner_alternatives=None, alias_of_id=None, lifecycle_note=None):
    rtypes = [t for t, _, _ in types]
    all_of = [{"$ref": ENV}]
    for rt, bname, _ in types:
        all_of.append({"if": {"properties": {"record_type": {"const": rt}}, "required": ["record_type"]},
                       "then": {"$ref": f"#/$defs/{bname}"}})
    d_defs = {bname: body for _, bname, body in types}
    d_defs.update(defs)
    meta = {
        "x-mfx-schema-id": schema_id,
        "x-mfx-schema-version": VERSION,
        "x-mfx-owner": owner,
        "x-mfx-owner-status": owner_status,
        "x-mfx-record-types": rtypes,
        "x-mfx-alias-of-id": alias_of_id or [],
    }
    if owner_alternatives:
        meta["x-mfx-owner-alternatives"] = owner_alternatives
    if lifecycle_note:
        meta["x-mfx-lifecycle-note"] = lifecycle_note
    return {
        "$schema": DRAFT,
        "$id": f"{BASE}/schemas/{slug}/{VERSION}",
        "title": title,
        "description": description,
        "type": "object",
        **meta,
        "properties": {
            "schema_id": {"const": schema_id},
            "record_type": {"enum": rtypes},
        },
        "required": ["id", "record_type", "schema_id", "schema_version", "owner_id", "created_at", "updated_at", "lifecycle_status"],
        "allOf": all_of,
        "$defs": d_defs,
        "additionalProperties": True,
    }


def body(props, req, desc=None):
    d = {"type": "object", "properties": props, "required": list(req)}
    if desc:
        d["description"] = desc
    return d


def rec(rt, bname, props, req, desc=None):
    props = {"record_type": {"const": rt}, **props}
    return (rt, bname, body(props, list(req) + ["record_type"] if "record_type" not in req else req, desc))


# ------------------------------------------------------------------ 001 Project
PROJECT_TYPES = ["DJ_PERFORMANCE", "MUSIC_PRODUCTION", "REMIX", "MASHUP", "VOCAL_PRODUCTION", "VIDEO_MIXING", "HYBRID_PRODUCTION", "GENERAL"]


def build_project():
    proj = rec("PROJECT", "ProjectBody", {
        "project_id": U(),
        "project_name": S(1, 200),
        "project_type": E(*PROJECT_TYPES),
        "current_revision_id": U(),
        "schema_versions": {"type": "object", "propertyNames": {"pattern": SCHEMA_ID_RE},
                            "additionalProperties": R(VER, "Version"), "required": ["MFX-SCH-001"]},
        "sample_rate": SR,
        "channel_configuration": O({"channel_count": I(1, 64), "channel_layout": S(1, 64)}, ["channel_count"]),
        "tempo_map_reference": NULL(S(1)),
        "timeline_reference": NULL(U()),
        "asset_manifest_reference": S(1),
        "platform_requirements": OBJ(),
        "lifecycle_status": LC,
    }, ["project_id", "project_name", "project_type", "current_revision_id", "schema_versions", "sample_rate",
        "channel_configuration", "asset_manifest_reference", "platform_requirements", "lifecycle_status"],
        "Canonical project record. project_id is an alias of id.")
    rev = rec("PROJECT_REVISION", "ProjectRevisionBody", {
        "project_id": U(),
        "revision_id": U(),
        "parent_revision_id": NULL(U()),
        "change_summary": S(0, 2000),
        "lifecycle_status": LC,
    }, ["project_id", "revision_id", "parent_revision_id", "lifecycle_status"],
        "Project revision registry record (IMPL-DEC-003): required so that project revision references can resolve.")
    return family("project", "MFX-SCH-001", "MFX Project",
                  "Canonical project record and project revision registry entries (MFX-DJ-SCHEMA-001 section 7).",
                  "MFX-PROJECT", [proj, rev], {}, owner_status="PROPOSED_PER_SCHEMA_001_AND_OWNERSHIP_001",
                  alias_of_id=["project_id"])


SCHEMA_ID_RE = r"^MFX-SCH-\d{3}$"


# ------------------------------------------------------------------ 002 Ownership
def build_ownership():
    user = rec("USER_OWNERSHIP", "UserOwnershipBody", {
        "user_id": R(IDS, "UserId"),
        "identity_provider": S(1, 64),
        "provider_subject": S(1, 256),
        "account_status": E("ACTIVE", "SUSPENDED", "CLOSED"),
        "ownership_relationships": A(O({
            "owned_resource_type": E("PROJECT", "ASSET", "VOICE_MODEL", "INSTRUMENT_PRESET", "EFFECT_PRESET", "PLUGIN"),
            "owned_resource_id": U(),
            "ownership_role": E("OWNER"),
        }, ["owned_resource_type", "owned_resource_id", "ownership_role"])),
        "permission_assignments": A(O({
            "permission": PERM,
            "policy_reference": S(1, 256),
            "scope_project_id": NULL(U()),
        }, ["permission", "policy_reference"])),
        "lifecycle_status": LC,
    }, ["user_id", "identity_provider", "provider_subject", "account_status", "ownership_relationships",
        "permission_assignments", "lifecycle_status"],
        "Permission assignments are references to authorization policy; they do not prove execution-time authorization.")
    return family("ownership", "MFX-SCH-002", "MFX User and Ownership",
                  "User identity references, ownership relationships and scoped permission references. Credentials must never appear here.",
                  "MFX-CORE", [user], {}, owner_status="PROPOSED_PER_SCHEMA_001_AND_OWNERSHIP_001")


# ------------------------------------------------------------------ 003 Asset
ASSET_TYPES = ["AUDIO", "VIDEO", "STEM", "SAMPLE", "MIDI", "VOCAL", "BEAT_PATTERN", "INSTRUMENT_PRESET", "EFFECT_PRESET", "PROJECT", "RENDER", "AI_ARTIFACT", "VISUAL", "OTHER"]
SRC_CLASS = ["ORIGINAL", "DERIVED", "GENERATED", "CONFIGURATION", "RENDERED", "REFERENCE"]


def build_asset():
    a = rec("ASSET", "AssetBody", {
        "asset_id": U(),
        "project_id": NULL(U()),
        "asset_type": E(*ASSET_TYPES),
        "media_type": S(3, 128, MIME_PATTERN),
        "filename": S(1, 255, FILENAME_PATTERN),
        "content_hash": HASHREF(),
        "hash_algorithm": S(1, 32),
        "size_bytes": I(0),
        "storage_reference": S(1, 2048),
        "source_classification": E(*SRC_CLASS),
        "source_asset_ids": A(U(), unique=True),
        "revision_id": U(),
        "preservation_status": PRES,
        "availability_status": AVAIL,
        "lifecycle_status": LC,
    }, ["asset_id", "asset_type", "media_type", "filename", "content_hash", "hash_algorithm", "size_bytes",
        "storage_reference", "source_classification", "source_asset_ids", "revision_id", "preservation_status",
        "availability_status", "lifecycle_status"],
        "Canonical artifact identity. Hash presence does not establish availability, preservation, authorization or usability.")
    return family("asset", "MFX-SCH-003", "MFX Asset",
                  "Canonical media and production artifact identity, content hash, source classification and lineage references.",
                  "MFX-ARTIFACT-REGISTRY", [a], {}, alias_of_id=["asset_id"])


# ------------------------------------------------------------------ 004 Audio
AUDIO_FORMAT = body({
    "sample_rate": SR,
    "bit_depth": NULL({"type": "integer", "enum": [8, 16, 20, 24, 32, 64]}),
    "sample_format": S(1, 64),
    "channel_count": I(1, 64),
    "channel_layout": S(1, 64),
    "buffer_size": I(1, 65536),
}, ["sample_rate", "channel_count", "buffer_size"], "Audio format fields (INTERFACE-002 5.5/5.6).")
ROUTE = O({"endpoint_id": U(), "endpoint_type": E("DEVICE", "CHANNEL", "BUS")}, ["endpoint_id", "endpoint_type"], closed=True)


def build_audio():
    dev = rec("AUDIO_DEVICE", "AudioDeviceBody", {
        "device_id": U(),
        "device_name": S(1, 128),
        "manufacturer": S(0, 128),
        "device_type": E("INPUT", "OUTPUT", "DUPLEX"),
        "supported_sample_rates": A({"$ref": TIMING + "#/$defs/SampleRate"}, min_items=1, unique=True),
        "supported_channel_counts": A(I(1, 64), min_items=1, unique=True),
        "supported_formats": A(S(1, 64), min_items=1, unique=True),
        "current_configuration": NULL({"$ref": "#/$defs/AudioFormat"}),
        "device_status": E("AVAILABLE", "ACTIVE", "UNAVAILABLE", "DISCONNECTED", "ERROR"),
        "capability_profile": OBJ(),
        "lifecycle_status": LC,
    }, ["device_id", "device_name", "manufacturer", "device_type", "supported_sample_rates", "supported_channel_counts",
        "supported_formats", "current_configuration", "device_status", "capability_profile", "lifecycle_status"],
        "Device discovery distinguishes availability from activation: ACTIVE requires a non-null current_configuration.")
    chn = rec("AUDIO_CHANNEL", "AudioChannelBody", {
        "channel_id": U(),
        "project_id": U(),
        "channel_type": E("DECK", "MIXER_CHANNEL", "MASTER", "CUE", "AUX", "STEM", "INSTRUMENT", "VOCAL", "RETURN"),
        "source_asset_id": NULL(U()),
        "input_routes": A({"$ref": "#/$defs/Route"}),
        "output_routes": A({"$ref": "#/$defs/Route"}),
        "gain": N(),
        "volume": N(0),
        "mute": B(),
        "solo": B(),
        "processing_chain_id": NULL(U()),
        "channel_status": E("ACTIVE", "INACTIVE", "ERROR"),
        "lifecycle_status": LC,
    }, ["channel_id", "project_id", "channel_type", "input_routes", "output_routes", "gain", "volume", "mute", "solo",
        "channel_status", "lifecycle_status"],
        "Gain range is an unresolved decision (UD-013); numeric unit is not fixed by MFX-DJ-SCHEMA-001.")
    tim = rec("AUDIO_TIMING", "AudioTimingBody", {
        "audio_clock_id": U(),
        "sample_position": R(TIMING, "SamplePosition"),
        "sample_rate": SR,
        "buffer_position": R(TIMING, "SamplePosition"),
        "playback_position": R(TIMING, "SamplePosition"),
        "processing_latency_samples": R(TIMING, "SamplePosition"),
        "timestamp": TSV(),
        "synchronization_state": SYNCSTATE,
        "lifecycle_status": LC,
    }, ["audio_clock_id", "sample_position", "sample_rate", "buffer_position", "playback_position",
        "processing_latency_samples", "timestamp", "synchronization_state", "lifecycle_status"],
        "Audio timing reference. The record id is NOT required to equal audio_clock_id (Risk D).")
    return family("audio", "MFX-SCH-004", "MFX Audio",
                  "Audio device, audio channel and audio timing records. Three separate record types (Risk C) sharing one family identity.",
                  "MFX-AUDIO", [dev, chn, tim],
                  {"AudioFormat": AUDIO_FORMAT, "Route": ROUTE})


# ------------------------------------------------------------------ 005 Deck
def build_deck():
    deck = rec("DECK", "DeckBody", {
        "deck_id": U(),
        "project_id": U(),
        "deck_number": I(1, 4),
        "loaded_asset_id": NULL(U()),
        "playback_position": NULL(APOS),
        "tempo": N(0, exclusive_lo=0),
        "pitch_adjustment": N(),
        "cue_points": A(O({"cue_id": U(), "label": S(0, 64), "position": APOS},
                          ["cue_id", "position"])),
        "loop_configuration": NULL(O({"loop_in": APOS, "loop_out": APOS, "active": B()},
                                     ["loop_in", "loop_out", "active"])),
        "synchronization_state": SYNCSTATE,
        "playback_state": E("EMPTY", "LOADED", "STOPPED", "PLAYING", "PAUSED", "ERROR"),
        "lifecycle_status": LC,
    }, ["deck_id", "project_id", "deck_number", "loaded_asset_id", "playback_position", "tempo", "pitch_adjustment",
        "cue_points", "loop_configuration", "synchronization_state", "playback_state", "lifecycle_status"],
        "Playback state is distinct from durable deck configuration. Deck positions use audio sample positions.")
    return family("deck", "MFX-SCH-005", "MFX Deck", "DJ deck configuration and playback state.", "MFX-DECK", [deck], {})


# ------------------------------------------------------------------ 006 Mixer
def build_mixer():
    mx = rec("MIXER", "MixerBody", {
        "mixer_id": U(),
        "project_id": U(),
        "channel_assignments": A(O({
            "channel_id": U(), "deck_id": NULL(U()),
            "crossfader_assignment": E("A", "B", "THRU", "NONE"),
            "gain": N(), "volume": N(0), "mute": B(), "solo": B(),
            "equalizer": OBJ(), "filter": OBJ(), "routing": OBJ(),
        }, ["channel_id", "crossfader_assignment"])),
        "crossfader_configuration": O({"position": N(0, 1), "curve": E("LINEAR", "CONSTANT_POWER")},
                                      ["position", "curve"]),
        "master_output": O({"route_id": U(), "channel_count": I(1, 64)}, ["route_id", "channel_count"]),
        "cue_configuration": O({"enabled": B(), "cue_channel_ids": A(U(), unique=True)}, ["enabled", "cue_channel_ids"]),
        "effects_assignments": A(O({"effects_chain_id": U(), "target_channel_id": U()},
                                   ["effects_chain_id", "target_channel_id"])),
        "lifecycle_status": LC,
    }, ["mixer_id", "project_id", "channel_assignments", "crossfader_configuration", "master_output",
        "cue_configuration", "effects_assignments", "lifecycle_status"])
    return family("mixer", "MFX-SCH-006", "MFX Mixer", "Mixer channels, crossfader, master output, cue and effects assignments.", "MFX-MIX", [mx], {})


# ------------------------------------------------------------------ 007 Music analysis
EST = O({"value": N(0, exclusive_lo=0), "confidence": N(0, 1), "estimated": {"const": True}},
         ["value", "confidence", "estimated"])


def build_music_analysis():
    ma = rec("MUSIC_ANALYSIS", "MusicAnalysisBody", {
        "analysis_id": U(),
        "asset_id": U(),
        "analysis_engine": S(1, 128),
        "engine_version": R(VER, "Version"),
        "analysis_timestamp": TSV(),
        "analysis_status": E("PENDING", "RUNNING", "COMPLETED", "FAILED", "CANCELLED"),
        "analysis_revision": I(1),
        "supersedes_analysis_id": NULL(U()),
        "bpm": NULL(EST),
        "key": NULL(O({"value": S(1, 16, r"^[A-G](#|b)?( major| minor)?$"), "confidence": N(0, 1), "estimated": {"const": True}},
                      ["value", "confidence", "estimated"])),
        "beat_grid": NULL(O({"audio_clock_id": U(), "sample_rate": SR,
                             "beat_sample_positions": A(R(TIMING, "SamplePosition"), unique=True),
                             "downbeat_indices": A(I(0), unique=True),
                             "confidence": N(0, 1), "estimated": {"const": True}},
                            ["audio_clock_id", "sample_rate", "beat_sample_positions", "confidence", "estimated"])),
        "energy_profile": NULL(OBJ()),
        "loudness": NULL(O({"integrated_loudness_lufs": N(), "estimated": {"const": True}}, ["integrated_loudness_lufs", "estimated"])),
        "musical_sections": A(O({"label": S(0, 64), "start_sample": R(TIMING, "SamplePosition"),
                                 "end_sample": R(TIMING, "SamplePosition")},
                                ["start_sample", "end_sample"])),
        "vocal_activity": NULL(O({"confidence": N(0, 1), "estimated": {"const": True}}, ["confidence", "estimated"])),
        "instrumental_activity": NULL(O({"confidence": N(0, 1), "estimated": {"const": True}}, ["confidence", "estimated"])),
        "compatibility_information": OBJ(),
        "lifecycle_status": LC,
    }, ["analysis_id", "asset_id", "analysis_engine", "engine_version", "analysis_timestamp", "analysis_status",
        "analysis_revision", "supersedes_analysis_id", "lifecycle_status"],
        "All estimated results carry confidence and estimated=true; estimates are never certainty.")
    return family("music-analysis", "MFX-SCH-007", "MFX Music Analysis",
                  "Machine-generated musical analysis records. Results are estimates with declared confidence and engine version.",
                  "MFX-BEAT", [ma], {})


# ------------------------------------------------------------------ 008 Timeline
TRACK_TYPES = ["AUDIO", "MIDI", "VOCAL", "STEM", "INSTRUMENT", "BEAT_PAD", "AUTOMATION", "VIDEO", "REFERENCE"]
TIME_REPS = ["SAMPLE", "ABSOLUTE_TIME", "MUSICAL_BEAT", "BAR_BEAT", "TEMPO_MAP_RELATIVE"]


def build_timeline():
    ev = {
        "event_id": U(), "track_id": U(),
        "event_type": S(1, 64, r"^[A-Z][A-Z0-9_]*$"),
        "start_ticks": MT, "end_ticks": MT,
        "time_representation": E(*TIME_REPS),
        "source_position": NULL(OBJ()),
        "source_asset_id": NULL(U()),
        "processing_reference": NULL(S(1)),
        "revision_id": U(),
    }
    tl = rec("TIMELINE", "TimelineBody", {
        "timeline_id": U(),
        "project_id": U(),
        "name": S(1, 200),
        "timebase": {"const": "MFX_TICKS"},
        "ticks_per_quarter_note": PPQ,
        "tempo_map_version": I(1),
        "revision_id": U(),
        "tracks": A({"type": "object", "properties": {
            "track_id": U(), "track_type": E(*TRACK_TYPES), "name": S(0, 200),
            "events": A({"$ref": "#/$defs/TimelineEvent"}),
        }, "required": ["track_id", "track_type", "events"]}),
        "tempo_map": A(TEMPO, min_items=1),
        "time_signature_map": A(TSIG, min_items=1),
        "lifecycle_status": LC,
    }, ["timeline_id", "project_id", "name", "timebase", "ticks_per_quarter_note", "tempo_map_version",
        "revision_id", "tracks", "tempo_map", "time_signature_map", "lifecycle_status"],
        "Canonical editable timeline. Positions are integer MFX_TICKS at declared PPQ. Flattened renders cannot replace it.")
    return family("timeline", "MFX-SCH-008", "MFX Timeline",
                  "Canonical editable production timeline with versioned tempo and time-signature maps.",
                  "MFX-TIMELINE", [tl],
                  {"TimelineEvent": body({
                      **ev,
                      "lifecycle_status": LC,
                  }, ["event_id", "track_id", "event_type", "start_ticks", "end_ticks", "time_representation", "revision_id"],
                      "Unknown event types are structurally accepted, reported as warnings and preserved.")},
                  alias_of_id=["timeline_id"])


# ------------------------------------------------------------------ 009 MIDI
MIDI_TYPES = ["NOTE_ON", "NOTE_OFF", "CONTROL_CHANGE", "PROGRAM_CHANGE", "PITCH_BEND", "CHANNEL_PRESSURE", "POLYPHONIC_PRESSURE", "CLOCK", "OTHER"]


def build_midi():
    mev = {
        "type": "object",
        "properties": {
            "event_id": U(),
            "event_type": E(*MIDI_TYPES),
            "timestamp": MT,
            "duration": NULL(MT),
            "channel": NULL(I(0, 15)),
            "note": NULL(I(0, 127)),
            "velocity": NULL(I(0, 127)),
            "controller": NULL(I(0, 127)),
            "data": NULL(S(2, None, HEX_PATTERN)),
        },
        "required": ["event_id", "event_type", "timestamp", "duration", "channel", "note", "velocity", "controller", "data"],
        "allOf": [
            {"if": {"properties": {"event_type": {"enum": ["NOTE_ON", "NOTE_OFF", "POLYPHONIC_PRESSURE"]}}, "required": ["event_type"]},
             "then": {"required": ["channel", "note"], "properties": {"channel": {"type": "integer"}, "note": {"type": "integer"}}}},
            {"if": {"properties": {"event_type": {"const": "NOTE_ON"}}, "required": ["event_type"]},
             "then": {"required": ["velocity", "duration"], "properties": {"velocity": {"type": "integer"}, "duration": {"type": "integer"}}}},
            {"if": {"properties": {"event_type": {"const": "CONTROL_CHANGE"}}, "required": ["event_type"]},
             "then": {"required": ["channel", "controller", "data"], "properties": {"channel": {"type": "integer"}, "controller": {"type": "integer"}}}},
            {"if": {"properties": {"event_type": {"enum": ["PROGRAM_CHANGE", "PITCH_BEND", "CHANNEL_PRESSURE"]}}, "required": ["event_type"]},
             "then": {"required": ["channel"], "properties": {"channel": {"type": "integer"}}}},
            {"if": {"properties": {"event_type": {"const": "OTHER"}}, "required": ["event_type"]},
             "then": {"required": ["data"], "properties": {"data": {"type": "string"}}}},
        ],
    }
    mid = rec("MIDI_SEQUENCE", "MidiSequenceBody", {
        "sequence_id": U(),
        "project_id": U(),
        "track_id": U(),
        "tempo_reference": O({"timeline_id": U(), "tempo_map_version": I(1)}, ["timeline_id", "tempo_map_version"]),
        "channel_configuration": O({"channel_representation": E("ZERO_BASED_0_15", "ONE_BASED_1_16")},
                                   ["channel_representation"]),
        "events": A({"$ref": "#/$defs/MidiEvent"}),
        "lifecycle_status": LC,
    }, ["sequence_id", "project_id", "track_id", "events", "tempo_reference", "channel_configuration", "lifecycle_status"],
        "Unknown MIDI events are retained with type OTHER and hex-encoded raw data; they are not discarded.")
    return family("midi", "MFX-SCH-009", "MFX MIDI", "MIDI sequence, event and controller data convertible to the canonical timeline timebase.",
                  "MFX-MIDI", [mid], {"MidiEvent": mev})


# ------------------------------------------------------------------ 010 Beat pad
def build_beat_pad():
    pad = {
        "type": "object",
        "properties": {
            "pad_id": U(), "pad_number": I(1, 256), "sample_asset_id": NULL(U()),
            "volume": N(0), "pitch": N(), "label": S(0, 64), "color": S(0, 16),
            "playback_mode": E("ONE_SHOT", "LOOP", "HOLD", "GATE", "TOGGLE"),
            "loop_configuration": NULL(O({"loop_length_ticks": MT}, ["loop_length_ticks"])),
            "effects_reference": NULL(U()),
            "trigger_configuration": O({"trigger_mode": E("IMMEDIATE", "QUANTIZED"), "quantization_ticks": MT},
                                       ["trigger_mode"]),
        },
        "required": ["pad_id", "pad_number", "sample_asset_id", "volume", "pitch", "playback_mode", "trigger_configuration"],
    }
    perf = O({"event_id": U(), "pad_id": U(), "trigger_ticks": MT, "velocity": I(1, 127), "duration_ticks": MT,
              "quantization_reference": NULL(S(1)), "source_device_id": U()},
             ["event_id", "pad_id", "trigger_ticks", "velocity", "duration_ticks", "source_device_id"])
    pattern = O({
        "pattern_id": U(),
        "pattern_length_ticks": {"type": "integer", "minimum": 1},
        "quantization_ticks": {"type": "integer", "minimum": 1},
        "tempo_reference": O({"timeline_id": U(), "tempo_map_version": I(1)}, ["timeline_id", "tempo_map_version"]),
        "step_events": A(O({"step_index": I(0), "pad_id": U(), "velocity": I(1, 127)}, ["step_index", "pad_id", "velocity"])),
        "velocity_data": A(I(0, 127)),
        "performance_events": A(perf),
    }, ["pattern_id", "pattern_length_ticks", "quantization_ticks", "tempo_reference", "step_events", "velocity_data", "performance_events"])
    cfg = rec("BEAT_PAD_CONFIGURATION", "BeatPadConfigurationBody", {
        "pad_configuration_id": U(),
        "project_id": U(),
        "layout": O({"rows": I(1, 16), "columns": I(1, 16)}, ["rows", "columns"]),
        "pad_assignments": A({"$ref": "#/$defs/Pad"}),
        "input_mappings": A(O({"mapping_id": U(), "input_kind": E("KEYBOARD", "TOUCH", "MIDI", "MOUSE"),
                               "input_key": S(1, 64), "pad_id": U(), "allow_shared_input": B()},
                              ["mapping_id", "input_kind", "input_key", "pad_id"])),
        "sequencer_configuration": O({"patterns": A({"$ref": "#/$defs/Pattern"})}, ["patterns"]),
        "lifecycle_status": LC,
    }, ["pad_configuration_id", "project_id", "layout", "pad_assignments", "input_mappings", "sequencer_configuration", "lifecycle_status"],
        "Performance events must be convertible into editable timeline events (trigger_ticks at canonical PPQ).")
    return family("beat-pad", "MFX-SCH-010", "MFX Beat Pad",
                  "Floating beat-pad configuration, pad assignments, input mappings and sequencer patterns with performance events.",
                  "MFX-PAD-SEQUENCER", [cfg], {"Pad": pad, "Pattern": pattern, "PerformanceEvent": perf})


# ------------------------------------------------------------------ 011 Instrument
def build_instrument():
    ins = rec("INSTRUMENT", "InstrumentBody", {
        "instrument_id": U(),
        "instrument_type": E("SYNTHESIZER", "DRUM_MACHINE", "SAMPLER", "BASS", "KEYBOARD", "PERCUSSION", "OTHER"),
        "instrument_version": R(VER, "Version"),
        "project_id": U(),
        "preset_reference": NULL(U()),
        "preset_required": B(),
        "input_configuration": O({"input_channels": I(0, 64), "midi_input": B()}, ["input_channels", "midi_input"]),
        "output_configuration": O({"output_channels": I(1, 64)}, ["output_channels"]),
        "parameter_state": OBJ(),
        "dependencies": A(O({"dependency_id": S(1, 128), "dependency_type": E("PLUGIN", "PRESET", "SAMPLE_ASSET"),
                             "dependency_reference": S(1, 256), "status": E("AVAILABLE", "MISSING", "UNSUPPORTED")},
                            ["dependency_id", "dependency_type", "dependency_reference", "status"])),
        "lifecycle_status": LC,
    }, ["instrument_id", "instrument_type", "instrument_version", "project_id", "preset_reference", "preset_required",
        "input_configuration", "output_configuration", "parameter_state", "dependencies", "lifecycle_status"])
    return family("instrument", "MFX-SCH-011", "MFX Instrument", "Virtual instrument and preset configuration with dependency reporting.",
                  "MFX-INSTRUMENTS", [ins], {})


# ------------------------------------------------------------------ 012 Vocal
PROC_CATS = ["PITCH_CORRECTION", "TIMING_CORRECTION", "FORMANT_PROCESSING", "NATURAL_ENHANCEMENT", "VOICE_TRANSFORMATION",
             "HARMONIZATION", "NOISE_REDUCTION", "VOCAL_EFFECTS"]


def build_vocal():
    vs = rec("VOCAL_SESSION", "VocalSessionBody", {
        "vocal_session_id": U(),
        "project_id": U(),
        "recording_references": A({"$ref": "#/$defs/Recording"}),
        "takes": A({"$ref": "#/$defs/Take"}),
        "processing_configuration": O({
            "categories": A(E(*PROC_CATS), unique=True),
            "voice_model_authorization_ids": A(U(), unique=True),
        }, ["categories"]),
        "timeline_reference": NULL(U()),
        "lifecycle_status": LC,
    }, ["vocal_session_id", "project_id", "recording_references", "takes", "processing_configuration", "timeline_reference", "lifecycle_status"],
        "Original recordings remain separate from derived outputs; every derived output identifies its source lineage.")
    vma = rec("VOICE_MODEL_AUTHORIZATION", "VoiceModelAuthorizationBody", {
        "model_id": R(IDS, "ModelId"),
        "model_owner_id": R(IDS, "UserId"),
        "authorization_id": U(),
        "authorized_scope": A(E("VOICE_TRANSFORMATION", "HARMONIZATION", "VOCAL_GENERATION"), min_items=1, unique=True),
        "permitted_purpose": S(1, 500),
        "expiration": TSV(),
        "revocation_status": E("ACTIVE", "REVOKED"),
        "model_version": R(VER, "Version"),
        "lifecycle_status": LC,
    }, ["model_id", "model_owner_id", "authorization_id", "authorized_scope", "permitted_purpose", "expiration",
        "revocation_status", "model_version", "lifecycle_status"],
        "Model availability is not authorization. Revocation does not delete original recordings.")
    return family("vocal", "MFX-SCH-012", "MFX Vocal",
                  "Vocal sessions, recordings, takes, processing configuration and authorized voice-model records.",
                  "MFX-VOICE-STUDIO", [vs, vma],
                  {"Recording": O({"recording_id": U(), "source_asset_id": U(), "recording_format": S(1, 64),
                                   "sample_rate": SR, "channel_count": I(1, 64), "recording_timestamp": TSV(),
                                   "source_identity": O({"identity_reference": S(1, 128), "consent_reference": NULL(S(1, 256))},
                                                        ["identity_reference"])},
                                  ["recording_id", "source_asset_id", "recording_format", "sample_rate", "channel_count",
                                   "recording_timestamp", "source_identity"]),
                   "Take": O({"take_id": U(), "recording_id": U(), "take_number": I(1), "timeline_position": MT,
                              "take_status": E("RECORDED", "SELECTED", "REJECTED", "PROCESSED"),
                              "processing_reference": NULL(U())},
                             ["take_id", "recording_id", "take_number", "timeline_position", "take_status"])})


# ------------------------------------------------------------------ 013 AI operation
AI_TASKS = ["PROMPT_TO_MIX", "AI_DJ", "PRODUCER", "ARRANGER", "REMIX", "STEMS", "VOCAL", "MASTERING", "ANALYSIS"]
AI_STATES = ["REQUESTED", "ANALYZING", "PROPOSED", "VALIDATING", "AWAITING_AUTHORIZATION", "AUTHORIZED", "EXECUTING", "COMPLETED", "FAILED", "CANCELLED", "REVOKED"]
REF_TYPES = ["ASSET", "PROJECT", "TIMELINE", "REVISION", "VOCAL_SESSION", "MIDI_SEQUENCE", "DECK", "MIXER", "RENDER_JOB"]


def build_ai_operation():
    ai = rec("AI_OPERATION", "AiOperationBody", {
        "operation_id": U(),
        "project_id": U(),
        "requester_id": R(IDS, "UserId"),
        "provider_id": S(1, 128),
        "model_id": R(IDS, "ModelId"),
        "model_version": R(VER, "Version"),
        "task_type": E(*AI_TASKS),
        "input_references": A(O({"reference_type": E(*REF_TYPES), "reference_id": U()}, ["reference_type", "reference_id"])),
        "proposed_actions": A({"$ref": "#/$defs/ProposedAction"}),
        "authorization_reference": NULL(U()),
        "execution_status": E(*AI_STATES),
        "output_references": A(O({"reference_type": E(*REF_TYPES), "reference_id": U()}, ["reference_type", "reference_id"])),
        "provider_substitutions": A(O({"original_provider_id": S(1, 128), "substituted_provider_id": S(1, 128), "reason": S(1, 500)},
                                      ["original_provider_id", "substituted_provider_id", "reason"])),
        "lifecycle_status": LC,
    }, ["operation_id", "project_id", "requester_id", "provider_id", "model_id", "model_version", "task_type",
        "input_references", "proposed_actions", "authorization_reference", "execution_status", "output_references", "lifecycle_status"],
        "Recommendations remain distinguishable from execution. Consequential operations must reference authorization.")
    pa = O({"action_id": U(), "action_type": S(1, 64), "target_type": E(*REF_TYPES), "target_id": U(),
            "consequential": B()}, ["action_id", "action_type", "target_type", "target_id", "consequential"], closed=True)
    return family("ai-operation", "MFX-SCH-013", "MFX AI Operation",
                  "AI requests, proposals, validations, authorization references, executions and results.",
                  "MFX-AI-DIRECTOR", [ai], {"ProposedAction": pa}, alias_of_id=[])


# ------------------------------------------------------------------ 014 Effects
EFFECT_TYPES = ["EQ", "COMPRESSION", "LIMITING", "REVERB", "DELAY", "FILTER", "DISTORTION", "MODULATION", "STEREO", "VOCAL_PROCESSING", "OTHER"]


def build_effects():
    fx = rec("EFFECTS_CHAIN", "EffectsChainBody", {
        "effects_chain_id": U(),
        "project_id": U(),
        "revision_id": U(),
        "processing_order": A(U(), unique=True),
        "effect_instances": A({"$ref": "#/$defs/EffectInstance"}),
        "lifecycle_status": LC,
    }, ["effects_chain_id", "project_id", "revision_id", "processing_order", "effect_instances", "lifecycle_status"],
        "processing_order is explicit; it must be a permutation of effect_instances.")
    ei = O({"effect_id": U(), "effect_type": E(*EFFECT_TYPES), "effect_version": R(VER, "Version"),
            "parameters": OBJ(), "input_reference": NULL(U()), "output_reference": NULL(U()), "automation_reference": NULL(U())},
           ["effect_id", "effect_type", "effect_version", "parameters", "input_reference", "output_reference", "automation_reference"])
    return family("effects", "MFX-SCH-014", "MFX Effects", "Effects chains with explicit processing order and effect instances.",
                  "MFX-FX", [fx], {"EffectInstance": ei})


# ------------------------------------------------------------------ 015 Plugin
PLUGIN_PLATFORMS = ["WINDOWS", "ANDROID", "IOS", "WEB"]
PLUGIN_CATEGORIES = ["EFFECT", "INSTRUMENT", "ANALYZER", "PROVIDER", "OTHER"]
CONTRACT_REF = O({"contract_id": S(1, 64, r"^MFX-CONTRACT-\d{3}$"), "contract_version": R(VER, "Version")}, ["contract_id", "contract_version"])
PLUGIN_DEP = O({"plugin_id": U(), "version_range": S(1, 64)}, ["plugin_id", "version_range"])


def build_plugin():
    pl = rec("PLUGIN", "PluginBody", {
        "plugin_id": U(),
        "publisher_id": S(1, 128),
        "plugin_name": S(1, 128),
        "version": R(VER, "Version"),
        "interface_version": R(VER, "Version"),
        "category": E(*PLUGIN_CATEGORIES),
        "supported_platforms": A(E(*PLUGIN_PLATFORMS), min_items=1, unique=True),
        "dependencies": A({"$ref": "#/$defs/PluginDependency"}),
        "permissions": A(PERM, unique=True),
        "input_contract": {"$ref": "#/$defs/ContractRef"},
        "output_contract": {"$ref": "#/$defs/ContractRef"},
        "resource_requirements": OBJ(),
        "lifecycle_status": E("DISCOVERED", "INSPECTED", "VALIDATED", "AUTHORIZED", "LOADED", "DISABLED", "FAILED"),
    }, ["plugin_id", "publisher_id", "plugin_name", "version", "interface_version", "category", "supported_platforms",
        "dependencies", "permissions", "input_contract", "output_contract", "resource_requirements", "lifecycle_status"],
        "Plugin lifecycle is specialised (DISCOVERED..FAILED); it refines the envelope lifecycle string.")
    return family("plugin", "MFX-SCH-015", "MFX Plugin",
                  "Plugin identity, capability, compatibility, dependency and permission requirements.",
                  "MFX-PLUGIN", [pl],
                  {"ContractRef": CONTRACT_REF, "PluginDependency": PLUGIN_DEP},
                  lifecycle_note="Specialised lifecycle; envelope lifecycle_status is refined by this family.")


# ------------------------------------------------------------------ 016 Render
def build_render():
    rj = rec("RENDER_JOB", "RenderJobBody", {
        "job_id": U(),
        "project_id": U(),
        "source_revision_id": U(),
        "source_asset_ids": A(U(), min_items=1, unique=True),
        "render_type": E("AUDIO", "STEMS", "MASTER", "VOCAL", "VIDEO", "VISUAL", "ALTERNATE_MIX", "PREVIEW"),
        "output_format": S(1, 32, r"^[a-z0-9]+$"),
        "sample_rate": SR,
        "bit_depth": NULL({"type": "integer", "enum": [16, 24, 32]}),
        "channel_configuration": O({"channel_count": I(1, 64), "channel_layout": S(1, 64)}, ["channel_count"]),
        "processing_configuration": OBJ(),
        "requester_id": R(IDS, "UserId"),
        "authorization_id": U(),
        "job_status": E("QUEUED", "VALIDATING", "PROCESSING", "FINALIZING", "COMPLETED", "FAILED", "CANCELLED"),
        "output_asset_id": NULL(U()),
        "error_reference": NULL(U()),
        "lifecycle_status": LC,
    }, ["job_id", "project_id", "source_revision_id", "source_asset_ids", "render_type", "output_format", "sample_rate",
        "bit_depth", "channel_configuration", "processing_configuration", "requester_id", "authorization_id",
        "job_status", "output_asset_id", "error_reference", "lifecycle_status"],
        "Ownership: MFX-SCH-016 owner is UNRESOLVED (see reports/unresolved-issues.md, UD-001).")
    return family("render", "MFX-SCH-016", "MFX Render",
                  "Durable audio, video and production rendering job records with output registration.",
                  "MFX-RENDER-API",
                  [rj], {}, owner_status="CONFLICT_UNRESOLVED",
                  owner_alternatives=["MFX-RENDER-API (MFX-DJ-OWNERSHIP-001 section 7)", "Proposed MFX-RENDER-ENGINE (brief table)"])


# ------------------------------------------------------------------ 017 Preservation
TRANSFORM_STATES = ["PROPOSED", "VALIDATED", "AUTHORIZED", "EXECUTING", "COMPLETED", "FAILED", "CANCELLED", "REVOKED"]


def build_preservation():
    pr = rec("PRESERVATION_RECORD", "PreservationRecordBody", {
        "preservation_id": U(),
        "project_id": U(),
        "artifact_id": U(),
        "revision_id": U(),
        "content_hash": HASHREF(),
        "hash_algorithm": S(1, 32),
        "source_references": A(U(), unique=True),
        "transformation_id": NULL(U()),
        "storage_reference": S(1, 2048),
        "preservation_status": PRES,
        "integrity_status": INTEG,
        "availability_status": AVAIL,
        "timestamp": TSV(),
        "lifecycle_status": LC,
    }, ["preservation_id", "project_id", "artifact_id", "revision_id", "content_hash", "hash_algorithm", "source_references",
        "transformation_id", "storage_reference", "preservation_status", "integrity_status", "timestamp", "lifecycle_status"],
        "A hash does not establish availability, ownership, permission, authorization, usability or reconstructability.")
    tr = rec("TRANSFORMATION_RECORD", "TransformationRecordBody", {
        "transformation_id": U(),
        "operation_id": U(),
        "source_artifact_ids": A(U(), unique=True),
        "output_artifact_ids": A(U(), min_items=1, unique=True),
        "producing_component": S(1, 128),
        "component_version": R(VER, "Version"),
        "operation_version": R(VER, "Version"),
        "parameters_reference": NULL(S(1, 256)),
        "requester_id": R(IDS, "UserId"),
        "authorization_id": NULL(U()),
        "execution_status": E(*TRANSFORM_STATES),
        "created_at": TSV(),
        "completed_at": NULL(TSV()),
        "lifecycle_status": LC,
    }, ["transformation_id", "operation_id", "source_artifact_ids", "output_artifact_ids", "producing_component",
        "component_version", "operation_version", "parameters_reference", "requester_id", "authorization_id",
        "execution_status", "created_at", "completed_at", "lifecycle_status"],
        "Transformation outputs are new artifacts; source artifacts are never overwritten.")
    return family("preservation", "MFX-SCH-017", "MFX Preservation",
                  "Preservation records, integrity records and transformation lineage.",
                  "MFX-PRESERVE", [pr, tr], {}, alias_of_id=["preservation_id"])


# ------------------------------------------------------------------ 018 Synchronization
SYNC_STATES = ["PENDING", "TRANSFERRING", "VALIDATING", "COMPLETED", "CONFLICT", "FAILED", "CANCELLED"]


def build_synchronization():
    sy = rec("SYNCHRONIZATION_RECORD", "SynchronizationRecordBody", {
        "sync_id": U(),
        "project_id": U(),
        "source_device_id": U(),
        "destination_device_id": U(),
        "source_revision_id": U(),
        "destination_revision_id": U(),
        "synchronization_status": E(*SYNC_STATES),
        "conflict_policy": E("RETAIN_ALL_REVISIONS", "MANUAL_RESOLUTION_REQUIRED"),
        "timestamp": TSV(),
        "conflict_ids": A(U(), unique=True),
        "asset_transfers": A(O({"asset_id": U(), "content_hash": HASHREF(),
                                "transfer_status": E("PENDING", "TRANSFERRED", "VERIFIED", "FAILED")},
                               ["asset_id", "content_hash", "transfer_status"])),
        "lifecycle_status": LC,
    }, ["sync_id", "project_id", "source_device_id", "destination_device_id", "source_revision_id", "destination_revision_id",
        "synchronization_status", "conflict_policy", "timestamp", "conflict_ids", "asset_transfers", "lifecycle_status"],
        "Project synchronization only. Musical beat synchronization is a separate concern. Last-write-wins is not a permitted policy.")
    cf = rec("SYNC_CONFLICT", "SyncConflictBody", {
        "conflict_id": U(),
        "project_id": U(),
        "source_revision_id": U(),
        "destination_revision_id": U(),
        "affected_record_ids": A(U(), min_items=1, unique=True),
        "conflict_type": E("CONCURRENT_EDIT", "DELETE_MODIFY", "TIMELINE_DIVERGENCE", "ASSET_DIVERGENCE", "OTHER"),
        "detection_timestamp": TSV(),
        "resolution_status": E("UNRESOLVED", "RESOLVED", "DEFERRED"),
        "resolution_reference": NULL(U()),
        "lifecycle_status": LC,
    }, ["conflict_id", "project_id", "source_revision_id", "destination_revision_id", "affected_record_ids", "conflict_type",
        "detection_timestamp", "resolution_status", "resolution_reference", "lifecycle_status"],
        "Conflicting revisions are retained. Ambiguous merges require explicit resolution.")
    return family("synchronization", "MFX-SCH-018", "MFX Synchronization",
                  "Cross-device project synchronization and conflict records.",
                  "MFX-SYNC-API", [sy, cf], {}, owner_status="CONFLICT_UNRESOLVED",
                  owner_alternatives=["MFX-SYNC-API (MFX-DJ-OWNERSHIP-001 section 7)"])


ALL_FAMILIES = [
    build_project, build_ownership, build_asset, build_audio, build_deck, build_mixer, build_music_analysis,
    build_timeline, build_midi, build_beat_pad, build_instrument, build_vocal, build_ai_operation, build_effects,
    build_plugin, build_render, build_preservation, build_synchronization,
]
