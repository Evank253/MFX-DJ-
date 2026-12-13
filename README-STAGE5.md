# MFX-DJ-SCHEMA-002 — Stage 5 (v0.5.0)

**Scope:** project-wide integrity, dependency checks, editable-structure verification, copy-on-write transactions, checkpoints, recovery, interrupted-job classification, device-transfer declarations, and audit reporting.

## What is implemented

- Read-only whole-project manifest verification with SHA-256 and byte-size checks.
- Safe relative-path enforcement; path traversal and absolute paths are quarantined.
- Duplicate artifact-ID detection, duplicate-content reporting, and dependency resolution.
- Explicit editable-role coverage for original audio, stems, MIDI, beat-pad data, vocals, effects/automation, arrangement, AI production, plugin dependencies, and project history.
- Copy-on-write checkpoint creation with a staging directory and atomic directory rename.
- Recovery into a new destination only; an existing destination is never overwritten.
- Recovery is `COMPLETE` only when the restored project passes integrity and editable-role verification.
- Copy-on-write transactional save with a journal and source preservation.
- Interrupted save/render classification: a verified checkpoint creates a `PARTIAL` resume candidate, never a false `COMPLETE` render/save result.
- Device-transfer declaration checks. This is local evidence validation, not remote-device connectivity or hardware verification.
- JSON reports and a CLI.

## Project manifest contract

A project root must contain `project-manifest.json` with this general shape:

```json
{
  "project_id": "project-123",
  "schema_version": "0.4.0",
  "required_editable_roles": ["original_audio", "stems", "midi", "beat_pad", "vocal", "effects_automation", "arrangement", "ai_production", "plugin_dependencies", "project_history"],
  "artifacts": [
    {"artifact_id":"asset-1", "path":"assets/source.wav", "sha256":"<64 hex chars>", "size_bytes":1234, "editable_role":"original_audio", "depends_on":[]}
  ]
}
```

Each artifact path is relative to the project root. SHA-256 is required for a `VERIFIED` result. A missing hash is `NOT_CHECKED`, not PASS. A duplicate content hash is reported, not automatically deleted: two distinct assets may legitimately have identical bytes.

## Run

From this package directory:

```bash
python -m integrity_recovery verify /path/to/project
python -m integrity_recovery checkpoint /path/to/project /path/to/checkpoints
python -m integrity_recovery recover /path/to/checkpoints/checkpoint-id /path/to/new-project-location
python -m unittest discover -s tests -p 'test_stage5_integrity_recovery.py' -v
```

## Status semantics

- `COMPLETE`: every declared artifact is verified, dependencies resolve, and all required editable roles are present.
- `PARTIAL`: recoverable project has missing/corrupt/unhashed assets, unresolved dependencies, or incomplete editable coverage. It cannot be promoted to complete.
- `BLOCKED`: required input or precondition is absent, or overwrite would occur.
- `FAILED`: an operation failed during execution; source is retained.
- `QUARANTINED`: manifest/path/identity ambiguity makes safe processing inappropriate.

A successful copy operation is not proof of complete project recovery. A project that merely renders or plays is not sufficient; editable production roles must also pass.

## Boundaries / NOT ESTABLISHED

- The manifest format is a Stage 5 package contract and is not yet integrated into the 18 canonical schemas or live MFX-DJ runtime.
- Checkpoints are local filesystem snapshots; no background scheduler or OS crash hook is installed.
- Interrupted render classification identifies a resume candidate but does not resume an audio render engine.
- Device transfer checks the local project and declared destination ID; it does not connect to another device or prove remote receipt.
- No cloud sync, conflict merge, plugin binary portability, codec availability, or DAW/audio-device reconstruction is claimed.
- Power-loss durability and filesystem-specific atomicity have not been tested on Windows, iOS, or Android hardware.
- Duplicate content is flagged for review; automatic deduplication is intentionally absent.
- Stage 4's migration registry and transformations are inherited unchanged; Stage 5 does not add per-family migrations.

## Baseline and release status

Stage 5 is a separate copy derived from Stage 4 v0.4.0. Stage 1–4 packages are not modified. The package is an initial executable foundation; production readiness and release approval are not established.
