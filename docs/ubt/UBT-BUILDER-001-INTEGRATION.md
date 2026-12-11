# UBT-BUILDER-001 — MFX-DJ Integration Specification

**Status:** PROPOSED — architecture recorded; executable clone not yet implemented  
**Target:** MFX-DJ as a separately callable subsystem  
**Source preservation:** The original UBT-BUILDER-001 project is authoritative and must remain unchanged.

## 1. Purpose

Integrate a faithful, independently callable implementation of **UBT-BUILDER-001 — Universal Bilingual Bidirectional Translator & Builder** into MFX-DJ. It must not be buried inside the songwriting UI or coupled exclusively to the DJ workflow.

The MFX-DJ integration is an additive clone/port. It is not a replacement for, or a modification of, the original UBT source project.

## 2. Source gate — unresolved

The original UBT source project is not present in this MFX-DJ commit. The known source lineage points to the separate Quantum Physics Labs project. Before claiming a faithful clone, acquire and inspect the authoritative source, including (where present):

- `src/lib/ubt-builder/bridge.ts`
- `docs/ketchum/MAJOR_ARCHITECTURAL_EXPANSION.md`
- UBT schemas, contracts, tests, fixtures, adapters, and build configuration.

Record source commit/ref, file inventory, and SHA-256 hashes. Preserve originals read-only. Compare the port against the original behavior. Do not invent missing implementation details or claim parity without differential tests.

## 3. Product boundary

UBT is a standalone subsystem exposed through a stable callable interface. MFX-DJ may invoke it for creator workflows, including lyric translation, bilingual lyric alignment, pronunciation guidance, vocal-session interpretation, and subtitle/caption preparation. Those integrations must remain optional; the UBT core must also work independently of music projects.

## 4. Capability model

The following are target capabilities, not claims that the current source already implements them:

1. Bidirectional translation between a selected source language and target language.
2. Text interpretation with source/target language detection and explicit override.
3. Meaning-preserving reconstruction, preserving tone, register, idiom, intent, and context.
4. Alternative translations with explanations of meaningful differences.
5. Translation memory, user glossaries, domain terminology, and per-project terminology profiles.
6. Builder mode for configuring language pairs, domain packs, workflows, policies, and provider adapters.
7. Interpreter mode for turn-based conversations, speaker attribution, interruption handling, and translated transcript alignment.
8. Speech pipeline adapters: speech-to-text, translation/interpretation, and text-to-speech. Real-time operation is provider/device dependent and must be measured.
9. Structured representation adapters for mathematics, programming languages, logic, symbolic notation, binary, and hexadecimal only where the original source demonstrates those capabilities.
10. Confidence/uncertainty reporting, ambiguity flags, review workflow, and round-trip comparison.

## 5. Translation pipeline

`INGEST → DETECT → NORMALIZE → INTERPRET → REPRESENT → TRANSLATE → RECONSTRUCT → VERIFY → PRESENT`

Every result should retain:
- original input and detected/selected language;
- target language and language-pair identifier;
- normalized and interpreted representations;
- selected translation and alternatives;
- glossary/translation-memory versions used;
- provider/model and version, when applicable;
- confidence and uncertainty signals;
- warnings, omissions, and unresolved ambiguity;
- timestamps and correlation identifiers;
- review/approval disposition.

A round trip is a diagnostic, not proof of semantic equivalence. The system must not silently claim exact equivalence where meaning, idiom, or cultural context is ambiguous.

## 6. Interpreter workflow

For live or turn-based interpretation:
- preserve original utterances;
- assign stable speaker IDs without guessing identity;
- maintain turn order and timestamps;
- distinguish partial from final recognition results;
- support correction and re-translation;
- align original and translated transcript segments;
- expose latency, dropped/uncertain segments, and provider failures;
- never present an unverified partial transcript as final.

## 7. Builder workflow

`DEFINE DOMAIN → SELECT LANGUAGES → CONFIGURE GLOSSARY → SELECT ADAPTERS → DEFINE POLICIES → TEST PAIRS → PACKAGE PROFILE → PUBLISH`

Builder-created profiles are versioned artifacts. Include deterministic configuration export, validation, compatibility metadata, and rollback. A profile must not contain provider secrets; secrets belong in runtime secret storage.

## 8. MFX-DJ integration

Expose UBT through a standalone service/module boundary and the existing universal request/response envelope where compatible. Suggested operations:

- `ubt.detect_language`
- `ubt.translate`
- `ubt.interpret_turn`
- `ubt.align_bilingual_text`
- `ubt.compare_round_trip`
- `ubt.glossary.validate`
- `ubt.profile.build`
- `ubt.profile.validate`
- `ubt.session.start`
- `ubt.session.end`

DJ-specific consumers may call these operations but must not own the translation engine.

## 9. Safety, privacy, and authorization

- Require explicit user selection/consent before sending private audio or text to an external provider.
- Clearly identify local versus remote processing.
- Do not retain audio or transcripts beyond configured retention.
- Protect credentials and redact secrets from logs.
- Preserve original content; translations are derived artifacts with provenance.
- Require human review for high-impact, legal, medical, safety-critical, or public-release translations.
- Do not imitate a real speaker's voice without documented authorization.
- Treat provider output as untrusted input and validate it before downstream use.

## 10. Verification required before release

- Source-to-port behavior comparison against the authoritative UBT implementation.
- Unit tests for language directionality, ambiguity, idioms, punctuation, numbers, names, and mixed-language input.
- Glossary and translation-memory precedence tests.
- Round-trip diagnostic tests that do not equate round-trip equality with correctness.
- Interpreter turn ordering, partial/final transcript, speaker attribution, interruption, and recovery tests.
- Provider timeout, rate-limit, unavailable-model, and offline-mode tests.
- Privacy, retention, secret-redaction, and authorization tests.
- MFX-DJ integration tests proving UBT remains callable without a DJ project.
- Deterministic profile export/import and migration tests.
- Independent bilingual human review using a documented evaluation set.

## 11. Schema and contract versioning

Do not silently alter the existing 18 family schemas or 18 contracts. After source inspection and interface review, propose additive UBT schema/contract identifiers in a new versioned change set (initial candidates: `MFX-SCH-019` and `MFX-CONTRACT-019`). IDs are provisional until registry and ownership review. Add fixtures, traceability entries, migrations where needed, and manifest entries together.

## 12. Current blockers

- Authoritative UBT source repository/ref and complete file inventory have not been inspected in this MFX-DJ task.
- Existing MFX-DJ commit's source/package layout and manifest discrepancy need resolution before integration.
- Exact supported languages, speech providers, offline capabilities, and latency targets must be derived from source or explicitly approved requirements.
- No executable UBT clone, generated bindings, or passing integration tests are claimed by this specification.

**Release rule:** UBT integration remains `PROPOSED` until source lineage is preserved, implementation is present, and the verification suite passes.