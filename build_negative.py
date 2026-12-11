"""Generates negative, compatibility, preservation, reconstruction and authorization fixtures.

Each fixture file is a complete bundle with an `expected` block:
  expected.bundle_overall   - expected aggregate outcome
  expected.record_overall   - {record_id: outcome} for records that must differ from VALID (optional)
  expected.must_include     - finding codes that must appear somewhere in the bundle report
  expected.layers           - optional {layer: status} for the record named in expected.record_id
  scenario                  - optional content mutation applied by the test harness to a temp copy
Expected values are fixed by the specification, not by running the validator, so a test that
passes shows agreement with the specification.
"""
import copy, json, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_valid as bv  # noqa: E402

ROOT = bv.ROOT
FIX = ROOT / "fixtures"
recs0, IDS = bv.build()
BASE = bv.bundle()
I = IDS
OWNER = I["OWNER"]


def rec(b, rt, rid=None):
    for r in b["records"]:
        if r["record_type"] == rt and (rid is None or r["id"] == rid):
            return r
    raise KeyError((rt, rid))


def drop(b, rt, rid=None):
    b["records"] = [r for r in b["records"] if not (r["record_type"] == rt and (rid is None or r["id"] == rid))]


def write(folder, name, bundle, expected, scenario=None, description=""):
    bundle = copy.deepcopy(bundle)
    bundle["bundle_id"] = name
    bundle["description"] = description
    bundle["expected"] = expected
    if scenario:
        bundle["scenario"] = scenario
    out = FIX / folder / f"{name}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(bundle, indent=2) + "\n", encoding="utf-8")
    return str(out.relative_to(ROOT))


def exp(overall, codes=(), **kw):
    d = {"bundle_overall": overall, "must_include": list(codes)}
    d.update(kw)
    return d


CASES = []  # (folder, name, bundle, expected, scenario, description)


def case(folder, name, bundle, expected, description, scenario=None):
    CASES.append((folder, name, bundle, expected, scenario, description))


# ---------------- invalid: structural ----------------
b = copy.deepcopy(BASE); del rec(b, "PROJECT")["project_name"]
case("invalid", "structural-missing-required-field", b, exp("INVALID", ["SCHEMA_VIOLATION"]),
     "PROJECT record without required project_name")
b = copy.deepcopy(BASE); rec(b, "PROJECT")["project_type"] = "BOGUS"
case("invalid", "structural-bad-enum", b, exp("INVALID", ["SCHEMA_VIOLATION"]), "PROJECT project_type outside enum")
b = copy.deepcopy(BASE); rec(b, "PROJECT")["project_id"] = "not-a-uuid"
case("invalid", "structural-bad-uuid", b, exp("INVALID", ["SCHEMA_VIOLATION"]), "PROJECT project_id is not a UUID")
b = copy.deepcopy(BASE); rec(b, "DECK")["deck_number"] = "one"
case("invalid", "structural-wrong-type", b, exp("INVALID", ["SCHEMA_VIOLATION"]), "DECK deck_number is a string")
b = copy.deepcopy(BASE); rec(b, "TIMELINE")["tracks"][0]["events"][0]["start_ticks"] = 1.5
case("invalid", "structural-fractional-ticks", b, exp("INVALID", ["SCHEMA_VIOLATION"]),
     "Timeline start_ticks is fractional; MFX_TICKS must be integer")
b = copy.deepcopy(BASE); rec(b, "PROJECT")["record_type"] = "PROJECT_TYPO"
case("invalid", "structural-unknown-record-type", b, exp("INVALID", ["UNKNOWN_RECORD_TYPE"]),
     "record_type is not a registered type")

# ---------------- invalid: semantic ----------------
b = copy.deepcopy(BASE)
ma = rec(b, "MUSIC_ANALYSIS"); [ma.pop(k, None) for k in ("bpm", "key", "beat_grid")]
case("invalid", "semantic-completed-analysis-without-results", b, exp("INVALID", ["COMPLETED_WITHOUT_RESULTS"]),
     "COMPLETED music analysis contains no result")
b = copy.deepcopy(BASE); rv = rec(b, "PROJECT_REVISION", I["RV"]); rv["parent_revision_id"] = I["RV"]
case("invalid", "semantic-self-parent-revision", b, exp("INVALID", ["SELF_REFERENCE"]), "revision is its own parent")
b = copy.deepcopy(BASE); rec(b, "ASSET", I["A1"])["asset_id"] = U_ = bv.U("asset:mismatch")
case("invalid", "semantic-alias-id-mismatch", b, exp("INVALID"), "asset_id alias differs from canonical id")
b = copy.deepcopy(BASE); tr = rec(b, "TRANSFORMATION_RECORD"); tr["output_artifact_ids"] = [I["A2"], I["A1"]]
case("invalid", "semantic-overwrite-source", b, exp("INVALID", ["OVERWRITE_ATTEMPT"]),
     "transformation output equals its own source artifact")
b = copy.deepcopy(BASE); rec(b, "PROJECT")["schema_versions"] = {"MFX-SCH-003": "0.1.0"}
case("invalid", "semantic-schema-versions-missing-self", b, exp("INVALID", ["SCHEMA_VERSION_MISSING"]),
     "schema_versions does not declare MFX-SCH-001")
b = copy.deepcopy(BASE); rec(b, "USER_OWNERSHIP")["api_key"] = "sk-test-not-real"
case("invalid", "semantic-credential-field-forbidden", b, exp("INVALID"),
     "a credential-like field appears in an ownership record")

# ---------------- cross-reference ----------------
b = copy.deepcopy(BASE); rec(b, "DECK")["loaded_asset_id"] = bv.U("asset:does-not-exist")
case("cross-reference", "xref-dangling-asset", b, exp("INVALID", ["BROKEN_REFERENCE"], reconstruction="PARTIAL"),
     "deck loads an asset that is not in the bundle (reference-only failure, reconstructable)")
b = copy.deepcopy(BASE); rec(b, "DECK")["loaded_asset_id"] = I["P"]
case("cross-reference", "xref-reference-type-mismatch", b, exp("INVALID", ["REFERENCE_TYPE_MISMATCH"], reconstruction="PARTIAL"),
     "deck loads a PROJECT id where an ASSET is required")
b = copy.deepcopy(BASE); rec(b, "PROJECT")["owner_id"] = bv.U("user:other")
case("cross-reference", "xref-owner-mismatch", b, exp("INVALID", ["OWNERSHIP_MISMATCH"]),
     "project owner differs from the owner of its records")
b = copy.deepcopy(BASE); rec(b, "MIDI_SEQUENCE")["tempo_reference"]["tempo_map_version"] = 2
case("cross-reference", "xref-tempo-map-version-mismatch", b, exp("INVALID", ["TEMPO_MAP_VERSION_MISMATCH"]),
     "MIDI tempo reference points to a different tempo-map version")
b = copy.deepcopy(BASE); rec(b, "ASSET", I["A3"])["source_asset_ids"] = [I["A2"]]
case("cross-reference", "xref-render-lineage-inconsistent", b, exp("INVALID", ["LINEAGE_INCONSISTENT"]),
     "rendered output lists a source that the render job did not declare")
b = copy.deepcopy(BASE); b["records"].append(copy.deepcopy(rec(b, "DECK")))
case("cross-reference", "xref-duplicate-record-id", b, exp("INVALID", ["DUPLICATE_ID"], reconstruction="FAILED"), "two records share an id")
b = copy.deepcopy(BASE)
pr2 = rec(b, "PRESERVATION_RECORD", I["PR2"]); pr2["artifact_id"] = I["A3"]; pr2["content_hash"] = {"algorithm": "SHA-256", "value": I["h3"], "encoding": "hex"}; pr2["storage_reference"] = "local://render/master-render.wav"
case("cross-reference", "xref-preservation-not-transformation-output", b, exp("INVALID", ["LINEAGE_INCONSISTENT"]),
     "preservation names an artifact that the referenced transformation did not produce")
b = copy.deepcopy(BASE); drop(b, "PROJECT")
case("cross-reference", "xref-project-missing", b, exp("INVALID", ["BROKEN_REFERENCE"], reconstruction="BLOCKED"),
     "records reference a project that is absent (reconstruction is BLOCKED)")

b = copy.deepcopy(BASE); rec(b, "RENDER_JOB")["output_asset_id"] = bv.U("asset:render-not-registered")
case("cross-reference", "xref-render-output-unregistered", b, exp("INVALID", ["BROKEN_REFERENCE"], reconstruction="PARTIAL"),
     "render job names an output asset that is not registered in the bundle")

# ---------------- authorization ----------------
def auth(b, aid):
    return next(a for a in b["authorizations"] if a["authorization_id"] == aid)

b = copy.deepcopy(BASE); auth(b, I["AUTH_AI"])["revocation_status"] = "REVOKED"
case("authorization", "auth-ai-revoked", b, exp("BLOCKED", ["AUTHORIZATION_REVOKED"]),
     "consequential AI operation whose authorization was revoked")
b = copy.deepcopy(BASE); auth(b, I["AUTH_AI"])["expiration"] = "2026-12-01T00:00:00Z"
case("authorization", "auth-ai-expired", b, exp("BLOCKED", ["AUTHORIZATION_EXPIRED"]),
     "authorization expired before the reference time")
b = copy.deepcopy(BASE); auth(b, I["AUTH_AI"])["decision"] = "DENIED"
case("authorization", "auth-ai-denied", b, exp("BLOCKED", ["AUTHORIZATION_NOT_APPROVED"]), "authorization denied")
b = copy.deepcopy(BASE); auth(b, I["AUTH_AI"])["decision_scope"] = ["EXPORT"]
case("authorization", "auth-ai-scope-missing", b, exp("BLOCKED", ["SCOPE_MISSING"]),
     "authorization does not cover AI_EXECUTE")
b = copy.deepcopy(BASE); auth(b, I["AUTH_AI"])["requester_id"] = bv.U("user:impostor")
case("authorization", "auth-ai-requester-mismatch", b, exp("BLOCKED", ["REQUESTER_MISMATCH"]),
     "authorization was issued to another requester")
b = copy.deepcopy(BASE); b["authorizations"] = [a for a in b["authorizations"] if a["authorization_id"] != I["AUTH_AI"]]
case("authorization", "auth-ai-decision-absent", b, exp("BLOCKED", ["AUTHORIZATION_NOT_FOUND"]),
     "authorization reference does not resolve in the bundle")
b = copy.deepcopy(BASE); b["authorizations"] = None
case("authorization", "auth-ai-not-supplied", b, exp("NOT_CHECKED", ["AUTHORIZATION_NOT_SUPPLIED"]),
     "no authorization decisions were supplied: authorization is NOT_CHECKED, never PASS")
b = copy.deepcopy(BASE); auth(b, I["AUTH_RENDER"])["expiration"] = "2026-12-01T00:00:00Z"
case("authorization", "auth-render-expired", b, exp("BLOCKED", ["AUTHORIZATION_EXPIRED"]),
     "render export authorization expired")
b = copy.deepcopy(BASE); rec(b, "VOICE_MODEL_AUTHORIZATION")["revocation_status"] = "REVOKED"
case("authorization", "auth-voice-model-revoked", b, exp("BLOCKED", ["AUTHORIZATION_REVOKED"]),
     "voice-model authorization revoked (schema enum still allows REVOKED; authorization layer must block its use)")
b = copy.deepcopy(BASE); vs = rec(b, "VOCAL_SESSION")
vs["processing_configuration"] = {"categories": ["VOICE_TRANSFORMATION"], "voice_model_authorization_ids": [I["VMA_ID"]]}
rec(b, "VOICE_MODEL_AUTHORIZATION")["revocation_status"] = "REVOKED"
case("authorization", "auth-vocal-uses-revoked-voice-model", b, exp("BLOCKED", ["AUTHORIZATION_REVOKED"]),
     "vocal session uses a revoked voice-model authorization")
b = copy.deepcopy(BASE); vs = rec(b, "VOCAL_SESSION")
vs["processing_configuration"] = {"categories": ["HARMONIZATION"], "voice_model_authorization_ids": [I["VMA_ID"]]}
rec(b, "VOICE_MODEL_AUTHORIZATION")["authorized_scope"] = ["VOICE_TRANSFORMATION"]
case("authorization", "auth-vocal-scope-missing", b, exp("BLOCKED", ["SCOPE_MISSING"]),
     "vocal session requests HARMONIZATION but the voice model authorizes only VOICE_TRANSFORMATION")

# ---------------- preservation / integrity (content scenarios applied by the test harness) ----------------
case("preservation", "integrity-verified-baseline", BASE, exp("VALID"),
     "original and derived content match the recorded SHA-256 digests", scenario=None)
case("preservation", "integrity-mismatch-tampered-original", BASE,
     exp("INVALID", ["HASH_MISMATCH"], record_id=I["A1"], reconstruction="QUARANTINED"),
     "content on disk was altered after registration: MISMATCH, never VERIFIED",
     scenario={"tamper": {"audio/track-a.wav": "flip-last-byte"}})
case("preservation", "integrity-missing-derived-content", BASE,
     exp("INVALID", ["CONTENT_MISSING"], record_id=I["A2"], reconstruction="QUARANTINED"),
     "derived stem content is absent: MISSING",
     scenario={"remove": ["derived/stem-a-vocals.wav"]})
b = copy.deepcopy(BASE); rec(b, "PRESERVATION_RECORD", I["PR1"])["preservation_status"] = "QUARANTINED"
case("preservation", "preservation-quarantined", b, exp("BLOCKED", ["QUARANTINED"]),
     "quarantined preservation record is not usable")
b = copy.deepcopy(BASE); rec(b, "ASSET", I["A1"])["storage_reference"] = "local://../../outside.wav"
case("preservation", "integrity-path-escape", b, exp("INVALID", ["PATH_ESCAPE"], record_id=I["A1"]),
     "storage reference attempts to leave the content root")
b = copy.deepcopy(BASE); rec(b, "ASSET", I["A1"])["storage_reference"] = "s3://bucket/track-a.wav"
case("preservation", "integrity-unsupported-storage", b, exp("BLOCKED", record_id=I["A1"]),
     "storage scheme not supported by the offline validator: UNSUPPORTED, not PASS")

# ---------------- reconstruction ----------------
b = copy.deepcopy(BASE); drop(b, "TIMELINE")
case("reconstruction", "reconstruction-timeline-absent", b, exp("INVALID", ["BROKEN_REFERENCE"], reconstruction="BLOCKED"),
     "essential timeline is absent; reconstruction must be BLOCKED", scenario=None)
b = copy.deepcopy(BASE); drop(b, "ASSET", I["A1"])
case("reconstruction", "reconstruction-original-asset-absent", b, exp("INVALID", ["BROKEN_REFERENCE"], reconstruction="PARTIAL"),
     "original asset dropped: dependent records have broken references")

# ---------------- compatibility ----------------
def with_version(v, rtype="PROJECT"):
    b = copy.deepcopy(BASE)
    rec(b, rtype)["schema_version"] = v
    return b

case("compatibility", "compat-newer-minor", with_version("0.2.0"), exp("INCOMPATIBLE", ["VERSION_INCOMPATIBLE"]),
     "record uses a newer minor version than this validator supports (fail closed)")
case("compatibility", "compat-major-differs", with_version("1.0.0"), exp("INCOMPATIBLE", ["VERSION_INCOMPATIBLE"]),
     "record uses a different major version")
case("compatibility", "compat-older-no-migration", with_version("0.0.9"), exp("INCOMPATIBLE", ["VERSION_INCOMPATIBLE"]),
     "older version with no registered migration path in the production catalog")
b = copy.deepcopy(BASE); rec(b, "ASSET", I["A1"])["x_future_note"] = "preserved"
case("compatibility", "compat-unknown-field-preserved", b, exp("VALID_WITH_WARNINGS", ["UNKNOWN_FIELDS_PRESERVED"]),
     "unknown field is reported and preserved, not silently dropped")
b = copy.deepcopy(BASE); rec(b, "PROJECT")["schema_version"] = "0.1.0"
case("compatibility", "compat-current-version-clean", b, exp("VALID"),
     "current version and no unknown fields")


def main():
    written = []
    for folder, name, bundle, expected, scenario, description in CASES:
        written.append(write(folder, name, bundle, expected, scenario, description))
    print(len(written), "fixtures written")
    return written


if __name__ == "__main__":
    main()
