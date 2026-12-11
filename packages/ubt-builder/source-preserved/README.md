# UBT-BUILDER-001 source-preserved clone

This directory preserves the retrieved original UBT source modules from the authoritative Quantum Physics Labs repository at commit `3de8d6da90e8e316eb1219ab14cedcbf4922813e`.

Original source paths:
- `src/lib/ubt-builder/bridge.ts`
- `src/lib/btc-interpret.ts`
- `src/lib/btc-crypto.ts`
- `src/routes/crypto-engine-builder.tsx`
- `tests/unit/ubt-builder.test.ts`
- `docs/ketchum/MAJOR_ARCHITECTURAL_EXPANSION.md`

The preserved source files are not rewritten to fit MFX-DJ. The original `bridge.ts` imports `@/lib/btc-crypto` and `@/lib/btc-interpret`, matching its original application alias. This source snapshot is therefore a provenance-preserving clone, not yet a standalone runnable package.

Original implemented scope, as evidenced by source:
- Bitcoin header verification explanation in English, Spanish, and French.
- Read-only interpretation of verification results.
- Hexadecimal ↔ binary conversion with byte-level round-trip checking.
- Malformed representation rejection.
- JSON lineage export in the original UI.

Explicitly not implemented by the original adapter:
- General-purpose universal language translation.
- General math/science/code translation.
- Voice input/output or live interpretation.
- Translation memory, glossary management, document translation.
- Universal technology builder.

Do not describe those expansion ideas as existing functionality. Implement them later as additive modules after the preserved clone has its own reproducible tests.

Source commit: `3de8d6da90e8e316eb1219ab14cedcbf4922813e`
Source repository: `Evank253/ketchums-quantum-physics-labs-by-quantara`
Source bridge blob: `7d727c09d9e9bd190d5b379e9b89af5ace23e3ea`
Source interpretation blob: `d04b2b93f5fe2b9c399b15fd3ad213ceb96a2aff`
Source crypto blob: `9a936ff9711127779de3a3f520eb9cb0f49457e6`
Source route blob: `d32d4f71e6dfa7c8a29a1bd920c975b065400eaa`
Source test blob: `dbc2536d55b8deffbbc5a5d4211e591f22b27295`

Verification status: source retrieved and copied; byte-for-byte local SHA-256 comparison has not been run in this GitHub-only operation. No source files in the original repository were modified.