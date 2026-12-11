# MFX-DJ-SCHEMA-002 v0.1.0: Validation Report

All results below come from commands executed in this session. Logs are in `reports/`.

## 1. Commands and results

| Check | Command | Result | Evidence |
|---|---|---|---|
| Test suite | `python -m pytest -o addopts="" -v --junitxml=reports/junit.xml` | **182 passed, 0 failed, 0 errors, 0 skipped** | `reports/test-results.txt`, `reports/junit.xml` |
| Fixture expectations | `python tools/fixtures/run_expectations.py` | **46 of 46 fixtures matched their expected outcome** | `reports/fixture-results.txt` |
| Contract examples | `python tools/fixtures/build_contract_examples.py` | 18 valid examples conform; invalid examples are rejected by the test suite (the generator refuses to write an invalid example that still validates) | `reports/contract-examples.txt` |
| Reproducibility | Ran all generators twice; hashed every generated file (sorted) into one tree digest | **Identical** (digest `edcc24b7b0534de8` on both runs) | this session |
| Manifest verification | `python tools/verify_manifest.py` (standard library only) | See section 4 | `reports/manifest-verification.txt` |

## 2. Test breakdown

The suite covers:
- `test_schema_documents.py`: 44 documents Draft 2020-12 valid; namespace; 72 references resolve offline; owners match OWNERSHIP-001 section 7; record-type coverage (24); version declarations; unique family IDs; common identifiers reused.
- `test_contracts.py`: contract metadata complete; valid examples conform; invalid examples are rejected (parametrized over the 18 contracts).
- `test_fixtures.py`: all 46 fixtures against their expected outcome; population minimums; reference bundle covers all 24 record types; the harness does not mutate the committed content.
- `test_outcomes_and_layers.py`: NOT_CHECKED is never VALID; severity order; standalone scope; bundle mode; timing (exact conversion, rounding policies with residuals, variable tempo maps, round trip, cross-clock refusal); timestamp parsing.
- `test_migrations.py`: test-only migration; input not mutated; migrated copy validated; lossy fields reported; migration record conforms to the supporting schema; failed migration discards the copy; no path fails closed; rollback restores the source; production catalog empty.
- `test_registry.py`: discovered envelope; known properties derived from documents; remote retrieval refused; duplicate IDs rejected; registry index matches documents (SHA-256).
- `test_traceability.py`: all 54 criteria present; statuses from vocabulary; PARTIAL and NOT_IMPLEMENTED have notes; every cited test and fixture exists.

## 3. Defects found and fixed during build and validation

Each item was a real failure seen in a run, then traced to a cause and fixed in code or a generator. Expectations were changed only where the expectation itself was wrong (ADD-011).

1. Body `$ref` targets were unresolved in the registry; fixed by resolving `#/$defs/*`.
2. An invented TRANSFORMATION authorization rule made the first valid bundle INVALID; the rule was removed (ADD-006).
3. Invalid enum values and field names in the first valid bundle; corrected in the fixture generator.
4. Contract example generator: allOf merge dropped root properties; `$ref` resolver lost scope; placeholder UUID/timestamp values were malformed; a pattern escape was wrong. All fixed in the final run.
5. The timeline-event contract declares its required list in `x-mfx-required-properties`; the generator read the root `required` instead. Fixed.
6. Reconstruction treated every absent category as a gap; absent is now NOT_PRESENT.
7. Migration records did not conform to the supporting schema; migrations now emit conforming records.
8. Standalone migration could never be accepted, because cross-reference is NOT_CHECKED; `local_outcome()` added (ADD-007).
9. An expectation for `xref-render-output-unregistered` was wrong (bundle is INVALID, not PARTIAL); corrected (ADD-011). The validator was correct.
10. Integrity failures reconstructed as FAILED; changed to QUARANTINED (ADD-005).
11. Traceability test names were not checked against the function list until `test_traceability.py` was added.

## 4. Manifest verification

See `manifest-verification.txt`. The verifier uses only the standard library. It checks each SHA-256 entry and reports any unlisted file.

## 5. Not validated

- Real project data and real media. All content is generated test content.
- Independent review of fixtures and expectations (TEST-001 section 10 requires an independent reviewer).
- Performance and real-time behaviour (TEST-001 sections 6 and 7 are not in scope for a schema package).
- Platform compatibility of implementations (TEST-001 section 7).
