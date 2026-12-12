# MFX-DJ-SCHEMA-002 — Stage 5 (v0.5.0)

**Stage:** Advanced Integrity, Recovery & Project Continuity  
**Baseline:** Stage 4 v0.4.0  
**Status:** Initial implementation built; local automated tests recorded as passing. Production readiness and release approval are not established.

## Implemented scope

- Read-only whole-project manifest verification.
- SHA-256 and byte-size verification for declared assets.
- Missing, unreadable, mismatched, duplicate-ID, duplicate-content, and unsafe-path reporting.
- Dependency reference validation.
- Ten editable production roles: original audio, stems, MIDI, beat-pad data, vocal data, effects/automation, arrangement, AI production, plugin dependencies, and project history.
- Copy-on-write checkpoint creation.
- Recovery into a new destination only; existing destinations are not overwritten.
- Copy-on-write transactional save with a journal and source preservation.
- Interrupted-job classification. A verified checkpoint creates a PARTIAL resume candidate, not a false COMPLETE render result.
- Local device-transfer declaration checks.
- JSON audit reports and a command-line interface.

## Run

From the Stage 5 package root:

```bash
python -m integrity_recovery verify fixtures/stage5/complete-project
python -m integrity_recovery checkpoint fixtures/stage5/complete-project /tmp/mfx-checkpoints
python -m integrity_recovery recover /tmp/mfx-checkpoints/<checkpoint-id> /tmp/mfx-restored-project
python -m unittest discover -s tests -p 'test_stage5_integrity_recovery.py' -v
```

The runtime uses the Python standard library.

## Manifest contract

A project root contains `project-manifest.json`. Each artifact has a unique `artifact_id`, project-relative `path`, expected `sha256`, optional `size_bytes`, `editable_role`, and `depends_on` references. See `fixtures/stage5/complete-project/project-manifest.json`.

A missing expected hash is NOT_CHECKED, not VERIFIED. Duplicate content hashes are reported but not automatically deduplicated because identical bytes can represent distinct project assets.

## Result semantics

- **COMPLETE:** every declared artifact is verified, dependencies resolve, and all required editable roles are present.
- **PARTIAL:** recoverable project has missing/corrupt/unhashed assets, unresolved dependencies, or incomplete editable coverage.
- **BLOCKED:** required input or precondition is absent, or overwrite would occur.
- **FAILED:** operation failed; source is retained.
- **QUARANTINED:** invalid manifest, unsafe path, or identity ambiguity makes safe processing inappropriate.

A project that merely plays or renders is not sufficient. Editable production structure must also pass.

## Executed verification recorded in this package

- Stage 5 tests: 15/15 PASS.
- Inherited Stage 4 tests: 13/13 PASS.
- Inherited Stage 3 tests: 21/21 PASS.
- Inherited Stage 2 tests: 6/6 PASS.
- Combined automated tests: 55/55 PASS.
- Schema-definition validation: 36/36 PASS.
- Stage 4 inherited-file comparison: 158/158 identical.
- Package SHA-256 and ZIP verification reports are supplied separately.

These results are the package's recorded local execution evidence. They are not a claim that the GitHub PR reran the tests.

## Boundaries / NOT ESTABLISHED

- The Stage 5 project-manifest contract is not yet integrated into the canonical 18 schema families or the live MFX-DJ runtime.
- Checkpoints are local filesystem snapshots; no background scheduler or OS crash hook is installed.
- Interrupted render classification identifies a resume candidate; it does not resume an audio-render engine.
- Device transfer checks a local declaration; it does not connect to or verify a remote device.
- Cloud sync, conflict merge, plugin binary portability, codec availability, and full audio-device reconstruction are not established.
- Power-loss durability and filesystem-specific atomicity have not been tested on Windows, iOS, or Android hardware.
- No production readiness or release approval is claimed.

## Baseline preservation

Stage 5 is a separate v0.5.0 package derived from Stage 4 v0.4.0. Earlier stage packages are preserved as separate baselines and are not modified by this Stage 5 addition.
