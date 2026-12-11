"""Integrity validation (Layer 3): SHA-256 verification of available content.

Integrity is a separate dimension from availability, ownership, authorization,
usability and reconstructability. A matching hash proves only content identity.
"""
import hashlib
from pathlib import Path

from .semantic import finding

SUPPORTED_ALGORITHMS = {"SHA-256"}
LOCAL_SCHEME = "local://"


def compute_state(rec, idx, content_root):
    """Return (integrity_state, findings, details).

    integrity_state uses the MFX integrity vocabulary:
    VERIFIED, MISMATCH, MISSING, UNREADABLE, INCOMPLETE, UNSUPPORTED, NOT_CHECKED.
    """
    f = []
    details = {}
    ch = rec.get("content_hash") or {}
    alg = ch.get("algorithm")
    storage = rec.get("storage_reference")
    if not alg or not ch.get("value") or not storage:
        f.append(finding("ERROR", "INCOMPLETE_RECORD", "/content_hash", "record lacks hash or storage reference"))
        return "INCOMPLETE", f, details
    if alg not in SUPPORTED_ALGORITHMS:
        f.append(finding("WARNING", "UNSUPPORTED_ALGORITHM", "/content_hash/algorithm", f"algorithm {alg!r} is not supported"))
        return "UNSUPPORTED", f, details
    if rec.get("record_type") == "PRESERVATION_RECORD":
        tid = rec.get("transformation_id")
        if tid is not None:
            tr = idx.get(tid) if idx is not None else None
            if tr is None or tr.get("execution_status") != "COMPLETED":
                f.append(finding("WARNING", "LINEAGE_INCOMPLETE", "/transformation_id",
                                 "transformation lineage is not complete; integrity cannot be relied on"))
                return "INCOMPLETE", f, details
    if not storage.startswith(LOCAL_SCHEME):
        f.append(finding("WARNING", "UNSUPPORTED_STORAGE", "/storage_reference",
                         "storage scheme is not supported by the offline validator"))
        return "UNSUPPORTED", f, details
    if content_root is None:
        return "NOT_CHECKED", f, details
    rel = storage[len(LOCAL_SCHEME):]
    root = Path(content_root).resolve()
    path = (root / rel).resolve()
    details["path"] = rel
    if root not in path.parents and path != root:
        f.append(finding("ERROR", "PATH_ESCAPE", "/storage_reference", "storage reference escapes the content root"))
        return "UNREADABLE", f, details
    if not path.exists():
        f.append(finding("ERROR", "CONTENT_MISSING", "/storage_reference", f"content {rel} is missing"))
        return "MISSING", f, details
    if path.is_dir():
        f.append(finding("ERROR", "CONTENT_UNREADABLE", "/storage_reference", "content path is a directory"))
        return "UNREADABLE", f, details
    try:
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError as exc:
        f.append(finding("ERROR", "CONTENT_UNREADABLE", "/storage_reference", f"content unreadable: {exc.__class__.__name__}"))
        return "UNREADABLE", f, details
    details["computed_sha256"] = digest
    if digest != ch["value"]:
        f.append(finding("ERROR", "HASH_MISMATCH", "/content_hash/value", "computed SHA-256 does not match the recorded digest"))
        return "MISMATCH", f, details
    return "VERIFIED", f, details


def layer_status(state, rec):
    """Map an integrity state to a validation outcome."""
    from .outcomes import VALID, INVALID, BLOCKED, NOT_CHECKED
    if rec.get("record_type") == "PRESERVATION_RECORD" and rec.get("preservation_status") == "QUARANTINED":
        return BLOCKED
    mapping = {
        "VERIFIED": VALID,
        "MISMATCH": INVALID,
        "MISSING": INVALID,
        "UNREADABLE": INVALID,
        "INCOMPLETE": BLOCKED,
        "UNSUPPORTED": BLOCKED,
        "NOT_CHECKED": NOT_CHECKED,
    }
    return mapping[state]


def check(rec, idx, content_root):
    from .outcomes import VALID
    state, findings, details = compute_state(rec, idx, content_root)
    status = layer_status(state, rec)
    if rec.get("record_type") == "PRESERVATION_RECORD" and rec.get("preservation_status") == "QUARANTINED":
        findings.append(finding("WARNING", "QUARANTINED", "/preservation_status", "artifact is quarantined and not usable"))
    declared = rec.get("integrity_status")
    if declared == "VERIFIED" and state not in ("VERIFIED",) and state != "NOT_CHECKED":
        findings.append(finding("ERROR", "DECLARED_INTEGRITY_CONTRADICTED", "/integrity_status",
                                f"declared VERIFIED but computed state is {state}"))
        status = "INVALID"
    details["integrity_state"] = state
    details["quarantine_recommended"] = state in ("MISMATCH", "UNREADABLE", "MISSING") and rec.get("record_type") == "PRESERVATION_RECORD"
    if status == VALID and findings:
        status = "VALID_WITH_WARNINGS"
    return status, findings, details
