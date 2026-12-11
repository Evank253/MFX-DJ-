"""Project reconstruction assessment (MFX-DJ-SCHEMA-001 section 29).

Checks the 20 reconstruction categories against the records present in a bundle and
returns one of: COMPLETE, COMPLETE_WITH_WARNINGS, PARTIAL, BLOCKED, FAILED, QUARANTINED.
"""

CATEGORIES = [
    "Project manifest", "Project revision", "Asset manifest", "Original assets", "Derived assets",
    "Timeline", "Tempo maps", "Deck configuration", "Mixer configuration", "MIDI sequences",
    "Beat-pad patterns", "Instrument dependencies", "Effects configurations", "Vocal sessions",
    "Voice-model authorization references", "AI operation history", "Render configurations",
    "Plugin dependencies", "Preservation lineage", "Cross-device revision history",
]
ESSENTIAL = ("Project manifest", "Project revision", "Asset manifest", "Timeline")


def assess(bundle_records, crossref_findings, integrity_states, record_results, bundle_level_errors=0):
    """record_results: list of dicts {overall, reference_only} (reference_only=True when every ERROR is a dependency error)."""
    by_type = {}
    for r in bundle_records:
        by_type.setdefault(r.get("record_type"), []).append(r)
    present = {
        "Project manifest": bool(by_type.get("PROJECT")),
        "Project revision": bool(by_type.get("PROJECT_REVISION")),
        "Asset manifest": bool(by_type.get("ASSET")),
        "Original assets": any(a.get("source_classification") == "ORIGINAL" for a in by_type.get("ASSET", [])),
        "Derived assets": any(a.get("source_classification") in ("DERIVED", "RENDERED") for a in by_type.get("ASSET", [])),
        "Timeline": bool(by_type.get("TIMELINE")),
        "Tempo maps": all(t.get("tempo_map") for t in by_type.get("TIMELINE", [])) and bool(by_type.get("TIMELINE")),
        "Deck configuration": bool(by_type.get("DECK")),
        "Mixer configuration": bool(by_type.get("MIXER")),
        "MIDI sequences": bool(by_type.get("MIDI_SEQUENCE")),
        "Beat-pad patterns": bool(by_type.get("BEAT_PAD_CONFIGURATION")),
        "Instrument dependencies": bool(by_type.get("INSTRUMENT")),
        "Effects configurations": bool(by_type.get("EFFECTS_CHAIN")),
        "Vocal sessions": bool(by_type.get("VOCAL_SESSION")),
        "Voice-model authorization references": bool(by_type.get("VOICE_MODEL_AUTHORIZATION")),
        "AI operation history": bool(by_type.get("AI_OPERATION")),
        "Render configurations": bool(by_type.get("RENDER_JOB")),
        "Plugin dependencies": bool(by_type.get("PLUGIN")),
        "Preservation lineage": bool(by_type.get("PRESERVATION_RECORD")) and bool(by_type.get("TRANSFORMATION_RECORD")),
        "Cross-device revision history": bool(by_type.get("SYNCHRONIZATION_RECORD")),
    }
    # Absent optional categories are NOT_PRESENT (informational). A gap becomes a PARTIAL
    # outcome only when an existing record references something that is missing.
    missing_essential = [c for c in ESSENTIAL if not present[c]]
    not_present = [c for c in CATEGORIES if not present[c]]
    dependency_errors = [f for f in crossref_findings if f["code"] in ("BROKEN_REFERENCE", "REFERENCE_TYPE_MISMATCH")]
    integrity_bad = [s for s in integrity_states if s in ("MISMATCH", "MISSING", "UNREADABLE", "CORRUPTED")]
    invalid = [r for r in record_results if r["overall"] == "INVALID" and not (r["reference_only"] or r["integrity_only"])]
    validation_overalls = [r["overall"] for r in record_results]
    warnings = [s for s in integrity_states if s in ("NOT_CHECKED", "UNSUPPORTED", "INCOMPLETE")] + \
               [o for o in validation_overalls if o in ("VALID_WITH_WARNINGS", "NOT_CHECKED", "REQUIRES_MIGRATION")]
    if missing_essential:
        outcome = "BLOCKED"
    elif invalid or bundle_level_errors:
        outcome = "FAILED"
    elif integrity_bad or any(r["integrity_only"] for r in record_results):
        outcome = "QUARANTINED"
    elif dependency_errors or any(r["overall"] == "INVALID" for r in record_results):
        outcome = "PARTIAL"
    elif warnings:
        outcome = "COMPLETE_WITH_WARNINGS"
    else:
        outcome = "COMPLETE"
    missing = not_present
    return {
        "outcome": outcome,
        "categories": {c: ("PRESENT" if present[c] else "MISSING") for c in CATEGORIES},
        "not_present_categories": not_present,
        "missing_categories": missing,
        "missing_essential": missing_essential,
        "dependency_findings": [f["message"] for f in dependency_errors],
        "integrity_findings": integrity_bad,
        "note": "Essential editable state missing" if missing_essential else "",
    }
