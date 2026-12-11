"""Authorization validation (Layer 4).

A valid schema never proves authorization. This layer checks that a referenced
authorization decision exists, is APPROVED, unexpired, unrevoked, issued to the
requester, scoped to the target resource type and to the permission the action needs.
Missing authorization context yields NOT_CHECKED (standalone) or BLOCKED (bundle).
"""
from .outcomes import VALID, BLOCKED, NOT_CHECKED, NOT_APPLICABLE, aggregate
from .semantic import finding, parse_timestamp

# record_type -> (accepted target_resource values, accepted permission scopes (any-of))
AUTH_RULES = {
    "AI_OPERATION": ({"AI_OPERATION"}, {"AI_EXECUTE"}),
    "RENDER_JOB": ({"RENDER_JOB"}, {"EXPORT"}),
    "TRANSFORMATION_RECORD": ({"RENDER_JOB", "PRESERVATION_RECORD", "ASSET", "PROJECT"}, {"EXPORT", "ASSET_CREATE"}),
}
VOICE_SCOPE_FOR_CATEGORY = {"VOICE_TRANSFORMATION": "VOICE_TRANSFORMATION", "HARMONIZATION": "HARMONIZATION"}


def applicable(rec):
    rt = rec.get("record_type")
    if rt in AUTH_RULES or rt == "VOICE_MODEL_AUTHORIZATION":
        return True
    if rt == "VOCAL_SESSION" and rec.get("processing_configuration", {}).get("voice_model_authorization_ids"):
        return True
    return False


def _eval_decision(auth, rec, now, targets, scopes, requester_id, label):
    f = []
    status = None

    def block(code, msg):
        f.append(finding("ERROR", code, "/authorization_reference", msg))
        return BLOCKED

    if auth.get("decision") != "APPROVED":
        return block("AUTHORIZATION_NOT_APPROVED", f"{label}: decision is {auth.get('decision')}")
    if auth.get("revocation_status") != "ACTIVE":
        return block("AUTHORIZATION_REVOKED", f"{label}: authorization is revoked")
    exp = parse_timestamp(auth.get("expiration"))
    if exp is None or (now is not None and exp <= now):
        return block("AUTHORIZATION_EXPIRED", f"{label}: authorization expired or has no valid expiration")
    if requester_id is not None and auth.get("requester_id") != requester_id:
        return block("REQUESTER_MISMATCH", f"{label}: authorization was issued to a different requester")
    if targets and auth.get("target_resource") not in targets:
        return block("TARGET_MISMATCH", f"{label}: authorization target {auth.get('target_resource')} does not match")
    if scopes and not (set(auth.get("decision_scope", [])) & scopes):
        return block("SCOPE_MISSING", f"{label}: authorization scope lacks {sorted(scopes)}")
    return VALID


def check(rec, idx, now):
    """Return (status, findings, details). status is NOT_APPLICABLE when the record needs no authorization."""
    if not applicable(rec):
        return NOT_APPLICABLE, [], {}
    f = []
    statuses = []
    rt = rec["record_type"]
    now_dt = now
    bundle_mode = idx is not None and idx.bundle_provided_authorizations

    if rt == "VOICE_MODEL_AUTHORIZATION":
        # The record is itself the authorization: check revocation and expiry at validation time.
        exp = parse_timestamp(rec.get("expiration"))
        if rec.get("revocation_status") != "ACTIVE":
            f.append(finding("ERROR", "AUTHORIZATION_REVOKED", "/revocation_status", "voice-model authorization is revoked"))
            statuses.append(BLOCKED)
        elif exp is None or (now_dt is not None and exp <= now_dt):
            f.append(finding("ERROR", "AUTHORIZATION_EXPIRED", "/expiration", "voice-model authorization is expired"))
            statuses.append(BLOCKED)
        else:
            statuses.append(VALID)
        return aggregate(statuses), f, {}

    if rt in AUTH_RULES:
        targets, scopes = AUTH_RULES[rt]
        auth_id = rec.get("authorization_reference") if rt == "AI_OPERATION" else rec.get("authorization_id")
        if rt == "AI_OPERATION":
            consequential = any(a["consequential"] for a in rec.get("proposed_actions", []))
            needs = consequential and rec.get("execution_status") in ("AUTHORIZED", "EXECUTING", "COMPLETED")
            if not needs:
                return NOT_APPLICABLE, [], {}
        elif rt == "TRANSFORMATION_RECORD":
            # Policy for mandatory authorization of derived-output transformations is UNRESOLVED
            # (see reports/unresolved-issues.md). Only a supplied authorization reference is checked.
            if auth_id is None:
                return NOT_APPLICABLE, [], {}
        if auth_id is None:
            f.append(finding("ERROR", "AUTHORIZATION_MISSING", "/authorization_reference", f"{rt} requires an authorization reference"))
            return BLOCKED, f, {}
        auth = idx.auth_by_id.get(auth_id) if idx is not None else None
        if auth is None:
            if bundle_mode:
                f.append(finding("ERROR", "AUTHORIZATION_NOT_FOUND", "/authorization_reference",
                                 "authorization reference does not resolve to a decision in the bundle"))
                return BLOCKED, f, {}
            f.append(finding("WARNING", "AUTHORIZATION_NOT_SUPPLIED", "/authorization_reference",
                             "authorization decision not supplied; authorization cannot be checked"))
            return NOT_CHECKED, f, {}
        requester = rec.get("requester_id")
        st = _eval_decision(auth, rec, now_dt, targets, scopes, requester, rt)
        if st == VALID:
            return VALID, f, {"authorization_id": auth_id}
        f.extend(_last_findings(f, auth, rec, now_dt, targets, scopes, requester, rt))
        return BLOCKED, f, {"authorization_id": auth_id}

    if rt == "VOCAL_SESSION":
        cfg = rec.get("processing_configuration", {})
        voice_cats = [c for c in cfg.get("categories", []) if c in VOICE_SCOPE_FOR_CATEGORY]
        for aid in cfg.get("voice_model_authorization_ids", []):
            vma = idx.vma_by_auth_id.get(aid) if idx is not None else None
            if vma is None:
                if bundle_mode:
                    f.append(finding("ERROR", "AUTHORIZATION_NOT_FOUND", "/processing_configuration/voice_model_authorization_ids",
                                     "voice-model authorization record not found"))
                    statuses.append(BLOCKED)
                else:
                    f.append(finding("WARNING", "AUTHORIZATION_NOT_SUPPLIED", "/processing_configuration/voice_model_authorization_ids",
                                     "voice-model authorization not supplied"))
                    statuses.append(NOT_CHECKED)
                continue
            if vma.get("revocation_status") != "ACTIVE":
                f.append(finding("ERROR", "AUTHORIZATION_REVOKED", "/processing_configuration", "voice-model authorization is revoked"))
                statuses.append(BLOCKED)
            elif (parse_timestamp(vma.get("expiration")) is None) or (now_dt is not None and parse_timestamp(vma["expiration"]) <= now_dt):
                f.append(finding("ERROR", "AUTHORIZATION_EXPIRED", "/processing_configuration", "voice-model authorization is expired"))
                statuses.append(BLOCKED)
            else:
                for cat in voice_cats:
                    if VOICE_SCOPE_FOR_CATEGORY[cat] not in vma.get("authorized_scope", []):
                        f.append(finding("ERROR", "SCOPE_MISSING", "/processing_configuration/categories",
                                         f"voice-model authorization does not cover {cat}"))
                        statuses.append(BLOCKED)
                if not any(s == BLOCKED for s in statuses):
                    statuses.append(VALID)
        return aggregate(statuses) if statuses else NOT_APPLICABLE, f, {}
    return NOT_APPLICABLE, [], {}


def _last_findings(f, auth, rec, now, targets, scopes, requester, label):
    """Rebuild the single blocking finding produced by _eval_decision for reporting."""
    out = []
    for code, cond, msg in [
        ("AUTHORIZATION_NOT_APPROVED", auth.get("decision") != "APPROVED", "decision not APPROVED"),
        ("AUTHORIZATION_REVOKED", auth.get("revocation_status") != "ACTIVE", "authorization revoked"),
        ("AUTHORIZATION_EXPIRED", parse_timestamp(auth.get("expiration")) is None or (now is not None and parse_timestamp(auth.get("expiration")) <= now), "authorization expired"),
        ("REQUESTER_MISMATCH", requester is not None and auth.get("requester_id") != requester, "requester mismatch"),
        ("TARGET_MISMATCH", bool(targets) and auth.get("target_resource") not in targets, "target mismatch"),
        ("SCOPE_MISSING", bool(scopes) and not (set(auth.get("decision_scope", [])) & scopes), "scope missing"),
    ]:
        if cond:
            out.append(finding("ERROR", code, "/authorization_reference", f"{label}: {msg}"))
            break
    return out
