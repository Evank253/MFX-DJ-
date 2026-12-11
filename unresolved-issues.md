# MFX-DJ-SCHEMA-002 v0.1.0: Unresolved Issues

Each entry lists the issue, why it matters, and what would resolve it. Nothing here is marked PASS. Items are listed by severity.

## Critical and high

**UD-001: SCH-016 Render owner is in conflict.** OWNERSHIP-001 section 7 assigns SCH-016 to `MFX-RENDER-API`. INTERFACE-002 section 3 lists `MFX-RENDER-ENGINE` and `MFX-CORE` and no RENDER-API. The build follows OWNERSHIP-001 and flags `CONFLICT_UNRESOLVED`. Proposed (not ratified): `MFX-RENDER-ENGINE` is the runtime service and `MFX-CORE` is the RENDER-API steward. Resolution: ownership registry approval.

**UD-002: SCH-018 Synchronization owner is in conflict.** OWNERSHIP-001 section 7 assigns `MFX-SYNC-API`. INTERFACE-002 section 3 has no MFX-SYNC-API. Contract 018 steward is `UNRESOLVED`. Resolution: ownership registry decision.

**UD-003: Mandatory authorization for transformations is undecided.** The source does not state whether every transformation needs an authorization record. The build checks a supplied authorization reference only and does not invent a rule (ADD-006). Resolution: decision in SCHEMA-001 or DATA-001.

**UD-004: BLK-005 formal schema definitions (Critical, RECONCILIATION-001).** This package is an attempt at that definition, but it has not been reviewed or accepted. Status stays open.

**UD-005: BLK-012 schema migration and rollback (High).** The framework and rollback exist but have no production migration to exercise. The catalog is empty at v0.1.0. Status: partial.

**UD-006: Persistent migration store and recovery service are not implemented.** Migration records are produced in memory and in the test output. Nothing stores or recovers them across sessions.

**UD-007: Beat-pad to timeline conversion does not exist.** TEST-040 is NOT_IMPLEMENTED.

**UD-008: No separate preservation-manifest schema.** Preservation records are validated; a preservation manifest is not defined in the source reviewed.

**UD-009: No schema-to-schema diff tool.** Compatibility is judged on version gating and migration presence only.

**UD-010: No real-time execution path.** The real-time criteria cannot be exercised by a schema package. Status: not verifiable here.

**UD-011: BLK-013 cross-device conflict resolution (High).** The sync schema records conflicts (CONFLICT_UNRESOLVED) and does not resolve them. Status: open.

## Medium

**UD-012: Render and sync ownership remains unresolved** (see UD-001, UD-002). Render service and render API ownership are kept separate in the records and not merged.

**UD-013: Data acceptance tests MFX-DATA-TST-001..024 are unexecuted.** Mapping to fixtures is partial. No independent evidence record has been produced.

**UD-014: Fixtures and expectations have no independent review.** The implementation and the expectations were written by the same author. TEST-001 section 10 requires an independent reviewer. The fixture expectations passed on the first correct run after the fixes listed in the validation report. This needs an external check before any claim of acceptance.

**UD-015: Top-level record bodies are open (additionalProperties not false).** SCHEMA-001 requires unknown fields to be preserved and reported, so they are not closed. Only `ProposedAction` was closed (ADD-008). Other nested objects that carry execution intent (`TransformationRecordBody`, `VoiceModelAuthorizationBody`, `RenderJobBody`, `PluginBody`) remain open. Resolution: a decision on whether unknown fields should be rejected for these objects.

**UD-016: Voice-model authorization details.** MFX-VOICE-001 was searched by keyword only. Requirements (ownership, revocable access, no unauthorized impersonation) are implemented as checks, but the source was not read in full.

**UD-017: No editable-state round trip.** Reconstruction assesses state; it does not reconstruct an editable project.

**UD-018: Several source documents were only skimmed.** INTERFACE-001, MASTER-001, DEPENDENCY-001, PRESERVE-001, and RECONCILIATION-001 were skimmed or searched by keyword only. Full reading is needed before this package can be called complete against them.

**UD-019: Contract examples are conformant but use placeholders.** Values such as `example-timestamp` are structurally valid, not realistic. They prove schema conformance only.

## Not built

- Language bindings: none generated. `bindings/README.md` records the strategy only. No bindings have been generated or tested, so none is claimed.
- Real media, real project data, and platform or performance tests.
