# Welcome to Scholion 🦝✨

Scholion is a **private, local-first workspace for recorded evidence**.

It can inspect a recording, choose a safe way to run on the computer you actually have, transcribe locally, survive interruptions, preserve provenance, search a private corpus, navigate results back to verified canonical evidence, keep research notes attached to that evidence, save reusable research questions, manage generation-bound speaker labels, inspect transcript provenance, publish derived transcript views, play verified local source evidence, manage storage through reviewed custody plans, and perform explicit privacy-preserving application update checks in a native desktop shell.

You do **not** need to understand CUDA, DuckDB, SQLite, BM25, model revisions, signatures, or desktop IPC to use the product. Those are implementation details. The desktop should speak in recordings, transcripts, searches, notes, processing, speakers, playback, storage, updates, and evidence. Persistent in-app guidance explains unusual concepts at the point of use instead of assuming this documentation is open beside the app.

> **The short version:** your recording stays yours, canonical JSON remains inspectable evidence, your notes/speaker names/saved searches remain your knowledge, and most machinery built around those things can be thrown away and rebuilt.

For the project-wide user-data and network-activity contract, see **[Privacy Policy](../PRIVACY.md)**.

## What can Scholion do today?

This documentation describes the unreleased source-build stack (#323 → #324 → #325), not the current main branch or a production release. See the [integration and qualification record](development/feature-integration-2026-12-26.md).

| You want to… | Scholion currently… |
|---|---|
| Transcribe privately | runs faster-whisper locally from a model you explicitly install and Scholion revalidates before use |
| Avoid melting a smaller laptop | inspects effective CPU/RAM and compatible acceleration before choosing a strategy |
| Process from the desktop | provides readiness, model state, preflight, supervised start/cancel, progress, resume versus retry, and private-state discard |
| Survive interruption | checkpoints completed work and validates the original contract on resume |
| Keep the original intact | treats source media as read-only during normal processing and writes artifacts separately |
| Handle audio/video | selects one audio stream deterministically, requires an explicit user choice when a file contains multiple audio tracks, and canonicalizes the chosen track locally |
| Understand several embedded tracks | shows bounded source-declared title/language/default metadata, then re-runs backend preflight with the exact selected stream |
| Clean noisy audio | optionally applies deterministic local suppression with provenance/timeline checks |
| Work across languages | supports multilingual decoding plus conservative local language attribution |
| Distinguish speakers | preserves anonymous recording-scoped speaker evidence without claiming identity |
| Name known speakers | stores human display names separately and binds them to the exact canonical generation |
| Read handoffs/overlap | presents single-speaker, overlap, mixed, and unattributed spans without flattening uncertainty |
| Inspect a transcript | shows verified generation, selected audio stream, source availability, and processing provenance |
| Publish useful formats | produces canonical JSON plus rebuildable TXT/SRT/WebVTT, including post-hoc desktop publication |
| Search a private corpus | supports lexical BM25, optional semantic retrieval, hybrid RRF, and inspectable Research search options |
| Follow a result to evidence | verifies canonical generation and returns justified segment/word/context/seek coordinates |
| Play the cited recording | re-verifies the exact transcript generation and source before opening an opaque native audio/video session; multi-track sources currently refuse playback rather than risk the wrong embedded track |
| Keep durable research | stores evidence-anchored notes/tags/collections in authoritative private SQLite |
| Reuse questions | stores and edits full typed saved-search intent, then re-resolves current evidence |
| Remember libraries | persists explicit transcript/recording permissions without copying user media |
| Explore a corpus locally | counts terms, displays concordances, detects explicit abbreviation candidates and literal glossary mentions, scores adjacent collocations and compares disjoint corpora without a model (#324/#325) |
| Maintain your terminology | saves reviewed definitions, aliases and scopes through a desktop form, with revision history (#324) |
| Back up a project | creates, verifies and restores a portable archive into a fresh workspace via CLI (#323/#324) |
| Refresh an evolving corpus | incrementally reconciles changed canonical generations and can verify tracked evidence |
| Remove something safely | previews backend-calculated custody scopes/actions, requires an exact plan-bound confirmation, and gives source media its own second guard |
| Clean old processing state | previews eligible private workspaces and marks resumable interrupted/failed jobs before cleanup |
| Check for application updates | performs one explicit signed-metadata request to a fixed GitHub-hosted location; source builds without production verification material remain Updates off and make no request |
| Understand an unfamiliar screen | keeps re-openable, keyboard/touch-accessible contextual help in the app instead of relying on hover-only tips |
| Change appearance | offers Archive, Midnight, Paper, Moss, Plum, Ember, Pride, and Monochrome through one accessible Theme picker |

Packaged Windows/macOS preview qualification now also owns its FFmpeg/FFprobe dependency. Frozen Scholion resolves only the reviewed media tools bundled inside its managed runtime, release evidence records their identity, and packaged acceptance proves those exact bytes rather than inheriting whichever FFmpeg happens to be installed on the host. This is a release-engineering/security boundary, not something an ordinary user needs to configure.

### Model trust in plain language

Model installation is explicit. Scholion records the immutable provider revision it received, keeps that managed state local, and revalidates the snapshot before using it.

The stronger project-policy layer is also implemented now. When a reviewed model-trust catalog ships inside a Scholion release, installation requests the exact approved upstream revision and the complete downloaded file set, sizes, and SHA-256 values must match before that model can be called **trusted by this Scholion build**. Legacy locally valid models can remain visible/removable without being admitted for new transcription under enforcement.

The reviewed first-release production catalog now exists. Scholion pins immutable `tiny`, `small`, and `medium` faster-whisper revisions with reviewed license/source metadata and complete file-set/size/SHA-256 evidence. Hugging Face remains transport, not the trust authority, and future catalog changes remain explicit security-sensitive release changes.

See **[Signed update and model trust channel](security/update-model-trust.md)** and **[Production trust inputs](security/production-trust-inputs.md)**.

### Update trust in plain language

Scholion's update UI is manual. It distinguishes Off, Never checked, Checking, Up to date, Trusted update available, Staging/Staged, and bounded failure. Signed metadata must pass key/signature, publication/expiry, stable-channel, platform, anti-rollback, and equivocation checks before it can authorize an artifact. A downloaded artifact must then match the signed byte count and SHA-256 exactly.

A staged package is **not installed**. Strict native Ed25519 verification, deterministic public trust-input custody, the real production public-key catalog, the reviewed model catalog, production-shaped signed-fixture qualification, pre-handoff re-verification, and bounded native activation are complete. Windows publisher signing, representative macOS/Windows device behavior, remaining replacement/restart/recovery qualification, and final publication remain release gates.

An update check is network activity, but it is not behavioral telemetry. GitHub/CDN can observe ordinary connection metadata such as IP address and request time. Scholion does not send an installation ID, corpus/research content, hardware/model inventory, or product-behavior data.

## Pick your doorway

- **[Getting started](getting-started.md)** for the source-build path, desktop path, and first transcript.
- **[Audio tracks](audio-tracks.md)** for single-track behavior, explicit multi-track selection, source-declared track labels, canonical stream provenance, and the current playback limitation.
- **[In-app guidance](in-app-guidance.md)** for persistent help controls and why they describe rather than duplicate backend policy.
- **[Processing Center](architecture/processing-center.md)** for the desktop processing authority split.
- **[Transcript and speaker tools](transcript-tools.md)** for generation-bound details, speaker management, overlap presentation, and post-hoc publication.
- **[Verified native playback](native-playback.md)** for source re-verification, opaque media sessions, exact seek coordinates, and the multi-audio fail-closed rule.
- **[Storage and lifecycle controls](storage-lifecycle.md)** for plan-first transcript custody, source protection, private-state retention, and native boundary details.
- **[Find things across the whole local library](library-discovery.md)** for grouped Library discovery.
- **[Research search](research-search.md)** for Match, Search options, saved searches, and the typed backend contract beneath the ordinary UI.
- **[Your notes should survive the machinery](research-notes.md)** for evidence notes, tags, collections, saved research intent, anchor maintenance, and the freeform-notebook distinction.
- **[Local corpus analysis](corpus-analysis.md)** for desktop glossary editing, concordance, terminology, logDice and keyness with evidence return.
- **[Portable project backups](portable-projects.md)** for verified offline backup and fresh-workspace restore.
- **[Research notebooks](research-notebooks.md)** for the first-slice model-free notebook editor, immutable revision history, verified evidence references and plaintext publication.
- **[From search result to the exact evidence](evidence-navigation.md)** for verified canonical navigation and the evidence reader/cursor.
- **[Transcript time without calculator gymnastics](time-navigation.md)** for timeline and source-relative coordinates.
- **[Give the anonymous speakers names](speaker-names.md)** for human-authored display labels and generation semantics.
- **[Semantic search, without the mystery box](semantic-search.md)** for local semantic/hybrid retrieval.
- **[Signed update and model trust channel](security/update-model-trust.md)** for implemented supply-chain mechanics and privacy boundaries.
- **[Production trust inputs](security/production-trust-inputs.md)** for the implemented native verifier/custody contract plus the remaining real key/model provisioning and qualification sequence.
- **[OS distribution trust](security/os-signing-and-notarization.md)** for Windows publisher signing and the documented non-notarized macOS release path.
- **[Release-key ceremony](security/release-key-ceremony.md)** for the external private-key custody boundary and public catalog workflow.
- **[Pre-release security hardening](security/release-hardening.md)** for what still qualifies as a release gate versus post-MVP hardening.
- **[Desktop themes and accessibility](development/desktop-accessibility.md)** for the eight-skin semantic token system and contrast qualification.
- **[Frontend testing strategy](development/frontend-testing.md)** for frontend/backend test ownership and mutation policy.
- **[Architecture and redundancy audit](architecture/redundancy-audit.md)** for the completed architecture consolidation, post-update re-audit, and intentional remaining boundaries.
- **[Safe deletion and retention](architecture/safe-deletion-retention.md)** for the underlying custody contract.
- **[Active research and interoperability roadmap](post-mvp-roadmap.md)** and **[Living Research Dossiers](architecture/research-dossiers.md)** for the independent active product track and planned integrations.
- **[Adaptive corpus intelligence](architecture/adaptive-corpus-intelligence.md)** for implemented bounded linguistic/statistical analysis and the future adaptive execution and review architecture.
- **[SECURITY.md](../SECURITY.md)** for repository security reporting.
- **[Architecture](architecture/README.md)** and **[Development docs](development/)** for maintainers.

## The Scholion family portrait

![The Scholion family portrait diagram](./diagrams/generated/scholion-family-portrait.svg)

[Diagram source (Mermaid)](./diagrams/src/scholion-family-portrait.mmd)

Text fallback: canonical evidence feeds rebuildable search; search resolves back to verified evidence; durable notes/tags/collections, speaker labels, and saved searches remain authoritative human knowledge; lifecycle and refresh reuse those identities; the desktop Processing, Library, transcript-tools, playback, Research, Storage, and Updates surfaces consume the same application authorities. The first-slice notebook and glossary extensions preserve revisions without participating in the rebuildable search projection. Corpus reports are derived observations, and the portable archive copies authority rather than requiring the projection. This family portrait depicts the core evidence/search boundary; later extensions are detailed in the [research-state architecture](architecture/research-state.md).

## What belongs to you, and what can the raccoon rebuild? 🦝

| Data | What it is | Rebuildable? |
|---|---|---|
| Original recording | source evidence | **No** |
| Canonical transcript JSON | authoritative transcript evidence | **No** |
| Speaker display labels | user-authored knowledge | **No** |
| Research notes, tags, collections, anchors | user-authored knowledge | **No** |
| Saved searches | user-authored query intent | **No** |
| Notebook revisions and reference snapshots | human writing and captured evidence | **No** |
| Reviewed glossary revisions | human definitions, aliases and scope | **No** |
| Corpus analysis report | derived private observations with provenance | Yes, with exact inputs/settings |
| Portable project archive | deliberately retained backup of authority | Not a cache |
| Remembered locations | machine-local app preference | **No, but reconcile on another machine** |
| Theme preference | presentation preference | Yes / non-evidence |
| TXT / SRT / WebVTT | publication views | Yes |
| Normalized/enhanced working audio | private processing material | Yes |
| Checkpoint workspace after publication | execution/recovery state | Usually disposable |
| Lexical/semantic/research databases | derived projections | Yes |

If deleting a search projection destroys unique human-authored information, something has gone very wrong.

## The desktop today

Research/search, Processing, desktop comprehension/themes, transcript/speaker tools, verified native playback, re-openable contextual guidance, custody-aware Storage, and manual trusted-update presentation are coherent MVP slices.

Research uses ordinary product language by default. Processing presents backend planning/admission rather than duplicating it. Multi-track selection is backend-required and backend-replanned. Transcript tools pass exact generation identity into Python for details, speaker mutation, and publication. Playback does the same for source authorization, then Rust owns an opaque opened-file session.

Storage follows the same rule: React sends typed lifecycle intent and renders a plan calculated by application authority; Python recalculates at apply time and refuses stale confirmation. Updates likewise exposes only status/check/stage, a no-parameter pre-installation re-verification, and one zero-argument native handoff while application/native code owns endpoint, platform, trust state, staged path, artifact selection, and installer execution policy.

The architecture/redundancy audit remains closed after a post-#144 re-audit. The only new duplicate authority found was update-service construction inside the adapter, now moved back to application-layer composition. Duplicate supply-chain file hashing was also consolidated. The update bridge itself remains separate because network/trust/staging authority is not the same capability as ordinary desktop, playback, custody, or supervised Processing work.

## What comes next

The Scholion identity migration, application-side update/model-trust mechanics, pre-packaging milestone #145, Windows/macOS package foundation, deterministic package lifecycle/provenance, managed packaged FFmpeg/FFprobe custody, strict native Ed25519 verification, deterministic public trust-input custody, public-key ceremony support, and production-shaped real-trust qualification are complete.

The remaining first-release sequence is intentionally narrow:

1. **Platform distribution trust (#173):** complete Windows publisher signing and representative macOS open-source distribution/Gatekeeper evidence;
2. **Native update activation (#174):** close the remaining Windows publisher-verification/launch and representative replacement/restart/recovery qualification around the already-implemented bounded handoff;
3. **Representative Processing qualification (#114):** exercise the real native Processing transport on a CPU-only class and a supported-accelerator class, while #173/#174 own platform-specific Windows/macOS release behavior; and
4. **MVP release (#175):** publish the final candidate with checksums, deterministic provenance, SBOM material, signatures, and qualification evidence bound to the same bytes.

Official Linux binary packaging remains blocked by #135. The active track proceeds in parallel: #306 source setup, #307 portable CLI backup/restore (#323), #308 notebooks (first slice merged via #313), model-free corpus analysis and reviewed glossaries (#324), and statistical comparison (#325). Native portability, citations, structured research and adaptive corpus scheduling remain open. Packaged semantic custody and broader research features do not add gates to the first scoped Windows/macOS release.

See **[ROADMAP.md](../ROADMAP.md)** for the capability audit and detailed sequencing. Editorial/Mermaid rules live in **[documentation-style.md](documentation-style.md)**.
