# MFX-DJ-SCHEMA-002 v0.1.0: Coverage Report

Source: MFX-SCH-TST-001..054 (MFX-DJ-SCHEMA-001 section 33). All 54 IDs were confirmed present in the source text by grep. The machine-readable map is `tests/traceability.json`, and `tests/test_traceability.py` checks that every cited test and fixture exists.

## Summary

| Status | Count | Meaning |
|---|---|---|
| COVERED | 16 | Executed by named tests that pass |
| COVERED_BY_FIXTURE | 29 | Executed by fixtures through the expectation harness that pass |
| PARTIAL | 8 | Partly exercised; the notes say what is missing |
| NOT_IMPLEMENTED | 1 | No implementation exists |
| **Total** | **54** | |

"COVERED" here means the test runs and passes. It does not mean the requirement is accepted. No criterion is marked PASS for work that was not run.

## Gaps

| ID | Status | Gap |
|---|---|---|
| MFX-SCH-TST-040 | NOT_IMPLEMENTED | Beat-pad to timeline conversion does not exist (UD-007) |
| MFX-SCH-TST-038, 039 | PARTIAL | Inline UUID redefinition is checked, but timestamp and version reuse are not checked; MIDI track references are checked for existence only |
| MFX-SCH-TST-043 | PARTIAL | MIDI event ticks are not converted or compared to the timeline timebase |
| MFX-SCH-TST-046 | PARTIAL | No separate preservation-manifest schema (UD-008) |
| MFX-SCH-TST-051 | PARTIAL | No schema-to-schema diff tool (UD-009) |
| (see traceability) | PARTIAL | No storage-level source preservation in the validator |
| (see traceability) | PARTIAL | No real-time execution path to test (UD-010) |
| (see traceability) | PARTIAL | No editable-state round trip (UD-017) |

The traceability notes give the exact criterion for each row. Use `tests/traceability.json` as the source for the final mapping.

## Fixture coverage by category

| Category | Fixtures | Expected outcomes tested |
|---|---|---|
| valid | 1 bundle + 18 contract examples | VALID; 29 records; all 24 record types |
| invalid | 12 | INVALID (structural and semantic) |
| cross-reference | 9 | INVALID, BROKEN_REFERENCE, ownership, lineage, tempo, duplicate IDs |
| authorization | 11 | BLOCKED, INVALID, NOT_CHECKED, VALID for revoked, expired, denied, scope, requester, missing, and voice-model cases |
| preservation (integrity) | 6 | VERIFIED, MISMATCH→QUARANTINED, MISSING, path escape, UNSUPPORTED |
| reconstruction | 2 | BLOCKED (essential missing), PARTIAL (dependency) |
| compatibility | 5 | INCOMPATIBLE, VALID_WITH_WARNINGS (unknown field preserved), clean |
| migration | 0 fixture files | Migration tests use test-only migrations inside `tests/` (see UD-006) |

The migration fixture folder (`fixtures/migration/`) is not created. The brief allows test-only migrations to stay in `tests/`, and no production migration exists at v0.1.0. This is a stated scope limitation, not a pass.

## Data acceptance tests MFX-DATA-TST-001..024

These are proposed and unexecuted (text 5 section 11). They are not counted as passing. Mapping to the fixtures above is partial, and no separate per-test evidence record has been produced for them. This is UD-013.

## Evidence fields

The per-test evidence record (TEST-001 section 10) is partly covered: `reports/junit.xml` records test name, result, and timing. Fields that need a human (tester, reviewer, disposition) are left unset. Results are reported as PASS only for tests that ran and passed in this session.
