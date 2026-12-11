"""Semantic validation (Layer 2): rules that JSON Schema cannot express for a single record.

Each finding is a dict: {"level": "ERROR"|"WARNING", "code": str, "path": str, "message": str}.
ERROR findings make the semantic layer INVALID. WARNING findings make it VALID_WITH_WARNINGS.
"""
import re
from datetime import datetime, timedelta, timezone

from .timing import TimingError, validate_tempo_map

ALIAS_FIELDS = {
    "PROJECT": "project_id",
    "PROJECT_REVISION": "revision_id",
    "ASSET": "asset_id",
    "TIMELINE": "timeline_id",
    "PRESERVATION_RECORD": "preservation_id",
}

KNOWN_PLATFORMS = {"WINDOWS", "ANDROID", "IOS", "WEB", "MACOS", "LINUX"}
KNOWN_TIMELINE_EVENT_TYPES = {"CLIP", "MIDI_REGION", "AUTOMATION_POINT", "MARKER", "BEAT_PAD_PERFORMANCE",
                              "VOCAL_TAKE", "STEM_REGION", "REFERENCE_MARKER", "VIDEO_CLIP", "INSTRUMENT_REGION"}
FORBIDDEN_KEY_RE = re.compile(r"(?i)(api[_-]?key|password|passwd|secret|token|credential|private[_-]?key)")
TS_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.(\d{1,9}))?(Z|[+-]\d{2}:\d{2})$")
TIMESTAMP_FIELDS = {"created_at", "updated_at", "timestamp", "created_at", "completed_at", "started_at",
                    "decision_timestamp", "expiration", "analysis_timestamp", "detection_timestamp",
                    "recording_timestamp", "clock_timestamp", "recorded_at"}


def finding(level, code, path, message):
    return {"level": level, "code": code, "path": path, "message": message}


def parse_timestamp(value):
    """Return an aware datetime for a valid RFC 3339 timestamp, or None if the calendar/offset is invalid."""
    if not isinstance(value, str):
        return None
    m = TS_RE.match(value)
    if not m:
        return None
    y, mo, d, h, mi, s = (int(m.group(i)) for i in range(1, 7))
    frac = m.group(7) or ""
    micro = int((frac + "000000")[:6]) if frac else 0
    tz = m.group(8)
    if tz == "Z":
        tzinfo = timezone.utc
    else:
        sign = 1 if tz[0] == "+" else -1
        oh, om = int(tz[1:3]), int(tz[4:6])
        if oh > 23 or om > 59:
            return None
        tzinfo = timezone(sign * timedelta(hours=oh, minutes=om))
    try:
        return datetime(y, mo, d, h, mi, s, micro, tzinfo=tzinfo)
    except ValueError:
        return None


def _walk_keys(obj, path=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield path + "/" + str(k), k, v
            yield from _walk_keys(v, path + "/" + str(k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            yield from _walk_keys(v, f"{path}/{i}")


def semantic_findings(record, record_type, now=None):
    f = []
    _common(record, f)
    handler = HANDLERS.get(record_type)
    if handler:
        handler(record, f)
    return f


def _common(rec, f):
    for path, key, _ in _walk_keys(rec):
        if FORBIDDEN_KEY_RE.search(str(key)):
            f.append(finding("ERROR", "CREDENTIAL_IN_RECORD", path,
                             "credential-like key is not permitted in persistent or operation records"))
    for name in TIMESTAMP_FIELDS:
        if name in rec and rec[name] is not None:
            if parse_timestamp(rec[name]) is None:
                f.append(finding("ERROR", "INVALID_TIMESTAMP", f"/{name}",
                                 f"timestamp {rec[name]!r} is not a valid calendar date-time with timezone"))
    c, u = parse_timestamp(rec.get("created_at")), parse_timestamp(rec.get("updated_at"))
    if c and u and u < c:
        f.append(finding("ERROR", "TIME_RANGE_INVALID", "/updated_at", "updated_at precedes created_at"))
    rt = rec.get("record_type")
    if rt in ALIAS_FIELDS:
        alias = ALIAS_FIELDS[rt]
        if alias in rec and rec[alias] != rec.get("id"):
            f.append(finding("ERROR", "ALIAS_MISMATCH", f"/{alias}",
                             f"{alias} is an alias of id and must equal id (alias={rec[alias]!r}, id={rec.get('id')!r})"))


def _h_project(r, f):
    if isinstance(r.get("schema_versions"), dict) and "MFX-SCH-001" not in r["schema_versions"]:
        f.append(finding("ERROR", "SCHEMA_VERSION_MISSING", "/schema_versions", "schema_versions must declare MFX-SCH-001"))
    for k in (r.get("platform_requirements") or {}):
        if k.upper() not in KNOWN_PLATFORMS:
            f.append(finding("WARNING", "UNSUPPORTED_PLATFORM", f"/platform_requirements/{k}",
                             f"platform requirement {k!r} is not supported by this validator version"))


def _h_project_revision(r, f):
    if r.get("parent_revision_id") is not None and r["parent_revision_id"] == r.get("revision_id"):
        f.append(finding("ERROR", "SELF_REFERENCE", "/parent_revision_id", "revision cannot be its own parent"))


def _h_asset(r, f):
    ch = r.get("content_hash") or {}
    if r.get("hash_algorithm") != ch.get("algorithm"):
        f.append(finding("ERROR", "HASH_ALGORITHM_MISMATCH", "/hash_algorithm",
                         "hash_algorithm must agree with content_hash.algorithm"))
    src = r.get("source_asset_ids", [])
    cls = r.get("source_classification")
    if cls == "ORIGINAL" and src:
        f.append(finding("ERROR", "ORIGINAL_HAS_SOURCES", "/source_asset_ids",
                         "ORIGINAL assets have no source assets; originals must not be derived"))
    if cls in ("DERIVED", "RENDERED") and not src:
        f.append(finding("ERROR", "LINEAGE_MISSING", "/source_asset_ids", f"{cls} assets must retain lineage"))
    if r.get("asset_id") in src:
        f.append(finding("ERROR", "SELF_REFERENCE", "/source_asset_ids", "asset cannot be its own source"))
    if r.get("preservation_status") in ("PRESERVED", "VERIFIED") and r.get("availability_status") != "AVAILABLE":
        f.append(finding("ERROR", "PRESERVED_BUT_UNAVAILABLE", "/availability_status",
                         "a hash or preservation status does not establish availability; asset must be AVAILABLE"))


def _h_audio_device(r, f):
    cfg = r.get("current_configuration")
    if cfg:
        if cfg["sample_rate"] not in r.get("supported_sample_rates", []):
            f.append(finding("ERROR", "UNSUPPORTED_SAMPLE_RATE", "/current_configuration/sample_rate",
                             "sample rate is not supported by the active device"))
        if cfg["channel_count"] not in r.get("supported_channel_counts", []):
            f.append(finding("ERROR", "UNSUPPORTED_CHANNEL_COUNT", "/current_configuration/channel_count",
                             "channel count is not supported by the device"))
        if "sample_format" in cfg and cfg["sample_format"] not in r.get("supported_formats", []):
            f.append(finding("ERROR", "UNSUPPORTED_FORMAT", "/current_configuration/sample_format",
                             "sample format is not supported by the device"))
    if r.get("device_status") == "ACTIVE" and not cfg:
        f.append(finding("ERROR", "ACTIVE_WITHOUT_CONFIGURATION", "/current_configuration",
                         "an ACTIVE device must have a current configuration (discovery is not activation)"))


def _h_audio_channel(r, f):
    cid = r.get("channel_id")
    for group in ("input_routes", "output_routes"):
        seen = set()
        for i, route in enumerate(r.get(group, [])):
            if route["endpoint_id"] == cid:
                f.append(finding("ERROR", "ROUTE_SELF_LOOP", f"/{group}/{i}", "routing graph contains a self-connection"))
            key = (route["endpoint_id"], route["endpoint_type"])
            if key in seen:
                f.append(finding("WARNING", "DUPLICATE_ROUTE", f"/{group}/{i}", "duplicate route entry"))
            seen.add(key)


def _h_audio_timing(r, f):
    if r.get("buffer_position", 0) < 0:
        f.append(finding("ERROR", "NEGATIVE_POSITION", "/buffer_position", "buffer position must be >= 0"))


def _h_deck(r, f):
    st = r.get("playback_state")
    loaded = r.get("loaded_asset_id")
    if st == "EMPTY" and loaded is not None:
        f.append(finding("ERROR", "STATE_CONFLICT", "/loaded_asset_id", "EMPTY deck cannot have a loaded asset"))
    if st in ("LOADED", "PLAYING", "PAUSED", "STOPPED") and loaded is None:
        f.append(finding("ERROR", "STATE_CONFLICT", "/loaded_asset_id", f"{st} deck requires a loaded asset"))
    if st in ("PLAYING", "PAUSED", "STOPPED") and r.get("playback_position") is None:
        f.append(finding("ERROR", "STATE_CONFLICT", "/playback_position", f"{st} deck requires a playback position"))
    pp = r.get("playback_position")
    loop = r.get("loop_configuration")
    if loop:
        li, lo = loop["loop_in"], loop["loop_out"]
        if li["audio_clock_id"] != lo["audio_clock_id"] or li["sample_rate"] != lo["sample_rate"]:
            f.append(finding("ERROR", "CLOCK_DOMAIN_MISMATCH", "/loop_configuration",
                             "loop boundaries must share audio_clock_id and sample_rate"))
        elif lo["sample_position"] <= li["sample_position"]:
            f.append(finding("ERROR", "LOOP_BOUNDS_INVALID", "/loop_configuration", "loop_out must be after loop_in"))
    for i, cue in enumerate(r.get("cue_points", [])):
        pos = cue["position"]
        if pp and (pos["audio_clock_id"] != pp["audio_clock_id"] or pos["sample_rate"] != pp["sample_rate"]):
            f.append(finding("ERROR", "CLOCK_DOMAIN_MISMATCH", f"/cue_points/{i}/position",
                             "cue point must be in the same clock domain as the deck playback position"))


def _h_mixer(r, f):
    ids = [c["channel_id"] for c in r.get("channel_assignments", [])]
    if len(ids) != len(set(ids)):
        f.append(finding("ERROR", "DUPLICATE_ID", "/channel_assignments", "channel assignments must be unique per channel"))


def _h_music_analysis(r, f):
    st = r.get("analysis_status")
    has_result = any(r.get(k) is not None for k in ("bpm", "key", "beat_grid"))
    if st == "COMPLETED" and not has_result:
        f.append(finding("ERROR", "COMPLETED_WITHOUT_RESULTS", "/analysis_status",
                         "COMPLETED analysis must contain at least one result"))
    rev = r.get("analysis_revision", 1)
    sup = r.get("supersedes_analysis_id")
    if rev == 1 and sup is not None:
        f.append(finding("ERROR", "REVISION_LINEAGE", "/supersedes_analysis_id", "first analysis revision cannot supersede another"))
    if rev > 1 and sup is None:
        f.append(finding("ERROR", "REVISION_LINEAGE", "/supersedes_analysis_id", "reanalysis must reference the superseded result"))
    if sup is not None and sup == r.get("analysis_id"):
        f.append(finding("ERROR", "SELF_REFERENCE", "/supersedes_analysis_id", "analysis cannot supersede itself"))
    for name in ("bpm", "key", "vocal_activity", "instrumental_activity"):
        v = r.get(name)
        if isinstance(v, dict) and v.get("confidence") == 1:
            f.append(finding("WARNING", "CERTAINTY_CLAIM", f"/{name}/confidence", "confidence 1.0 represents certainty; estimates should not"))
    grid = r.get("beat_grid")
    if grid:
        pos = grid["beat_sample_positions"]
        if any(b <= a for a, b in zip(pos, pos[1:])):
            f.append(finding("ERROR", "ORDERING_INVALID", "/beat_grid/beat_sample_positions", "beat positions must be strictly increasing"))
    secs = r.get("musical_sections", [])
    for i, s in enumerate(secs):
        if s["end_sample"] <= s["start_sample"]:
            f.append(finding("ERROR", "TIME_RANGE_INVALID", f"/musical_sections/{i}", "section end must be after start"))
    for a, b in zip(secs, secs[1:]):
        if b["start_sample"] < a["start_sample"]:
            f.append(finding("ERROR", "ORDERING_INVALID", "/musical_sections", "sections must be ordered by start"))
            break


def _h_timeline(r, f):
    try:
        validate_tempo_map(r.get("tempo_map", []))
    except TimingError as e:
        f.append(finding("ERROR", "TEMPO_MAP_INVALID", "/tempo_map", str(e)))
    sigs = r.get("time_signature_map", [])
    starts = [s["start_tick"] for s in sigs]
    if not starts or starts[0] != 0 or any(b <= a for a, b in zip(starts, starts[1:])):
        f.append(finding("ERROR", "TIME_SIGNATURE_MAP_INVALID", "/time_signature_map",
                         "time-signature map must start at tick 0 and be strictly increasing"))
    track_ids = [t["track_id"] for t in r.get("tracks", [])]
    if len(track_ids) != len(set(track_ids)):
        f.append(finding("ERROR", "DUPLICATE_ID", "/tracks", "track IDs must be unique within the timeline"))
    event_ids = []
    for ti, t in enumerate(r.get("tracks", [])):
        prev_start = None
        for ei, e in enumerate(t.get("events", [])):
            event_ids.append(e["event_id"])
            p = f"/tracks/{ti}/events/{ei}"
            if e["end_ticks"] < e["start_ticks"]:
                f.append(finding("ERROR", "TIME_RANGE_INVALID", p, "event end precedes start"))
            if e["track_id"] != t["track_id"]:
                f.append(finding("ERROR", "REFERENCE_MISMATCH", p + "/track_id", "event track_id must equal containing track"))
            if prev_start is not None and e["start_ticks"] < prev_start:
                f.append(finding("ERROR", "ORDERING_INVALID", p, "events must be ordered by start_ticks within a track"))
            prev_start = e["start_ticks"]
            if e["event_type"] not in KNOWN_TIMELINE_EVENT_TYPES:
                f.append(finding("WARNING", "UNKNOWN_EVENT_TYPE", p + "/event_type",
                                 f"event type {e['event_type']!r} is unknown; preserved without interpretation"))
    if len(event_ids) != len(set(event_ids)):
        f.append(finding("ERROR", "DUPLICATE_ID", "/tracks", "event IDs must be unique within the timeline"))


def _h_midi(r, f):
    rep = (r.get("channel_configuration") or {}).get("channel_representation")
    evs = r.get("events", [])
    ids = [e["event_id"] for e in evs]
    if len(ids) != len(set(ids)):
        f.append(finding("ERROR", "DUPLICATE_ID", "/events", "MIDI event IDs must be unique"))
    ts = [e["timestamp"] for e in evs]
    if any(b < a for a, b in zip(ts, ts[1:])):
        f.append(finding("ERROR", "ORDERING_INVALID", "/events", "MIDI events must be ordered by timestamp"))
    for i, e in enumerate(evs):
        ch = e.get("channel")
        if ch is not None and rep == "ONE_BASED_1_16" and not (1 <= ch <= 16):
            f.append(finding("ERROR", "CHANNEL_OUT_OF_RANGE", f"/events/{i}/channel", "channel outside 1..16 for ONE_BASED representation"))
        if e["event_type"] == "OTHER":
            f.append(finding("WARNING", "UNKNOWN_MIDI_EVENT", f"/events/{i}", "unknown MIDI event retained as raw data"))


def _h_beat_pad(r, f):
    pads = r.get("pad_assignments", [])
    pad_ids = [p["pad_id"] for p in pads]
    numbers = [p["pad_number"] for p in pads]
    if len(pad_ids) != len(set(pad_ids)):
        f.append(finding("ERROR", "DUPLICATE_ID", "/pad_assignments", "pad identities must be unique"))
    if len(numbers) != len(set(numbers)):
        f.append(finding("ERROR", "DUPLICATE_ID", "/pad_assignments", "pad numbers must be unique"))
    known = set(pad_ids)
    seen = {}
    for i, m in enumerate(r.get("input_mappings", [])):
        if m["pad_id"] not in known:
            f.append(finding("ERROR", "REFERENCE_UNRESOLVED", f"/input_mappings/{i}/pad_id", "mapping references unknown pad"))
        key = (m["input_kind"], m["input_key"])
        if key in seen and seen[key] != m["pad_id"] and not m.get("allow_shared_input"):
            f.append(finding("ERROR", "INPUT_MAPPING_CONFLICT", f"/input_mappings/{i}", "input is mapped to conflicting pads"))
        seen.setdefault(key, m["pad_id"])
    pattern_ids = []
    all_event_ids = []
    for pi, p in enumerate(r.get("sequencer_configuration", {}).get("patterns", [])):
        pattern_ids.append(p["pattern_id"])
        if p["quantization_ticks"] > p["pattern_length_ticks"]:
            f.append(finding("ERROR", "TIMING_INVALID", f"/sequencer_configuration/patterns/{pi}", "quantization exceeds pattern length"))
        for si, s in enumerate(p["step_events"]):
            if s["pad_id"] not in known:
                f.append(finding("ERROR", "REFERENCE_UNRESOLVED", f"/sequencer_configuration/patterns/{pi}/step_events/{si}", "unknown pad"))
        ev_ids = []
        for ei, e in enumerate(p["performance_events"]):
            ev_ids.append(e["event_id"])
            all_event_ids.append(e["event_id"])
            if e["pad_id"] not in known:
                f.append(finding("ERROR", "REFERENCE_UNRESOLVED", f"/sequencer_configuration/patterns/{pi}/performance_events/{ei}", "unknown pad"))
            if e["trigger_ticks"] >= p["pattern_length_ticks"]:
                f.append(finding("WARNING", "OUTSIDE_PATTERN", f"/sequencer_configuration/patterns/{pi}/performance_events/{ei}",
                                 "trigger lies outside the pattern length"))
        if len(ev_ids) != len(set(ev_ids)):
            f.append(finding("ERROR", "DUPLICATE_ID", f"/sequencer_configuration/patterns/{pi}", "performance event IDs must be unique within a pattern"))
    if len(pattern_ids) != len(set(pattern_ids)):
        f.append(finding("ERROR", "DUPLICATE_ID", "/sequencer_configuration/patterns", "pattern IDs must be unique"))
    if len(all_event_ids) != len(set(all_event_ids)):
        f.append(finding("ERROR", "DUPLICATE_ID", "/sequencer_configuration", "performance event identity must be preserved across patterns"))


def _h_instrument(r, f):
    if r.get("preset_required") and r.get("preset_reference") is None:
        f.append(finding("ERROR", "REQUIRED_PRESET_MISSING", "/preset_reference", "required preset must be identified"))
    for i, d in enumerate(r.get("dependencies", [])):
        if d["status"] == "MISSING":
            f.append(finding("WARNING", "MISSING_DEPENDENCY", f"/dependencies/{i}", "dependency is missing and must be reported"))
        if d["status"] == "UNSUPPORTED":
            f.append(finding("WARNING", "UNSUPPORTED_DEPENDENCY", f"/dependencies/{i}", "unsupported dependency; no silent replacement"))


def _h_vocal(r, f):
    rec_ids = [x["recording_id"] for x in r.get("recording_references", [])]
    if len(rec_ids) != len(set(rec_ids)):
        f.append(finding("ERROR", "DUPLICATE_ID", "/recording_references", "recording IDs must be unique"))
    take_ids = [t["take_id"] for t in r.get("takes", [])]
    if len(take_ids) != len(set(take_ids)):
        f.append(finding("ERROR", "DUPLICATE_ID", "/takes", "take IDs must be unique"))
    seen = set()
    for i, t in enumerate(r.get("takes", [])):
        if t["recording_id"] not in rec_ids:
            f.append(finding("ERROR", "REFERENCE_UNRESOLVED", f"/takes/{i}/recording_id", "take references unknown recording"))
        key = (t["recording_id"], t["take_number"])
        if key in seen:
            f.append(finding("ERROR", "DUPLICATE_ID", f"/takes/{i}/take_number", "take number repeated for recording"))
        seen.add(key)
    cfg = r.get("processing_configuration", {})
    if "VOICE_TRANSFORMATION" in cfg.get("categories", []) and not cfg.get("voice_model_authorization_ids"):
        f.append(finding("ERROR", "VOICE_MODEL_AUTHORIZATION_MISSING", "/processing_configuration/voice_model_authorization_ids",
                         "voice-model use must reference an authorization record"))


def _h_voice_model_auth(r, f):
    created = parse_timestamp(r.get("created_at"))
    exp = parse_timestamp(r.get("expiration"))
    if created and exp and exp <= created:
        f.append(finding("ERROR", "TIME_RANGE_INVALID", "/expiration", "expiration must be after creation"))


def _h_ai_operation(r, f):
    actions = r.get("proposed_actions", [])
    ids = [a["action_id"] for a in actions]
    if len(ids) != len(set(ids)):
        f.append(finding("ERROR", "DUPLICATE_ID", "/proposed_actions", "action IDs must be unique"))
    consequential = any(a["consequential"] for a in actions)
    st = r.get("execution_status")
    if consequential and st in ("AUTHORIZED", "EXECUTING", "COMPLETED") and r.get("authorization_reference") is None:
        f.append(finding("ERROR", "AUTHORIZATION_MISSING", "/authorization_reference",
                         f"consequential operation in state {st} must reference authorization"))
    if st == "EXECUTING" and not actions:
        f.append(finding("ERROR", "STATE_CONFLICT", "/proposed_actions", "executing operation must have proposed actions"))
    if st == "REQUESTED" and r.get("output_references"):
        f.append(finding("ERROR", "STATE_CONFLICT", "/output_references", "a REQUESTED operation cannot have outputs"))


def _h_effects(r, f):
    inst_ids = [e["effect_id"] for e in r.get("effect_instances", [])]
    if len(inst_ids) != len(set(inst_ids)):
        f.append(finding("ERROR", "DUPLICATE_ID", "/effect_instances", "effect IDs must be unique"))
    order = r.get("processing_order", [])
    if sorted(order) != sorted(inst_ids) or len(order) != len(set(order)):
        f.append(finding("ERROR", "PROCESSING_ORDER_INVALID", "/processing_order",
                         "processing_order must be an exact permutation of effect instance IDs"))
    for i, e in enumerate(r.get("effect_instances", [])):
        if e["effect_type"] == "OTHER":
            f.append(finding("WARNING", "UNSUPPORTED_EFFECT", f"/effect_instances/{i}", "effect type OTHER is not interpreted"))


def _h_plugin(r, f):
    if any(d["plugin_id"] == r.get("plugin_id") for d in r.get("dependencies", [])):
        f.append(finding("ERROR", "SELF_REFERENCE", "/dependencies", "plugin cannot depend on itself"))
    if len(r.get("permissions", [])) != len(set(r.get("permissions", []))):
        f.append(finding("ERROR", "DUPLICATE_ID", "/permissions", "permissions must be unique"))


def _h_render(r, f):
    st = r.get("job_status")
    if st == "COMPLETED" and r.get("output_asset_id") is None:
        f.append(finding("ERROR", "COMPLETED_WITHOUT_OUTPUT", "/output_asset_id", "COMPLETED render must identify a registered output asset"))
    if st == "FAILED" and r.get("error_reference") is None:
        f.append(finding("ERROR", "FAILED_WITHOUT_ERROR", "/error_reference", "FAILED render must carry an error reference"))
    if st != "COMPLETED" and r.get("output_asset_id") is not None:
        f.append(finding("ERROR", "STATE_CONFLICT", "/output_asset_id", "output asset exists before COMPLETED"))
    if st == "COMPLETED" and r.get("source_revision_id") is None:
        f.append(finding("ERROR", "REFERENCE_UNRESOLVED", "/source_revision_id", "completed render needs source revision"))


def _h_preservation(r, f):
    ps, ist = r.get("preservation_status"), r.get("integrity_status")
    if ps in ("PRESERVED", "VERIFIED") and ist != "VERIFIED":
        f.append(finding("ERROR", "PRESERVATION_WITHOUT_INTEGRITY", "/preservation_status",
                         f"{ps} requires integrity_status VERIFIED; a recorded hash alone does not establish preservation"))
    if ist in ("MISMATCH", "CORRUPTED") and ps in ("PRESERVED", "VERIFIED"):
        f.append(finding("ERROR", "PRESERVATION_MISMATCH", "/preservation_status", "mismatched integrity cannot be preserved or verified"))
    if r.get("hash_algorithm") != (r.get("content_hash") or {}).get("algorithm"):
        f.append(finding("ERROR", "HASH_ALGORITHM_MISMATCH", "/hash_algorithm", "hash_algorithm must agree with content_hash.algorithm"))
    if r.get("artifact_id") in r.get("source_references", []):
        f.append(finding("ERROR", "SELF_REFERENCE", "/source_references", "artifact cannot be its own source"))


def _h_transformation(r, f):
    src, out = set(r.get("source_artifact_ids", [])), set(r.get("output_artifact_ids", []))
    if src & out:
        f.append(finding("ERROR", "OVERWRITE_ATTEMPT", "/output_artifact_ids",
                         "transformation outputs must be new artifacts, not source artifacts"))
    st = r.get("execution_status")
    if st == "COMPLETED":
        if r.get("completed_at") is None:
            f.append(finding("ERROR", "STATE_CONFLICT", "/completed_at", "COMPLETED transformation requires completed_at"))
        else:
            a, b = parse_timestamp(r.get("created_at")), parse_timestamp(r.get("completed_at"))
            if a and b and b < a:
                f.append(finding("ERROR", "TIME_RANGE_INVALID", "/completed_at", "completed_at precedes created_at"))


def _h_sync(r, f):
    st = r.get("synchronization_status")
    if st == "CONFLICT" and not r.get("conflict_ids"):
        f.append(finding("ERROR", "STATE_CONFLICT", "/conflict_ids", "CONFLICT status requires at least one conflict record"))
    if st == "COMPLETED" and r.get("conflict_ids"):
        f.append(finding("ERROR", "STATE_CONFLICT", "/conflict_ids", "COMPLETED synchronization cannot have open conflict records"))
    if st == "COMPLETED":
        for i, t in enumerate(r.get("asset_transfers", [])):
            if t["transfer_status"] != "VERIFIED":
                f.append(finding("ERROR", "TRANSFER_NOT_VERIFIED", f"/asset_transfers/{i}", "asset transfer must be integrity-validated before COMPLETED"))
    if r.get("conflict_policy") not in ("RETAIN_ALL_REVISIONS", "MANUAL_RESOLUTION_REQUIRED"):
        f.append(finding("ERROR", "POLICY_INVALID", "/conflict_policy", "unsupported conflict policy"))


def _h_sync_conflict(r, f):
    if r.get("source_revision_id") == r.get("destination_revision_id"):
        f.append(finding("ERROR", "CONFLICT_NOT_RETAINED", "/destination_revision_id",
                         "a conflict must retain distinct source and destination revisions"))
    st, ref = r.get("resolution_status"), r.get("resolution_reference")
    if st == "RESOLVED" and ref is None:
        f.append(finding("ERROR", "STATE_CONFLICT", "/resolution_reference", "RESOLVED conflict requires a resolution reference"))
    if st == "UNRESOLVED" and ref is not None:
        f.append(finding("ERROR", "STATE_CONFLICT", "/resolution_reference", "UNRESOLVED conflict cannot have a resolution reference"))


def _h_user(r, f):
    perms = [(p["permission"], p.get("scope_project_id")) for p in r.get("permission_assignments", [])]
    if len(perms) != len(set(perms)):
        f.append(finding("WARNING", "DUPLICATE_ID", "/permission_assignments", "duplicate permission assignment"))
    if r.get("account_status") == "CLOSED" and r.get("permission_assignments"):
        f.append(finding("WARNING", "CLOSED_ACCOUNT_HAS_PERMISSIONS", "/permission_assignments",
                         "closed account still has permission references"))


HANDLERS = {
    "PROJECT": _h_project,
    "PROJECT_REVISION": _h_project_revision,
    "ASSET": _h_asset,
    "AUDIO_DEVICE": _h_audio_device,
    "AUDIO_CHANNEL": _h_audio_channel,
    "AUDIO_TIMING": _h_audio_timing,
    "DECK": _h_deck,
    "MIXER": _h_mixer,
    "MUSIC_ANALYSIS": _h_music_analysis,
    "TIMELINE": _h_timeline,
    "MIDI_SEQUENCE": _h_midi,
    "BEAT_PAD_CONFIGURATION": _h_beat_pad,
    "INSTRUMENT": _h_instrument,
    "VOCAL_SESSION": _h_vocal,
    "VOICE_MODEL_AUTHORIZATION": _h_voice_model_auth,
    "AI_OPERATION": _h_ai_operation,
    "EFFECTS_CHAIN": _h_effects,
    "PLUGIN": _h_plugin,
    "RENDER_JOB": _h_render,
    "PRESERVATION_RECORD": _h_preservation,
    "TRANSFORMATION_RECORD": _h_transformation,
    "SYNCHRONIZATION_RECORD": _h_sync,
    "SYNC_CONFLICT": _h_sync_conflict,
    "USER_OWNERSHIP": _h_user,
}
