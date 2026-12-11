"""Cross-record reference validation (bundle scope).

Requires a bundle index. Standalone records receive NOT_CHECKED for this layer.
"""
from .semantic import finding


class BundleIndex:
    def __init__(self, records, authorizations=None):
        self.records = list(records)
        self.authorizations = list(authorizations or [])
        self.bundle_provided_authorizations = authorizations is not None
        self.by_id = {}
        self.duplicates = []
        for r in self.records:
            rid = r.get("id")
            if rid in self.by_id:
                self.duplicates.append(rid)
            else:
                self.by_id[rid] = r
        self.auth_by_id = {a["authorization_id"]: a for a in self.authorizations if "authorization_id" in a}
        self.track_index = {}
        for r in self.records:
            if r.get("record_type") == "TIMELINE":
                for t in r.get("tracks", []):
                    self.track_index[t["track_id"]] = r
        self.vma_by_auth_id = {}
        for r in self.records:
            if r.get("record_type") == "VOICE_MODEL_AUTHORIZATION":
                self.vma_by_auth_id[r["authorization_id"]] = r

    def get(self, rid):
        return self.by_id.get(rid)

    def type_of(self, rid):
        r = self.by_id.get(rid)
        return None if r is None else r.get("record_type")


def _ref(f, idx, path, rid, types, level="ERROR"):
    if rid is None:
        return
    target = idx.get(rid)
    if target is None:
        f.append(finding(level, "BROKEN_REFERENCE", path, f"reference {rid} does not resolve within the bundle"))
    elif types and target.get("record_type") not in types:
        f.append(finding(level, "REFERENCE_TYPE_MISMATCH", path,
                         f"reference {rid} is {target.get('record_type')}, expected {'/'.join(types)}"))


def check_record(rec, idx):
    f = []
    rt = rec.get("record_type")
    # Universal project association and ownership
    if rt not in ("PROJECT", "USER_OWNERSHIP") and rec.get("project_id") is not None:
        proj = idx.get(rec["project_id"])
        if proj is None or proj.get("record_type") != "PROJECT":
            f.append(finding("ERROR", "BROKEN_REFERENCE", "/project_id", "project_id does not resolve to a PROJECT record"))
        elif proj.get("owner_id") != rec.get("owner_id"):
            f.append(finding("ERROR", "OWNERSHIP_MISMATCH", "/owner_id", "record owner differs from owning project owner"))
    if rt != "PROJECT_REVISION" and rec.get("revision_id") is not None:
        _ref(f, idx, "/revision_id", rec.get("revision_id"), ["PROJECT_REVISION"])

    if rt == "PROJECT":
        _ref(f, idx, "/current_revision_id", rec.get("current_revision_id"), ["PROJECT_REVISION"])
        _ref(f, idx, "/timeline_reference", rec.get("timeline_reference"), ["TIMELINE"])
    elif rt == "PROJECT_REVISION":
        _ref(f, idx, "/parent_revision_id", rec.get("parent_revision_id"), ["PROJECT_REVISION"])
        _ref(f, idx, "/project_id", rec.get("project_id"), ["PROJECT"])
    elif rt == "ASSET":
        for i, s in enumerate(rec.get("source_asset_ids", [])):
            _ref(f, idx, f"/source_asset_ids/{i}", s, ["ASSET"])
    elif rt == "AUDIO_CHANNEL":
        _ref(f, idx, "/source_asset_id", rec.get("source_asset_id"), ["ASSET"])
        for group in ("input_routes", "output_routes"):
            for i, r in enumerate(rec.get(group, [])):
                if r["endpoint_type"] == "CHANNEL":
                    _ref(f, idx, f"/{group}/{i}/endpoint_id", r["endpoint_id"], ["AUDIO_CHANNEL"])
                elif r["endpoint_type"] == "DEVICE":
                    _ref(f, idx, f"/{group}/{i}/endpoint_id", r["endpoint_id"], ["AUDIO_DEVICE"])
    elif rt == "DECK":
        _ref(f, idx, "/loaded_asset_id", rec.get("loaded_asset_id"), ["ASSET"])
    elif rt == "MIXER":
        for i, c in enumerate(rec.get("channel_assignments", [])):
            _ref(f, idx, f"/channel_assignments/{i}/channel_id", c["channel_id"], ["AUDIO_CHANNEL"])
            _ref(f, idx, f"/channel_assignments/{i}/deck_id", c.get("deck_id"), ["DECK"])
        for i, c in enumerate(rec.get("cue_configuration", {}).get("cue_channel_ids", [])):
            _ref(f, idx, f"/cue_configuration/cue_channel_ids/{i}", c, ["AUDIO_CHANNEL"])
        for i, e in enumerate(rec.get("effects_assignments", [])):
            _ref(f, idx, f"/effects_assignments/{i}/effects_chain_id", e["effects_chain_id"], ["EFFECTS_CHAIN"])
            _ref(f, idx, f"/effects_assignments/{i}/target_channel_id", e["target_channel_id"], ["AUDIO_CHANNEL"])
    elif rt == "MUSIC_ANALYSIS":
        _ref(f, idx, "/asset_id", rec.get("asset_id"), ["ASSET"])
        _ref(f, idx, "/supersedes_analysis_id", rec.get("supersedes_analysis_id"), ["MUSIC_ANALYSIS"])
    elif rt == "TIMELINE":
        for ti, t in enumerate(rec.get("tracks", [])):
            for ei, e in enumerate(t.get("events", [])):
                _ref(f, idx, f"/tracks/{ti}/events/{ei}/source_asset_id", e.get("source_asset_id"), ["ASSET"])
    elif rt == "MIDI_SEQUENCE":
        tgt = idx.track_index.get(rec.get("track_id"))
        if tgt is None:
            f.append(finding("ERROR", "BROKEN_REFERENCE", "/track_id", "MIDI track_id does not resolve to a timeline track"))
        tr = rec.get("tempo_reference", {})
        _check_tempo_ref(f, idx, "/tempo_reference", tr)
    elif rt == "BEAT_PAD_CONFIGURATION":
        for i, p in enumerate(rec.get("pad_assignments", [])):
            _ref(f, idx, f"/pad_assignments/{i}/sample_asset_id", p.get("sample_asset_id"), ["ASSET"])
            _ref(f, idx, f"/pad_assignments/{i}/effects_reference", p.get("effects_reference"), ["EFFECTS_CHAIN"])
        for pi, p in enumerate(rec.get("sequencer_configuration", {}).get("patterns", [])):
            _check_tempo_ref(f, idx, f"/sequencer_configuration/patterns/{pi}/tempo_reference", p["tempo_reference"])
    elif rt == "VOCAL_SESSION":
        for i, r in enumerate(rec.get("recording_references", [])):
            _ref(f, idx, f"/recording_references/{i}/source_asset_id", r["source_asset_id"], ["ASSET"])
        _ref(f, idx, "/timeline_reference", rec.get("timeline_reference"), ["TIMELINE"])
        for i, aid in enumerate(rec.get("processing_configuration", {}).get("voice_model_authorization_ids", [])):
            if aid not in idx.vma_by_auth_id:
                f.append(finding("ERROR", "BROKEN_REFERENCE", f"/processing_configuration/voice_model_authorization_ids/{i}",
                                 "voice-model authorization does not resolve"))
    elif rt == "AI_OPERATION":
        for i, r in enumerate(rec.get("input_references", [])):
            if idx.get(r["reference_id"]) is None:
                f.append(finding("ERROR", "BROKEN_REFERENCE", f"/input_references/{i}", "input reference does not resolve"))
        for i, r in enumerate(rec.get("output_references", [])):
            if idx.get(r["reference_id"]) is None:
                f.append(finding("ERROR", "BROKEN_REFERENCE", f"/output_references/{i}", "output reference does not resolve"))
        for i, a in enumerate(rec.get("proposed_actions", [])):
            if idx.get(a["target_id"]) is None:
                f.append(finding("ERROR", "BROKEN_REFERENCE", f"/proposed_actions/{i}/target_id", "action target does not resolve"))
    elif rt == "EFFECTS_CHAIN":
        _ref_any(f, idx, rec)
    elif rt == "PLUGIN":
        pass
    elif rt == "RENDER_JOB":
        _ref(f, idx, "/source_revision_id", rec.get("source_revision_id"), ["PROJECT_REVISION"])
        for i, a in enumerate(rec.get("source_asset_ids", [])):
            _ref(f, idx, f"/source_asset_ids/{i}", a, ["ASSET"])
        out = idx.get(rec["output_asset_id"]) if rec.get("output_asset_id") else None
        if rec.get("output_asset_id") is not None:
            _ref(f, idx, "/output_asset_id", rec["output_asset_id"], ["ASSET"])
            if out is not None:
                if out.get("source_classification") != "RENDERED":
                    f.append(finding("ERROR", "LINEAGE_INCONSISTENT", "/output_asset_id", "render output must be classified RENDERED"))
                if not set(out.get("source_asset_ids", [])) <= set(rec.get("source_asset_ids", [])):
                    f.append(finding("ERROR", "LINEAGE_INCONSISTENT", "/output_asset_id",
                                     "output asset lineage references sources not declared by the render job"))
        if rec.get("job_status") == "COMPLETED":
            for i, a in enumerate(rec.get("source_asset_ids", [])):
                src = idx.get(a)
                if src is not None and src.get("availability_status") != "AVAILABLE":
                    f.append(finding("ERROR", "SOURCE_UNAVAILABLE", f"/source_asset_ids/{i}",
                                     "completed render references a source asset that is not available"))
    elif rt == "PRESERVATION_RECORD":
        _ref(f, idx, "/artifact_id", rec.get("artifact_id"), ["ASSET"])
        _ref(f, idx, "/revision_id", rec.get("revision_id"), ["PROJECT_REVISION"])
        for i, s in enumerate(rec.get("source_references", [])):
            _ref(f, idx, f"/source_references/{i}", s, ["ASSET"])
        tid = rec.get("transformation_id")
        if tid is not None:
            _ref(f, idx, "/transformation_id", tid, ["TRANSFORMATION_RECORD"])
            tr = idx.get(tid)
            if tr is not None and rec.get("artifact_id") not in tr.get("output_artifact_ids", []):
                f.append(finding("ERROR", "LINEAGE_INCONSISTENT", "/transformation_id",
                                 "preserved artifact is not an output of the referenced transformation"))
    elif rt == "TRANSFORMATION_RECORD":
        for i, a in enumerate(rec.get("source_artifact_ids", [])):
            _ref(f, idx, f"/source_artifact_ids/{i}", a, ["ASSET"])
        for i, a in enumerate(rec.get("output_artifact_ids", [])):
            out = idx.get(a)
            _ref(f, idx, f"/output_artifact_ids/{i}", a, ["ASSET"])
            if out is not None:
                if out.get("source_classification") == "ORIGINAL":
                    f.append(finding("ERROR", "OVERWRITE_ATTEMPT", f"/output_artifact_ids/{i}", "transformation cannot output an ORIGINAL artifact"))
                if not set(out.get("source_asset_ids", [])) <= set(rec.get("source_artifact_ids", [])):
                    f.append(finding("ERROR", "LINEAGE_INCONSISTENT", f"/output_artifact_ids/{i}",
                                     "output lineage references artifacts not among transformation sources"))
    elif rt == "SYNCHRONIZATION_RECORD":
        _ref(f, idx, "/source_revision_id", rec.get("source_revision_id"), ["PROJECT_REVISION"])
        _ref(f, idx, "/destination_revision_id", rec.get("destination_revision_id"), ["PROJECT_REVISION"])
        for i, c in enumerate(rec.get("conflict_ids", [])):
            _ref(f, idx, f"/conflict_ids/{i}", c, ["SYNC_CONFLICT"])
        for i, t in enumerate(rec.get("asset_transfers", [])):
            _ref(f, idx, f"/asset_transfers/{i}/asset_id", t["asset_id"], ["ASSET"])
    elif rt == "SYNC_CONFLICT":
        _ref(f, idx, "/source_revision_id", rec.get("source_revision_id"), ["PROJECT_REVISION"])
        _ref(f, idx, "/destination_revision_id", rec.get("destination_revision_id"), ["PROJECT_REVISION"])
        for i, a in enumerate(rec.get("affected_record_ids", [])):
            if idx.get(a) is None:
                f.append(finding("ERROR", "BROKEN_REFERENCE", f"/affected_record_ids/{i}", "affected record does not resolve"))
        if rec.get("resolution_reference") is not None and idx.get(rec["resolution_reference"]) is None:
            f.append(finding("ERROR", "BROKEN_REFERENCE", "/resolution_reference", "resolution reference does not resolve"))
    elif rt == "USER_OWNERSHIP":
        for i, o in enumerate(rec.get("ownership_relationships", [])):
            if idx.get(o["owned_resource_id"]) is None:
                f.append(finding("ERROR", "BROKEN_REFERENCE", f"/ownership_relationships/{i}/owned_resource_id", "owned resource does not resolve"))
        for i, p in enumerate(rec.get("permission_assignments", [])):
            _ref(f, idx, f"/permission_assignments/{i}/scope_project_id", p.get("scope_project_id"), ["PROJECT"])
    return f


def _check_tempo_ref(f, idx, path, tr):
    tl = idx.get(tr.get("timeline_id"))
    if tl is None or tl.get("record_type") != "TIMELINE":
        f.append(finding("ERROR", "BROKEN_REFERENCE", path + "/timeline_id", "tempo reference does not resolve to a TIMELINE"))
    elif tl.get("tempo_map_version") != tr.get("tempo_map_version"):
        f.append(finding("ERROR", "TEMPO_MAP_VERSION_MISMATCH", path + "/tempo_map_version",
                         "referenced tempo-map version does not match the timeline's current version"))


def _ref_any(f, idx, rec):
    for i, e in enumerate(rec.get("effect_instances", [])):
        for key in ("input_reference", "output_reference", "automation_reference"):
            if e.get(key) is not None and idx.get(e[key]) is None:
                f.append(finding("ERROR", "BROKEN_REFERENCE", f"/effect_instances/{i}/{key}", "reference does not resolve"))


def check_bundle_duplicates(idx):
    return [finding("ERROR", "DUPLICATE_ID", "/id", f"duplicate record id {d} in bundle") for d in idx.duplicates]
