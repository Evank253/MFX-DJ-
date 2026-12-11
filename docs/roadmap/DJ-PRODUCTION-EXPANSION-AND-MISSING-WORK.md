# MFX-DJ — Production Expansion & Missing-Work Register

**Target:** MFX-DJ-001 full DJ, remix, mashup, and music-production studio  
**Status:** PROPOSED ROADMAP — not a claim that these capabilities are implemented  
**Compatibility:** Additive; preserve existing MFX-DJ schemas/contracts and the UBT source snapshot.

## A. Existing schema-package gaps carried forward

The MFX-DJ-SCHEMA-002 implementation report and unresolved-issues report identify these known gaps. They must be resolved or explicitly accepted before a release claim:

1. Resolve render ownership conflict (SCH-016): OWNERSHIP-001 says MFX-RENDER-API; INTERFACE-002 does not list it.
2. Resolve synchronization ownership conflict (SCH-018): MFX-SYNC-API is not registered in INTERFACE-002.
3. Decide whether every transformation requires an authorization record; do not invent policy.
4. Obtain review/acceptance for BLK-005 formal schema definitions.
5. Add real production migration definitions and test rollback; current catalog is empty.
6. Implement persistent migration storage and recovery.
7. Implement beat-pad event → timeline conversion (TEST-040).
8. Define a separate preservation-manifest schema.
9. Add schema-to-schema structural diff tooling.
10. Define cross-device synchronization conflict resolution.
11. Execute MFX-DATA-TST-001..024 and obtain independent review of fixtures/expectations.
12. Decide nested execution-intent unknown-field policy.
13. Read the source documents listed under UD-018 in full.
14. Resolve voice-model authorization requirements against the complete MFX-VOICE-001 source.
15. Implement editable project reconstruction/round-trip.
16. Replace placeholder contract examples with realistic, reviewed examples.
17. Generate and test language bindings only after choosing supported languages and generators.
18. Reconcile the reported 177-file manifest with the 70-file commit change summary; verify the actual tree and regenerate the manifest only after all additions are final.
19. Build a ZIP from the verified tree and verify its contents against the manifest.
20. Verify original Python script and MFX-DJ-SCHEMA-001 baseline provenance independently; report says 17 source materials were preserved outside the package, but the current Git commit alone does not prove those originals are available in this clone.

## B. Professional DJ engine — recommended additions

### P0 — Core deck and audio reliability
- Low-latency audio engine with explicit device selection, sample-rate/buffer controls, output routing, headphone cue bus, master bus, and safe device-loss recovery.
- Two-deck foundation with a tested path to four decks; independent transport, pitch, tempo, jog, cue, loop and waveform state.
- Accurate beatgrid analysis and manual correction, including variable-tempo/live recordings.
- Tempo/pitch control, key lock/time-stretch quality modes, quantize, sync with visible source/target state, and beat/phrase alignment.
- Hot cues, memory cues, saved loops, beat jump, loop roll, slip mode, reverse, and quantized triggering.
- Library import, metadata normalization, waveform/key/BPM analysis, crates/playlists, smart filters, duplicate detection, missing-file repair, and backups.
- Recording with preflight checks, clipping warnings, file recovery, and explicit source/format settings.
- Crash-safe session recovery and performance mode that avoids blocking UI, network calls, or heavy analysis on the audio callback.

### P1 — Creative performance
- Real-time stem separation (vocals, drums, bass, other/instrumental) with precomputed fallback and CPU/GPU capability detection.
- Stem-aware crossfader, EQ, FX routing, stem mute/solo, acapella/instrumental extraction, and stem performance pads.
- Professional mixer: channel gain, 3/4-band EQ, filters, crossfader curves, sends/returns, metering, limiter and clipping protection.
- Tempo-synchronized FX rack, effect chains, presets, automation and per-deck routing.
- Sampler with banks, one-shots, loops, quantized launch, choke groups, sample recording and slicing.
- Beat slicer, loop slicer, cue-point performance pads, pattern player and groove/drum replacement.
- Harmonic mixing: key detection, Camelot display, compatible-key suggestions and manual override.
- Transition assistant that suggests (never silently applies) mix-in/mix-out points and phrase-aligned transitions.

### P2 — Full music-production studio
- Timeline/arrangement editor with multitrack audio, MIDI, automation lanes, clip launch and non-destructive edits.
- Piano roll, MIDI editor, chord/scale assistant, quantization, velocity, humanization and MIDI import/export.
- Instruments: drum machine, sampler, synth, bass, keys, orchestral and sound-design layers.
- Audio recording, comping, punch-in/out, take lanes, time stretch, pitch correction, fades and destructive-edit protection.
- Plugin hosting through a documented plugin boundary (VST3/AU/AAX support only where platform licensing and host implementation permit); internal native effects first.
- Bus/group routing, sidechain, sends/returns, automation, metering, reference tracks and mastering chain.
- Export: WAV/FLAC/MP3/AAC as supported, stems, MIDI, project archive, loudness target and metadata.
- Project templates, autosave, version history, undo/redo, portable media collection and offline project packaging.

### P3 — Live show and creator ecosystem
- MIDI learn/mapping profiles, HID/controller abstraction, controller feedback LEDs/displays, hardware capability registry and mapping test harness.
- DVS/timecode and external deck/mixer support only after audio-clock and latency validation.
- Ableton Link or equivalent shared clock; MIDI clock; external sync status and drift reporting.
- Video DJ mode, visuals, lyrics/captions, projection output, lighting/DMX/Art-Net integrations as optional modules.
- Broadcast/stream output, mic/MC channel, talk-over/ducking, scene switching and recording.
- Setlist planning, history, cue sheets, event prep, cloud sync and collaboration with explicit conflict handling.
- Mobile touch layout and offline PWA companion; desktop audio engine remains the authoritative low-latency performance runtime.

## C. UBT-powered creator workflows

Keep UBT independently callable. After the source-preserved clone is made runnable and behaviorally verified, connect it through an adapter:

- Bilingual lyric drafting and side-by-side alignment.
- Preserve syllable count, stress, rhyme scheme, phrasing, meaning and singability as separate measurable constraints.
- Pronunciation/phoneme and syllable timing annotations.
- Multilingual captions, show notes, metadata and release descriptions.
- Glossaries for artist names, slang, genre terms and project-specific vocabulary.
- Optional speech transcription and interpretation; explicit consent and local/remote processing labels.
- Translation uncertainty and human review queue. Never silently overwrite source lyrics.
- Musical translation evaluation: bilingual human review plus rhythm/phrase fit; a generic text similarity score is not sufficient.

## D. Architecture and delivery rules

- Separate audio real-time thread from UI, network, AI, file indexing, stem analysis and translation tasks.
- Use immutable project revisions, append-only provenance events, SHA-256 content manifests and non-destructive transformations.
- Every generated or translated asset records source IDs, tool/model/version, settings, timestamp, output hash and review state.
- Capability ≠ evidence ≠ qualification ≠ permission ≠ authorization ≠ ratification.
- No feature is PASS solely because a schema or mock test passes. Audio latency, glitch rate, device matrix, stem quality, export correctness and recovery need measured tests.
- Use optional adapters for cloud providers; core library, editing, and project recovery must work offline.
- Do not bundle copyrighted sample packs or music. Users supply licensed content.

## E. Suggested implementation order

1. Reconcile the current schema tree, manifest, source provenance and ZIP.
2. Make the source-preserved UBT clone independently buildable without changing the preserved files; reproduce its original tests.
3. Add MFX-DJ-specific UBT adapter and bilingual lyric workflow behind feature flags.
4. Close P0 audio/deck/library/recovery requirements.
5. Implement P1 creative performance modules.
6. Implement P2 production workflow.
7. Add P3 hardware, live-show and collaboration integrations.
8. Add measurable acceptance tests, independent review, release manifest and distribution archive.

## F. Release gate

Every roadmap item must carry one of: `NOT_STARTED`, `IN_PROGRESS`, `IMPLEMENTED_UNTESTED`, `TESTED_PASS`, `TESTED_FAIL`, `BLOCKED`, or `NOT_APPLICABLE`, with evidence links and test environment. No blanket completion status is allowed.
