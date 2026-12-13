# MFX-DJ-SCHEMA-002 — Stage 4 (v0.4.0)

**Scope:** initial executable migration, compatibility-path, copy-on-write, and asset reconstruction infrastructure.

## Implemented
- Explicit version detection (`schema_version` or `package_version`); no shape-based guessing.
- Active directed migration graph with deterministic path planning; no implicit downgrade.
- Declarative `set_default`, `rename`, and `remove` operations.
- Unknown fields preserved by default; no blanket object reconstruction or field filtering.
- Lossy `remove` operations require migration declaration plus scoped `ALLOW` evidence and a human approval receipt ID.
- Source document is deep-copied; file migrations require a distinct destination and refuse overwrite; destination writes are atomic.
- Per-step canonical SHA-256 audit hashes and source/destination file hashes.
- Manifest-based asset reconstruction with path traversal, missing-file, size, and SHA-256 checks. Any failed asset blocks reconstruction before output creation.
- Reconstruction writes into a new output directory and never modifies source assets.

## Run
From this package directory:

```bash
python -m unittest discover -s tests -p 'test_stage4_migration.py' -v
python -m migration_engine source.json migrated.json 0.4.0
```

The CLI is copy-on-write. It will not overwrite an existing destination. A lossy migration requires `--authorization-json` containing a scoped decision, for example `{"decision":"ALLOW","scope":"MIGRATION_ID","human_approval_id":"RECEIPT_ID"}`. This is evidence validation only; it is not external identity authentication or proof that the receipt is genuine.

## Migration registry
The included active path is an illustrative package-version chain `0.1.0 → 0.2.0 → 0.3.0 → 0.4.0`. These migration steps add metadata defaults and preserve all unknown fields. They are not yet schema-family-specific transformations and do not establish that arbitrary historic project files validate against every intermediate schema. No reverse migrations are registered.

## Compatibility boundaries
- Forward path exists for the three registered edges.
- Backward compatibility/downgrade is deliberately BLOCKED when no explicit reverse migration exists.
- Compatibility is not inferred solely from semver; callers must validate migrated records against the appropriate target schema and run semantic/cross-record validation.
- No lossy migration is active in the supplied registry.
- No actual DAW project/audio rendering or device-level reconstruction is claimed.

## Status
Stage 4 implementation is an initial foundation. The included tests exercise migration engine mechanics and reconstruction safeguards. Production readiness, exhaustive per-family migrations, real project reconstruction, external authorization integration, platform hardware testing, and release approval remain NOT_ESTABLISHED / NOT_RUN.
