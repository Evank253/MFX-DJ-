# MFX-DJ-SCHEMA-002 v0.1.0: Proposed Addendum

This is a **proposed** addendum. It records implementation decisions and discrepancies found while building. The accepted baseline (MFX-DJ-SCHEMA-001 v0.1.0) has not been edited. Each decision below needs approval before it is treated as part of the specification.

## Decisions (proposed)

**ADD-001: Duplicate record IDs in a bundle give bundle-level FAILED.** Source: reconstruction rules (SCHEMA-001 section 29) do not specify this. A duplicate makes the reconstruction ambiguous, so the build treats it as a failure.

**ADD-002: Reference-only failures give bundle INVALID with reconstruction PARTIAL.** The bundle is not reconstructable in full, but the records themselves are sound.

**ADD-003: Revoked voice-model authorization gives BLOCKED, not INVALID.** The record is valid; using it is not permitted. BLOCKED reflects authorization, not structure.

**ADD-004: Missing authorization decision in a supplied set gives BLOCKED.** When no decisions are supplied at all, the result is NOT_CHECKED.

**ADD-005: Integrity failures (MISMATCH, MISSING, UNREADABLE) give reconstruction QUARANTINED, not FAILED.** Quarantine isolates the affected content without discarding the record. Replaces the earlier FAILED mapping.

**ADD-006: No mandatory authorization rule for transformations.** The build checks an authorization reference only if one is supplied. An earlier version invented a rule requiring one for every transformation; that rule was removed because the source does not state it. See UD-003.

**ADD-007: Standalone migration acceptance uses record-local layers.** `Validator.local_outcome()` evaluates structural, semantic, integrity, authorization, and compatibility for a single record. Cross-reference stays NOT_CHECKED because it needs a bundle. This avoids treating a migrated copy as unusable only because its bundle context is absent.

**ADD-008: `ProposedAction` is closed (additionalProperties false).** This is the only nested object closed in this version. It carries executable intent and should not accept unknown keys. Other objects remain open (UD-015).

**ADD-009: Top-level record bodies stay open.** SCHEMA-001 requires preserving and reporting unknown fields. Closing them would reject data the baseline says to keep.

**ADD-010: The jsonschema pin is correct; the earlier note was wrong.** The installed version is 4.26.0, which is inside `>=4.21,<5`. No pin change was made. The requirements.txt comment ("installed and tested 4.26.0") is accurate. A discrepancy noted in earlier session memory was an error in that memory and is withdrawn.

**ADD-011: One fixture expectation was corrected.** `xref-render-output-unregistered` was first written as expecting a PARTIAL bundle. The validator result (INVALID) was correct, so the expectation was changed to INVALID with reconstruction PARTIAL. This is recorded because it changed an expectation after a run.

**ADD-012: Owner values follow OWNERSHIP-001 section 7 with conflicts flagged.** SCH-016 and SCH-018 owners are recorded as the source says, with `CONFLICT_UNRESOLVED` (UD-001, UD-002). The SCH-018 owner is recorded as `MFX-SYNC-API` with a conflict flag (UD-002).

**ADD-013: Defects in the starting script (text 14 = text 15) that were corrected.** Found by reading the script against SCHEMA-001: (a) audio `bit_depth` enum contained Python `None`; replaced with an integer-or-null `anyOf`; (b) preservation transformation object was not strict; (c) no integrity, authorization, or compatibility semantics; (d) registry manifest was incomplete; (e) validator and fixtures were not wired to contracts; (f) render owner was recorded as a pending proposal without a conflict flag; (g) `additionalProperties` was true everywhere. Items (a), (c), (d), (e) are fixed. Item (b) is NOT fixed: `TransformationRecordBody` is still open (UD-015). Item (g) is partly fixed (ADD-008, ADD-009). Item (f) is now flagged as UD-001 (`x-mfx-owner-status: CONFLICT_UNRESOLVED` verified in schemas/render.schema.json).

## Discrepancies

**DISC-001:** OWNERSHIP-001 section 7 and INTERFACE-002 section 3 disagree on SCH-016 and SCH-018 owners (UD-001, UD-002).

**DISC-002:** INTERFACE-002 section 3 does not list MFX-SYNC-API.

**DISC-003:** Migration fixtures: the brief lists `fixtures/migration/`. No production migration exists at v0.1.0, so the folder is not created. Test-only migrations stay in `tests/` (scope decision, not a pass).

## Not changed

No edit was made to the accepted baseline, to any uploaded original, or to any source text. Source hashes are in `manifests/source-SHA256SUMS.txt`.
