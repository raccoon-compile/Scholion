# Scholion 🦝✨

**A private, local-first workspace for recorded evidence.**

Scholion turns audio and video into reproducible canonical transcripts, preserves source and processing provenance, lets people search a private corpus and navigate results back to exact verified evidence, and keeps notes, notebooks, tags, collections, speaker labels, and saved research questions as durable user-owned knowledge.

Transcription is the engine room, not the whole product. Scholion also inspects the machine, chooses a safe local execution strategy, manages model custody, survives interrupted work, keeps word-level timing and anonymous-speaker evidence, publishes portable transcript views, incrementally reconciles an evolving library, plays verified local source evidence, and gives deletion the same explicit custody rules as creation.

Canonical transcript JSON is authoritative transcript evidence. Human-authored research state is authoritative user knowledge. DuckDB search/research projections and publication formats are rebuildable. The original recording is read-only throughout normal processing and can only be deleted through a separate explicit provenance-checked operation.

> **Scholion's product rule:** do complicated work locally, keep the evidence understandable, portable, and owned by the user.

## Why Scholion?

A *scholion* is an explanatory, critical, or interpretive note attached to a text; the plural is *scholia*. The name matches the product's evidence model: the recording and canonical transcript remain the source evidence, while human notes, labels, collections, and saved research questions accumulate around verified passages without replacing the source. See **[Product identity](docs/product-identity.md)** for the canonical naming contract.

Start with **[docs/README.md](docs/README.md)** for human-facing documentation or **[Getting started](docs/getting-started.md)** for the shortest clone-to-transcript path. The desktop also keeps contextual help available inside the app so ordinary use does not depend on having repository docs open. See **[Privacy Policy](PRIVACY.md)** for the project's user-data and network-activity contract. See **[Code signing policy](docs/security/code-signing-policy.md)** for the provider-neutral release-signing and final-byte trust contract.

## macOS distribution notice

Scholion is free and open-source software. The project does **not** currently participate in Apple's paid Developer ID/notarization program, so the planned macOS release will not carry Apple Developer ID notarization. macOS may therefore warn that it cannot verify the developer or require explicit per-app approval before first launch. Exact wording and approval flow can vary by macOS version.

That platform warning is not the project's trust boundary. Scholion release metadata is signed with the project's Ed25519 release key and binds the exact platform artifact by size and SHA-256. Releases also publish checksums, deterministic provenance, SBOM material, and qualification evidence for the exact distributed bytes. This is **Scholion project verification**, not Apple certification.

Do not disable Gatekeeper globally to run Scholion. If macOS blocks first launch, use the operating system's explicit per-app approval flow only after confirming that the downloaded artifact matches Scholion's published release evidence. If the project later has funding for Apple Developer Program membership, Developer ID signing/notarization can be added as an additional platform trust layer without replacing Scholion's own release verification.

## What can it do right now?

This documentation describes the unreleased source-build stack (#323 → #324 → #325), not the current main branch or a production release. See the [December integration and qualification record](docs/development/feature-integration-2026-12-26.md) for separate candidate branches and outstanding checks.

Scholion is pre-production, but the backend and desktop cover a coherent path from importing a recording through local processing, evidence search, durable research, transcript/speaker management, verified local playback, custody-aware storage management, and explicit privacy-preserving update checks.

| Area | Current foundation |
|---|---|
| Local transcription | faster-whisper CPU/int8 and CUDA-capable strategies with explicit managed model revisions |
| Hardware awareness | process-visible CPU/RAM, affinity/cgroup limits, accelerator topology, engine capability negotiation, resource admission |
| Media handling | FFprobe inspection, explicit embedded-audio-track confirmation for multi-track files, deterministic exact-stream FFmpeg canonicalization, exact source-relative work windows |
| Reliability | private checkpoints, validated resume, contiguous checkpoint ordering, bounded accelerated prefetch |
| Languages | multilingual decoding plus conservative local text-language attribution |
| Speakers | optional anonymous recording-scoped diarization, word-level handoffs, generation-bound display labels, honest overlap/mixed presentation |
| Difficult audio | optional deterministic FFmpeg noise suppression with provenance/timeline checks |
| Model custody | explicit inventory, install/revalidation and immutable revision receipts plus project-owned exact revision/file-set/size/SHA-256 policy enforcement when a reviewed catalog is bundled |
| Transcript output | canonical JSON plus deterministic TXT, SRT, WebVTT publication views |
| Search | private BM25 lexical retrieval, optional semantic retrieval, hybrid reciprocal-rank fusion |
| Evidence navigation | canonical-hash verification, aligned highlights, bounded context, speaker presentation, source seek coordinates |
| Verified playback | exact-generation/source re-verification, opaque Tauri media sessions, bounded native range streaming, current/older evidence coordinates; multi-track sources currently fail closed for playback |
| Research workspace | authoritative SQLite notes/tags/collections, rebuildable DuckDB projection, desktop browse/create/edit/delete/filter/anchor maintenance |
| Research notebooks | merged #308 first slice: standalone text, immutable revisions, references captured from verified evidence notes, verification and plain-text export ([guide](docs/research-notebooks.md)); not released or fully qualified |
| Reviewed terminology | one local, revisioned workspace glossary with explicit aliases and scopes; no JSON required in the desktop editor (#324) |
| Corpus exploration | model-free term counts/dispersion, KWIC, explicit abbreviation candidates and literal glossary mentions (#324); adjacent logDice collocations and comparative keyness (#325), with exact verified evidence ([guide](docs/corpus-analysis.md)) |
| Portable project backup | offline CLI create/verify/fresh restore of authoritative research and canonical evidence; recordings opt-in (#323), glossary history preserved (#324) |
| Unified discovery | grouped transcript/note/tag/collection query without fabricated cross-type scores |
| Saved searches | durable typed query intent that re-resolves current evidence instead of freezing result snapshots |
| Safe lifecycle | typed plan-bound deletion scopes plus private execution-state retention, exposed through a native Storage workspace with plan review, source second guard, and resume-loss warnings |
| Incremental library | cheap refresh/reconciliation plus durable transcript and recording locations |
| Processing Center | readiness, machine/model state, preflight, explicit multi-track stream confirmation, supervised start/cancel, resume versus retry, job-state discard, diarization/enhancement/publication intent |
| Transcript tools | generation-bound transcript/provenance inspection, speaker naming/removal, overlap-aware transcript view, post-hoc TXT/SRT/VTT publication |
| Updates | fixed-endpoint manual signed-metadata checks, expiry/rollback/equivocation/channel/platform verification, exact size/SHA-256 staging, immediate pre-handoff re-verification, private native activation ticketing, macOS OS handoff, explicit offline/failure states, no background request in source builds without a production verifier |
| Desktop guidance | persistent screen/overview help plus contextual Evidence, Playback, Transcript, multi-track preflight, Storage, and Updates explanations without duplicating backend policy |
| Desktop presentation | Tauri + React Intake, Processing, Library, verified evidence reader/playback, Research, Storage, Updates, transcript tools, and eight semantic-token themes |
| Accessibility | keyboard/semantic-role tests, axe, non-hover contextual help, explicit light/dark browser schemes, and an eight-skin contrast matrix |
| Architecture hygiene | capability-blind transport, app-layer service composition, one typed saved-question surface, one Research evidence presentation contract; re-audited after the update-channel tranche |
| Packaging evidence | exact unsigned Windows NSIS/macOS DMG previews, managed frozen runtime, deterministic provenance/lifecycle evidence, and repository-owned reviewed packaged FFmpeg/FFprobe custody |
| Quality | Linux/macOS/Windows CI, strict typing, lint/format/security, complexity/dead-code, branch coverage, dependency audit, Playwright/axe, native Rust tests, package verification, targeted mutation qualification |

Model trust has two deliberately separate concepts. Provider/local custody proves what Scholion downloaded and currently observes. Project policy trust proves that the exact repository revision and complete file set match a catalog deliberately approved by the Scholion release. The policy machinery is implemented, and the reviewed first-release production faster-whisper catalog is qualified under #168; no guessed model entries are used. See **[Signed update and model trust channel](docs/security/update-model-trust.md)** and **[Production trust inputs](docs/security/production-trust-inputs.md)**.

Packaged Windows/macOS preview qualification now owns its FFmpeg/FFprobe dependency rather than trusting ambient host PATH. The managed media-tool inputs are reviewed, exact-byte identity is recorded in release evidence, and frozen Scholion resolves only the bundled `media-tools` directory. This removes a major package-reproducibility ambiguity without pretending the media parser is OS-sandboxed.

## From recording to useful evidence

![From recording to useful evidence diagram](./docs/diagrams/generated/recording-to-useful-evidence.svg)

[Diagram source (Mermaid)](./docs/diagrams/src/recording-to-useful-evidence.mmd)

Text fallback: source media is inspected and transcribed locally into canonical JSON; rebuildable search finds passages; canonical verification turns results back into evidence; durable human research attaches to that evidence; the first-slice notebook path captures exact note evidence into immutable revisions for publication; custody planning keeps destructive work explicit without yet covering notebook snapshots.

Search ranking is not source truth. A result points back to canonical transcript coordinates, and navigation verifies that generation before presenting precise evidence or accepting a durable note anchor.

## Desktop status

The Tauri + React desktop currently provides:

- native file/folder selection and remembered-location permissions;
- recording discovery without automatic processing side effects;
- a Processing Center for readiness, model state, job state, preflight, explicit embedded-audio-track confirmation, launch, cancel, resume/retry distinction, and private-state discard;
- Library search across transcripts, notes, tags, and collections;
- verified evidence context and source-relative cursor coordinates;
- generation/source-verified local audio/video playback from that evidence cursor without exposing source paths to React;
- Research note create/edit/delete, tag/collection navigation, saved-search lifecycle, typed retrieval controls, exact-generation evidence return, and explicit anchor review;
- a first-slice Research notebook panel (merged via PR #313; not released or fully qualified) for model-free writing, revision history, explicit evidence-note attachment, verification and plain-text publication;
- Research corpus analysis and glossary editing, explicit focus/reference selection, exact highlighted canonical evidence return; no analysis model or JSON glossary editing needed;
- transcript details/provenance, generation-safe speaker-name management, explicit speaker-overlap presentation, and post-hoc derived publication;
- a Storage workspace for backend-planned transcript custody changes, explicit source protection, and previewed old-processing cleanup;
- an Updates workspace with explicit Off / Never checked / Checking / Up to date / Trusted update available / Staging / Staged / Ready for installation handoff / Failure states;
- persistent **How this screen works** and **How Scholion works** guidance plus contextual Evidence/Playback/Transcript/multi-track/Storage/Updates explanations;
- eight accessible presentation skins through one compact theme picker; and
- persisted presentation preference without mixing theme state into evidence or research.

The browser/webview does **not** receive canonical/source filesystem paths for evidence navigation, transcript tools, playback, or lifecycle plans. It also does not choose update URLs, headers, artifacts, installer commands, or trust keys. Rust owns native desktop capability and opened media sessions; Python owns application/evidence/custody/media-selection/update policy; React owns presentation and explicit user intent.

When a file contains several embedded audio streams, Python reports that explicit confirmation is required. The desktop shows bounded source-declared title/language/default metadata when available, accepts the user's stream choice, and sends only that exact index back to Python for a fresh preflight. Start remains disabled until the backend returns a plan bound to that stream. Canonical provenance records the exact stream index and resume restores it. See **[Audio tracks](docs/audio-tracks.md)**.

Transcript tools are generation-bound. A long-lived UI cannot silently rename a speaker in a newer transcript generation: every inspect/mutation/publication request carries the exact canonical SHA-256 the user opened, and Python rejects stale identity. See **[Transcript and speaker tools](docs/transcript-tools.md)**.

Playback follows the same evidence discipline. Python re-verifies the exact canonical generation, original source bytes, bounded coordinate, and audio-stream identity; Rust then turns the approved source into an opaque local media session. Multi-track transcription is supported, but multi-track playback currently fails closed because the system WebView cannot yet prove it rendered the same embedded stream that produced the transcript. See **[Verified native playback](docs/native-playback.md)**.

Storage follows the same authority split. React requests a plan and renders the backend's effective scopes/actions; a separate fixed Tauri command can invoke only the custody bridge; Python recalculates the plan at execution and refuses stale confirmation tokens. Source and canonical paths are stripped before the response reaches React. See **[Storage and lifecycle controls](docs/storage-lifecycle.md)**.

Updates follow a similarly narrow boundary. React can request status, check, stage, a no-parameter pre-installation re-verification, and one zero-argument native handoff. The update endpoint, staged path, platform artifact, installer command, and installer arguments remain application/native policy. Source/development builds without production verification material report **Update checking is off** and make no request. A manual check is network activity, not behavioral telemetry: GitHub/CDN can observe ordinary connection metadata such as IP address/time, but Scholion sends no installation ID, corpus/research content, hardware/model inventory, or product-behavior data. A staged artifact is re-verified immediately before native handoff and is never called installed merely because handoff started. macOS can hand off only the exact verified DMG after applying and verifying the standard quarantine marker through the fixed native boundary; Windows remains fail-closed until its required publisher trust can be verified.

In-app guidance is deliberately re-openable and non-hover-only where popovers are used. It explains contracts where users encounter them but carries no filesystem/database/process authority and does not recreate application policy in React. See **[In-app guidance](docs/in-app-guidance.md)**.

Scholion does not yet have a production release. Source builds remain the supported user path. The repository can construct and qualify exact unsigned Windows NSIS/macOS DMG candidates with managed runtime, deterministic provenance/lifecycle evidence, and repository-owned packaged FFmpeg/FFprobe. A maintainer may publish those exact qualified bytes as a GitHub **pre-production release candidate** for publication-path testing or future external integration, but such a prerelease remains explicitly non-production: Windows publisher signing, representative-device evidence, trusted native update activation, and final release publication gates are still outstanding.

## Themes and accessibility

Scholion ships **Archive, Midnight, Paper, Moss, Plum, Ember, Pride, and Monochrome**. They are not eight independent CSS systems. Every skin supplies the same semantic roles for background, surfaces, text, borders, accent/on-accent, controls, focus, errors, and selection.

Pride adds a decorative rainbow edge while leaving status meaning in text/structure. Monochrome is intentionally grayscale rather than another tinted dark theme. Every registered skin declares its native browser `color-scheme` and automatically enters the same Playwright WCAG-oriented contrast matrix and axe qualification.

Read **[Desktop themes and accessibility](docs/development/desktop-accessibility.md)** for the contract.

## Install the current source build

The supported development/source path uses Python 3.12 and Scholion's repository-local bootstrap. A system-wide `uv` installation is not required:

```bash
git clone https://github.com/raccoon-compile/Scholion.git
cd Scholion
python3.12 scripts/bootstrap_python.py
source .venv/bin/activate
scholion init
scholion doctor
```

On Windows, use `py -3.12 scripts\bootstrap_python.py`; activation is optional if you invoke `.venv\Scripts\python.exe` explicitly. See **[Project-local developer toolchain](docs/development/project-local-toolchain.md)** for the complete cross-platform contract and **[Desktop development prerequisites](docs/development/desktop-development.md)** for the native desktop.

## Plan, transcribe, and resume from the CLI

```bash
scholion models recommend
scholion models install small
scholion transcribe interview.m4a --dry-run
scholion transcribe interview.m4a
```

For a source with several embedded audio tracks, bind the exact FFmpeg stream index:

```bash
scholion transcribe meeting.mkv --audio-stream 3 --dry-run
scholion transcribe meeting.mkv --audio-stream 3
```

Add derived publication formats when useful:

```bash
scholion transcribe interview.m4a --export txt --export srt --export vtt
```

Resume a validated interrupted job:

```bash
scholion transcribe interview.m4a --resume JOB_ID
```

Model acquisition is explicit and network-bearing. Resume rechecks source identity and current resource admission rather than silently changing the execution contract, including its selected audio stream.

## Search, annotate, and name speakers

```bash
scholion library rebuild
scholion library search "housing insecurity"
scholion library find "housing insecurity" --context-segments 1
scholion library speakers list JOB_ID
scholion library speakers name JOB_ID speaker-02 "Dr. Chen"
scholion library speakers transcript JOB_ID
```

Speaker names are durable user-authored state. `speaker-02` remains anonymous machine-produced evidence; the human label is separate and generation-bound.

Research metadata can constrain retrieval, and saved searches persist the question rather than today's result snapshot. See **[Research search](docs/research-search.md)**, **[Research notes](docs/research-notes.md)**, and **[Research notebooks](docs/research-notebooks.md)**. The notebook extension owns freeform text independently of evidence notes; it does not yet add notebook text to the search projection.

## Explore a corpus before interpreting it

Open **Research → Corpus analysis and glossary** to choose indexed transcripts, optional language, and a method. Compare recurring terms, read a concordance, inspect observed abbreviations, review literal glossary mentions, examine adjacent collocations or compare two disjoint sets of transcripts. Each result supplies representative evidence, not an inferred meaning or an automatic research conclusion. Save human observations through the existing research workflow.

See [Local corpus analysis](docs/corpus-analysis.md) for the desktop and CLI paths, formulas, multilingual limits, reproducibility and resource ceilings. Search ranking remains BM25/semantic/hybrid; analysis does not require a new extension or model.

## Delete exactly what you mean

Deletion remains dry-run first from the CLI:

```bash
scholion library delete JOB_ID --scope library-view
```

The plan prints actions and a confirmation token. Nothing changes until the same request is repeated with that token. `canonical-transcript` does **not** imply `research-notes`, `saved-searches`, or `source-recording`.

The native desktop exposes the same contract under **Storage**: select explicit scopes, preview the backend-calculated plan, review any scope expansion/preservation consequences, then apply that exact plan. Source recording removal requires an additional acknowledgment and provenance check.

Age-based retention is narrower:

```bash
scholion library retention --execution-days 30
```

The Storage workspace can preview the same private-state cleanup and marks interrupted/failed candidates whose resume capability would be lost. Retention preserves canonical transcripts, human research, source media, and lightweight lifecycle manifests.

Portable project backup and fresh-workspace restore are available through the CLI. See **[Portable project backups](docs/portable-projects.md)** for verification, opt-in recordings and recovery limits.

Read **[Storage and lifecycle controls](docs/storage-lifecycle.md)** and **[Safe deletion and retention](docs/architecture/safe-deletion-retention.md)** for the exact contract.

## What belongs to you?

| Artifact | Role | Rebuildable? |
|---|---|---|
| Original recording | source evidence | **No** |
| Canonical transcript JSON | authoritative transcript evidence | **No** |
| Speaker display labels | user-authored knowledge | **No** |
| Notes, tags, collections, evidence anchors | user-authored knowledge | **No** |
| Saved searches | user-authored query intent | **No** |
| Notebook revisions and captured references | user-authored knowledge and historical evidence snapshots | **No** |
| Reviewed glossary revisions | user-authored definitions, literal aliases and scopes | **No** |
| Corpus observations and exported analysis JSON | derived observations; private even when rebuildable | Yes, with exact inputs/settings |
| Portable backup archive | deliberately retained copy of authority; may include recordings | Not a cache |
| Remembered locations | durable machine-local app preference | **No** |
| Theme preference | presentation preference | Yes / non-evidence |
| TXT/SRT/WebVTT | publication views | Yes |
| Normalized/enhanced working audio | private processing material | Yes |
| Lexical/semantic/research query projections | private derived state | Yes |

A database is allowed to make evidence useful. It is not allowed to become the only place unique evidence or human research exists.

## For maintainers

Start with **[docs/architecture/README.md](docs/architecture/README.md)**, **[Architecture and redundancy audit](docs/architecture/redundancy-audit.md)**, **[Processing Center](docs/architecture/processing-center.md)**, **[Audio tracks](docs/audio-tracks.md)**, **[Local model management](docs/architecture/model-management.md)**, **[Signed update and model trust channel](docs/security/update-model-trust.md)**, **[Production trust inputs](docs/security/production-trust-inputs.md)**, **[Transcript and speaker tools](docs/transcript-tools.md)**, **[Verified native playback](docs/native-playback.md)**, **[Storage and lifecycle controls](docs/storage-lifecycle.md)**, **[In-app guidance](docs/in-app-guidance.md)**, **[Safe deletion and retention](docs/architecture/safe-deletion-retention.md)**, and **[frontend/SECURITY.md](frontend/SECURITY.md)**.

Normal qualification includes Ruff, strict mypy, Vulture, Radon, branch coverage, dependency audit, package verification, TypeScript/build/audit gates, native Cargo compilation/tests, Playwright/axe, the eight-theme contrast matrix, targeted Poodle mutation workflows, and Linux/macOS/Windows CI. See **[Frontend testing strategy](docs/development/frontend-testing.md)** for frontend/backend test ownership.

## Where the project goes next

Research/search, Processing, explicit embedded-track transcription, desktop comprehension/themes, transcript/speaker tools, verified native playback, contextual guidance, desktop lifecycle/retention controls, architecture consolidation, product identity, application-side update/model-trust mechanics, package lifecycle/provenance, managed packaged FFmpeg/FFprobe custody, strict native Ed25519 verification, deterministic production trust-input custody, and production-shaped real-trust qualification are complete MVP foundations.

Product development and production distribution now proceed on independent tracks. The remaining first-release gates are intentionally narrow (#114 device work can proceed in parallel):

1. **Platform distribution trust (#173):** sign and verify the Windows package, and qualify/document the macOS open-source distribution path with project-signed exact-byte evidence and an explicit non-notarized disclosure;
2. **Native update activation (#174):** execute only an already project-verified staged candidate while enforcing the applicable platform trust policy and keeping staging distinct from installation until this boundary is qualified;
3. **Representative release qualification (#114):** prove real packaged CPU-only/accelerator/Apple/Windows behavior, offline/update/repair/lifecycle cases, accessibility/device behavior, and the remaining native task-transport evidence; and
4. **MVP release (#175):** publish the final candidate with checksums, deterministic provenance, SBOM material, signatures, and qualification evidence bound to the same bytes.

#168 is complete: #177 established the externally safeguarded production release key/public catalog, #178 established the reviewed immutable faster-whisper policy, PR #207 proved those exact public inputs inside installed/mounted Windows/macOS candidates and bound them into provenance, and PR #209 proves a real externally produced `release-2026-a` signature through the packaged native verifier, tamper rejection, and trusted staging without giving CI the private key.

Official Linux binary packaging remains blocked by #135 for representative native qualification after the completed GTK3/GLib dependency remediation (#293). Windows/macOS distribution remains separately qualified.

Scholion is intended to remain free and local-first, especially for students and independent researchers without institutional software or expensive hardware. The **active product track** prioritizes easier source setup and model-free research, portable backup/restore, notebooks/journals, evidence citations, codebooks and claim/evidence relationships, comparisons, resource-adaptive corpus intelligence (model-free linguistic/statistical analysis and optional local models), evidence packets, writing and open interoperability. Built-in export/import adapters and data-only template packs precede any executable plugin design; no plugin or paid service is required for core workflows. The notebook first slice is integrated but not released or fully qualified. Portable CLI backup and model-free corpus exploration with desktop-reviewed glossaries and statistical comparisons are implemented on the unreleased feature stack; broader workflows, deeper methods and adaptive scheduling are not delivered. None adds #175 gates. See the [research, accessibility and interoperability roadmap](docs/post-mvp-roadmap.md).

See **[ROADMAP.md](ROADMAP.md)** for the capability audit and sequencing.