# MFX-DJ-SCHEMA-002 — Stage 2 Validation Infrastructure

**Package version:** 0.2.0-stage2  
**Status:** Implemented locally; verification results are recorded in `reports/stage2-test-results.txt`. This is not ratified or release-approved.

## Added capabilities

1. Structural JSON Schema validation against all 18 family schemas using the local common-schema registry.
2. Semantic checks for timeline event ranges, timestamps, 4x4 pad index uniqueness, AI execution evidence, voice model status/consent metadata, completed render output, and synchronization conflict completion.
3. Cross-record project, asset, and revision reference checks within the submitted bundle.
4. Audio/timeline checks that keep integer audio sample positions distinct from PPQ musical ticks.
5. Optional local asset SHA-256 and byte-size verification with VERIFIED, MISMATCH, MISSING, and UNREADABLE outcomes. Path traversal outside `--asset-root` is rejected.
6. Fail-closed authorization evidence checks for executed AI operations and voice-model use. These checks inspect supplied records only; they do not contact an identity provider or consent repository.
7. Machine-readable JSON reports with layer statuses, issue codes, source record paths, integrity results, and explicit limitations.

## Run

From this directory:

```bash
python -m validation bundle.json --report report.json
python -m validation bundle.json --asset-root ./assets --report report.json
python -m unittest discover -s tests -v
python tests/validate_schema_definitions.py
```

Bundle format: `{"records": [...], "authorization_decisions": [...]}`. Integrity remains `NOT_CHECKED` unless `--asset-root` is explicitly provided. Cross-record checks can only resolve records included in the same bundle. The validator is read-only.

## Stage 2 boundaries

- Existing Stage 1 schemas and contracts are copied unchanged into this Stage 2 working package.
- The Stage 1 directory and Stage 1 ZIP are not modified.
- Semantic rules are an initial implementation and are not yet a complete formal rules catalogue.
- No external authorization, remote storage, cloud sync, audio runtime, or actual DSP execution is tested.
- `PASS_WITH_UNCHECKED` is deliberately distinct from `PASS`.
