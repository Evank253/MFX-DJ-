# Language bindings: strategy and status

**Status: no bindings were generated for v0.1.0.**

No generator was run, so there are no generated types, no generator version, and no binding test results.
The brief forbids unverified bindings, and none were produced.

## Strategy for a future bindings step

1. Generate from `schemas/*.schema.json` and `contracts/*.schema.json` only (the canonical documents).
2. For each target language, record in this directory: generator name, generator version, command line,
   input document hashes (from `manifests/SHA256SUMS`), output hashes, and the test run that executed
   the generated types against `fixtures/valid` and `fixtures/invalid`.
3. Treat any binding whose generated types accept an `fixtures/invalid` instance as a failed binding.
4. Shared language types (DATA-001 section 12, item 2) remain an unresolved issue (UD-017).

Target languages and generators are not chosen in this version (see reports/unresolved-issues.md, UD-011).
