# Scholion roadmap 🗺️✨

Scholion is a **private, local-first workspace for recorded evidence**. Its job is not merely to transcribe audio. It turns local recordings into reproducible canonical transcript evidence, keeps provenance and user-authored research durable, makes private corpora searchable, and lets every useful result navigate back to exact verified evidence.

Modern Scholion restarted on August 2, 2026. The MVP product foundation is now substantially built: import, local processing, explicit embedded-audio-track choice, canonical evidence, lexical/semantic/hybrid retrieval, verified navigation, durable notes/tags/collections/saved searches, transcript and speaker tools, native source playback, lifecycle/retention controls, contextual guidance, accessibility themes, and signed update/model-trust mechanics all exist in repository code.

Issue #145 is complete. PR #164 established the Windows/macOS packaging foundation, PR #166 completed deterministic release provenance plus evidence-safe package lifecycle qualification, PR #167 completed repository-owned packaged FFmpeg/FFprobe custody, PR #170 exact-pinned and wired strict native Ed25519 update verification, PR #172 added deterministic production trust-input custody, PR #180 added public-key catalog/ceremony support, PR #183 restored optional Community-1 diarization on the patched Lightning 2.6.6+ boundary, PR #207 qualified the real reviewed public key/model policy inside installed/mounted Windows/macOS candidates, and PR #209 qualifies an externally produced `release-2026-a` signature through the packaged native verifier and trusted staging path. Scholion now has a locked/audited managed frozen runtime, reviewed-master native icon generation, exact unsigned Windows NSIS and macOS DMG preview packages, real packaged-runtime acceptance, deterministic package evidence, evidence-preserving Windows uninstall/reinstall qualification, self-contained reviewed media-tool custody, a fail-closed native verification path using the real production public key, production model-policy enforcement, and a real-model-qualified local anonymous diarization path. The active release tranche is now **platform distribution trust (#173)**. Native update activation and representative-device qualification follow.


## Two independent development tracks (December 2026)

This documentation describes the unreleased source-build stack (#323 → #324 → #325), not the current main branch or a production release. See the [integration record](docs/development/feature-integration-2026-12-26.md) for the exact PR heads and qualification results.

Scholion's intent is a free, accessible, local-first research workbench, including for students and independent researchers without institutional software or high-end hardware. The existing evidence-first foundation remains intact. The product expands through notebooks, citations, qualitative analysis, resource-adaptive corpus intelligence, evidence-linked writing, research portability, and interoperability with established specialist tools.

- **Release track:** qualify and publish a safe, explicitly scoped desktop candidate when funding and representative-device evidence permit. Existing #173, #174, #114, #175 and separate Linux #135 gates remain unchanged; #168 is complete. No readiness inference from new features.
- **Active product track:** build the [research, accessibility and interoperability roadmap](docs/post-mvp-roadmap.md) now, without requiring production signing or publication first. Prioritize low-friction source setup, model-free research, portable backup/restore, notebooks and citations; then qualitative codes/claims, comparisons, [resource-adaptive corpus intelligence](docs/architecture/adaptive-corpus-intelligence.md), publication and open exchange. Integrate through built-in adapters and declarative packs first. Executable third-party plugins require a separate isolation/security decision and qualification.

**Next flagship product milestone:** [Living Research Dossiers / Research Workbench](docs/architecture/research-dossiers.md) (#312), with the notebook and persistent evidence-reference slice (#308) as the first implementation target, coordinated with portability (#307).

Neither track blocks ordinary work on the other. A release candidate must have an explicit scope and complete exact-byte qualification; later product capabilities do not become new #175 prerequisites or inherit prior qualification. Source builds remain the supported user path until distribution is qualified. The product roadmap's historical filename is retained for links, not as a scheduling constraint.

![Independent release and active research development tracks diagram](./docs/diagrams/generated/active-development-tracks.svg)

[Diagram source (Mermaid)](./docs/diagrams/src/active-development-tracks.mmd)

Text fallback: release qualification and active product development branch from the same local-first foundation. #173 and #174 precede #114 and a scoped #175 release; Linux #135 remains separate. Source setup, portability and the #308 notebook reference slice progress independently of production distribution. The notebook slice was integrated into main by [PR #313](https://github.com/raccoon-compile/Scholion/pull/313), but is not a released or fully qualified capability; formal citations, investigations, resource-adaptive corpus intelligence, open exchange and integrated dossiers are planned. No product milestone waives security, portability, or release gates.

![Scholion roadmap 🗺️✨ diagram](./docs/diagrams/generated/scholion-roadmap.svg)

[Diagram source (Mermaid)](./docs/diagrams/src/scholion-roadmap.mmd)

This is the historical release-foundation milestone map, not the sequencing of current feature work.

Text fallback: Scholion already spans local media, reliable transcription, canonical evidence, private retrieval, verified navigation, durable research, native desktop workflows, lifecycle/playback, real-model-qualified anonymous diarization, signed update/model-trust mechanics, hosted cross-platform real-media acceptance, completed pre-packaging readiness, exact Windows/macOS preview-package qualification, deterministic release provenance, evidence-safe Windows package lifecycle, repository-owned packaged FFmpeg/FFprobe, strict native Ed25519 verification, deterministic production trust-input custody, production model-policy qualification, and real production-key signed update verification/staging. The remaining release work is Windows signing plus macOS open-source trust qualification, completion of native update activation/recovery behavior, and representative physical-device qualification. Official Linux binary distribution remains separately blocked by issue #135.

# MVP foundation now

“Implemented” means the application authority exists in code and is protected by automated tests. It does not mean a production installer, production signing key, reviewed model catalog, or representative-device release evidence already exists.

## Local processing and model custody

Scholion inspects effective CPU/memory and accelerator topology before admitting a local strategy. FFprobe owns bounded media inspection; `AudioStreamSelector` owns deterministic exact-stream selection; FFmpeg owns canonical normalization and optional deterministic enhancement. Managed model installation is explicit, records the immutable provider revision actually installed, and locally revalidates repository/revision/layout expectations before transcription.

Project-owned model policy trust is now implemented. When a reviewed `model-trust.json` is bundled, `ModelManager` pins the exact approved upstream revision, verifies the complete file set/size/SHA-256 before registration and admission, records policy evidence separately from provider-local validation, and re-verifies current trust later. Legacy locally valid models remain visible/removable but cannot authorize new transcription under enforcement until a trusted reinstall succeeds.

The reviewed first-release faster-whisper policy lives at `packaging/release-trust/model-trust.json`. `tiny`, `small`, and `medium` are pinned to human-reviewed immutable Systran revisions with complete file-set/size/SHA-256 evidence. #178 qualified the managed install/revalidation path, offline inference, and legacy installed-but-untrusted fail-closed migration behavior. #168 then qualified those exact public inputs inside production-shaped Windows/macOS candidates and bound their identities into deterministic provenance.

Packaged Windows/macOS preview runtimes now own their FFmpeg/FFprobe dependency instead of inheriting ambient host PATH. PR #167 pins reviewed platform inputs, validates exact bytes, binds media-tool identity into release evidence, and makes frozen Scholion resolve only its bundled `media-tools` directory. Source/development mode may still use PATH for ordinary developer ergonomics. These custody controls are strong provenance and dependency-boundary controls, not an OS parser sandbox.

The Processing Center presents readiness, model state, preflight, supervised start/cancel, durable job status, checkpoint resume, fresh retry, private execution-state discard, bounded public task failures, in-place model task activity, speaker-labeling capability gating, and optional automatic/exact/range speaker-count guidance when diarization is enabled. Python remains authoritative for planning, admission, model custody, stream-selection validation, resume compatibility, diarization constraints, and transcript correctness. Tauri owns allowlisted long-running child-process lifetime. React submits intent and presents state.

PR #183 completed the previously separate real-model qualification boundary for optional diarization. The locked Lightning 2.6.6 + pyannote 4.0.7 graph clean-installs, the pinned two-speaker fixture includes overlapping speech, authenticated Community-1 inference matches ground truth, and a second inference succeeds from the local cache with model download disabled. This is bounded acceptance evidence, not a claim that arbitrary many-speaker or heavily overlapping recordings need no human correction.

See **[Audio tracks](docs/audio-tracks.md)**, **[Processing Center](docs/architecture/processing-center.md)**, **[Anonymous speaker diarization](docs/architecture/diarization.md)**, **[Local model management](docs/architecture/model-management.md)**, **[Signed update and model trust channel](docs/security/update-model-trust.md)**, and **[Production trust inputs](docs/security/production-trust-inputs.md)**.

## Canonical evidence and research

Canonical JSON is authoritative transcript evidence. It retains source/execution provenance, source-relative segment and word timing, language evidence, optional anonymous speaker evidence, and enhancement provenance. TXT, SRT, and WebVTT are deterministic publications, not transcript authority.

Authoritative SQLite owns evidence notes, tags, collections, anchor history, and saved-search intent. DuckDB retrieval/research state is rebuildable. Search ranking never becomes source truth: evidence navigation verifies the canonical generation before presenting precise context, playback coordinates, or accepting a durable research anchor.

The first-release Research circuit is coherent: find evidence → verify → annotate → organize → save/replay a question → return to exact evidence → deliberately maintain an anchor when necessary.

## Transcript tools, playback, lifecycle, and locations

Transcript tools are generation-bound. Library results can inspect provenance, selected stream identity, speaker presentation, human display names, and deterministic transcript publications without giving React canonical/source paths.

Verified playback uses the same evidence discipline. Python re-verifies canonical generation, source identity, source bytes, coordinate bounds, and audio-stream identity. Rust owns the opened file handle and opaque media-session lifetime. Multi-track transcription is supported; multi-track playback fails closed until the native layer can prove the rendered stream matches canonical provenance.

Deletion is preview-first and plan-bound. Source-recording deletion requires its own scope, second UI guard, and provenance verification. Retention is intentionally narrower and never ages away canonical transcripts, source media, published transcripts, human research, or lightweight lifecycle manifests.

Remembered recording/transcript locations are durable permissions. Discovery itself does not hash, probe, copy, or transcribe candidate media. Automatic processing remains a separate explicit policy.

## Desktop presentation and accessibility

The desktop architecture remains:

```text
Scholion Desktop
├── React + TypeScript + Vite     presentation
├── Tauri / Rust                  narrow native capability host
└── Python Scholion               application and evidence rules
```

The shell has eight skins: **Archive, Midnight, Paper, Moss, Plum, Ember, Pride, and Monochrome**. They share one semantic token contract for surfaces, text, controls, focus, errors, selection, and accent foregrounds. Theme preference is local presentation state and never evidence/research state.

The desktop now also has an explicit **Updates** workspace. Manual checks use one fixed GitHub-hosted metadata location, expose honest network/privacy copy, and remain completely off in source/development builds that lack a production verification key.

# Capability → desktop audit

| Capability | Authority | Desktop status | Remaining MVP/release work |
|---|---|---|---|
| Machine/resource policy | Python runner/admission | implemented | representative-device calibration |
| Model custody | managed revision + reviewed project policy verification | implemented + production policy reviewed and #168 qualified | representative-device qualification and deliberate future catalog changes |
| Import/locations | durable permissions/discovery | implemented | optional settings polish |
| Processing | plan, execute, checkpoint, resume/retry | implemented | representative native task qualification under #114 |
| Embedded audio tracks | Python probe/selector/planner + FFmpeg exact map | implemented | future proven multi-track playback; separate-file sync remains out of scope |
| Canonical JSON | authoritative evidence | implemented consumer views | package/qualification only |
| Speaker diarization + labels | anonymous model evidence + generation-bound human state | real Community-1 acceptance qualified; desktop Auto/Exact/Range count guidance; human display labels implemented | representative-device calibration; human correction remains expected on difficult recordings |
| Provenance/details | canonical verified inspection | implemented | richer troubleshooting optional |
| TXT/SRT/WebVTT | deterministic publication | implemented | optional export organization |
| Lexical/semantic/hybrid search | private retrieval | implemented | current source dependency path is adequate for MVP; packaged semantic custody is a separate productization tranche |
| Verified evidence navigation | exact generation + timing/seek | implemented | representative-device playback qualification |
| Notes/tags/collections | SQLite authority | implemented | optional organization polish; freeform notebooks use a separate research-document primitive |
| Freeform research notebooks | separate versioned SQLite authority and exact-generation evidence references | first slice merged via PR #313; not released | text/revision/reference verification and plain-text export; remaining qualification and custody integration; #307 CLI portability on feature stack |
| Saved searches | durable typed intent | implemented | optional organization polish |
| Safe deletion/retention | typed plan-bound Python custody | implemented | representative-device/path qualification |
| Native source playback | Python authorization + Rust session | implemented | decoder/device qualification |
| Themes/accessibility | semantic palette + browser/native controls | 8 skins qualified | representative OS/forced-colors checks |
| Architecture/redundancy | capability-blind transport + app-layer composition + one Research contract | re-audited after #144 | no known duplicate authority remains in current milestone |
| Frontend tests | strict TS/build + Playwright/axe | primary surfaces including Updates covered | grow with features, avoid duplicated backend policy |
| Update trust | exact-byte signed manifest + strict native Ed25519 verifier + deterministic public-input custody + fixed endpoint + rollback/expiry/equivocation + staging + pre-handoff verification + bounded native handoff | implemented mechanics | macOS handoff implemented; Windows activation remains gated on #173 publisher trust; #174 recovery/device qualification remains |
| Packaging | managed frozen runtime + Tauri + repository-owned FFmpeg/FFprobe + deterministic trust-input overlay | Windows/macOS unsigned preview foundation, lifecycle/provenance, media custody, native verifier, and trust-input custody complete through #172/#180 | platform trust qualification, native activation, final release evidence; Linux public package blocked by #135 |
| Backup/restore | verified versioned ZIP + consistent SQLite snapshot + exact canonical bytes | CLI create/verify/fresh restore on #323; native UI not implemented | #307 native workflow and qualification; not an additional #175 release gate |
| Reviewed glossary | revisioned SQLite authority, exact literal aliases and scopes | desktop create/edit/remove on #324 | named glossaries, import/export, evidence-linked acceptance and broader custody review |
| Corpus exploration | model-free bounded canonical analysis | desktop and CLI on #324/#325; logDice, G² and rate contrast | broader corpus scopes, adaptive scheduling, further linguistic qualification; independent of #175 |
| Representative hardware | platform CI + policy contracts | partial | real devices; #114 owns current task-transport evidence |

# MVP critical path

## 1. Core product workflows complete

Research/search, Processing, explicit embedded-track transcription, transcript/speaker tools, real-model-qualified optional Community-1 diarization, verified playback, lifecycle/retention, contextual guidance, themes/accessibility, architecture consolidation, and product identity are complete implementation foundations. Difficult recordings may still require human speaker correction; that is a product-quality boundary, not missing diarization plumbing.

## 2. Signed update and model-trust mechanics complete

Merged PR #144 completed the application-side trust mechanics:

- fixed-endpoint manual **Check for updates**;
- no background update request in source builds without production verification material;
- exact-byte signed manifest verification seam;
- publication/expiry checks;
- monotonic sequence rollback protection;
- same-sequence equivocation rejection;
- stable-channel and platform enforcement;
- private local trust state without an installation ID;
- streamed artifact staging with exact signed byte count and SHA-256;
- explicit Off / Never checked / Checking / Up to date / Trusted update available / Staging / Staged / Ready for installation handoff / Failure UI states;
- project-owned model-trust catalog/enforcement mechanics; and
- deterministic release/model metadata generation tooling.

PR #170 then completed the native verifier plumbing with exact-pinned `ed25519-dalek` 3.0.0, strict verification, a fixed bounded native verification protocol, and packaged-only verifier activation. PR #172 added deterministic public trust-input custody and package overlay/verification, and PR #180 added public-key catalog construction plus the external ceremony runbook. None of those changes put a private signing key in the repository or substitute synthetic material for the real #177 ceremony.

A staged update is deliberately **not** called installed. Pre-handoff readiness re-verifies the cached signed metadata and exact staged bytes. A private Rust-owned handoff now applies/verifies macOS quarantine metadata and opens only the exact verified DMG; Windows activation remains fail-closed until its publisher trust can be verified.

## 3. Pre-packaging release readiness complete (#145)

Issue #145 closed the narrow cleanup that needed to be frozen before installer/update compatibility became real:

- complete the post-#144 redundancy re-audit;
- keep application-service construction out of desktop adapters;
- centralize capability-blind supply-chain helpers where authority is genuinely identical;
- freeze the production verifier/key-rotation decision without committing private signing material;
- define the human review procedure for real faster-whisper trust entries;
- reject invalid signing inputs before offline signing;
- truth-sync roadmap/README/security/release documentation and trackers; and
- replace the placeholder native icon with the final Scholion product mark/master asset.

That frozen verifier decision has now been implemented rather than merely specified: PR #170 exact-pinned and wired reviewed `ed25519-dalek` 3.0.0 at the native boundary and audited the resulting lockfile, PR #172 supplied deterministic package custody for approved public trust inputs, and PR #180 supplied the public-key catalog/ceremony tooling. The private signer remains external by design.

## 4. Windows/macOS package foundation, lifecycle, native-media custody, and trust-input plumbing complete

PR #164 completed the first packaging-foundation tranche:

- locked/audited managed Python runtime construction with exact PyInstaller custody;
- closed packaged runtime selection at the Tauri boundary;
- reviewed Scholion master → native icon generation;
- unsigned Windows NSIS and macOS DMG construction;
- real JFK transcription through the frozen runtime before bundling;
- exact NSIS install / exact DMG mount followed by packaged-runtime re-qualification; and
- SHA-256 artifact identity plus explicit `release_ready: false` qualification evidence.

Issue #165 / PR #166 then completed the lifecycle/evidence tranche:

- deterministic provenance bound to exact qualified package bytes, checksums, commit, lockfiles/config/master icon, and bounded build-tool identity;
- Windows install → real retained Scholion evidence/state → uninstall → preservation check → reinstall the same installer → second acceptance → final uninstall; and
- an honest macOS DMG mount/runtime/unmount qualification boundary without pretending a DMG has Windows-style installer lifecycle semantics.

PR #167 completed the managed-media custody tranche:

- reviewed, versioned FFmpeg/FFprobe inputs for supported packaged Windows/macOS candidates;
- deterministic preparation/identity evidence bound into release qualification and provenance;
- one media-tool resolver with a hard frozen-runtime boundary;
- no packaged fallback to ambient host PATH;
- probing, decode, enhancement, and health checks routed through the same authority;
- exact bundled media-tool identity checked during packaged real-media acceptance; and
- post-PyInstaller overlay on macOS so PyInstaller cannot silently rewrite the reviewed Mach-O media-tool bytes before custody verification.

PR #170/#172/#180 subsequently completed native update verification, deterministic public trust-input custody, and repository-side public-key ceremony support. These are repository/artifact mechanics, not the real production private signer, real model review, OS signatures, or representative-device evidence. `release_ready` remains false.

## 5. Real production trust inputs and production-shaped qualification complete (#168)

The production-trust tranche is complete. #177 established the production release key/public catalog, #178 established the reviewed faster-whisper policy, PR #207 proved those inputs inside installed/mounted Windows/macOS candidates, and PR #209 qualified the externally produced production signature through the packaged verifier and trusted staging path.

The active release tranche is now #173 Windows signing plus macOS open-source trust qualification.

This tranche must not invent a private signing key, guess model hashes, or promote whichever development model cache happens to exist. The generator measures bytes; human review confers policy trust.

PR #183 and the speaker-count desktop polish do not change this release sequence. Diarization is a completed product capability with remaining representative-device calibration; the active release blockers are platform trust, activation and representative-device qualification.

With #168 complete, the remaining release gates are dependency-bound (representative-device work under #114 may proceed in parallel with #173/#174):

1. #173 Windows code signing and macOS non-Apple-notarized open-source distribution trust qualification of the production-shaped package bytes;
2. #174 platform-safe native update activation that executes only an already project-trusted candidate after the applicable platform trust policy is satisfied;
3. #114 representative package/device qualification, including CPU-only/accelerator/Apple/Windows task transport and offline/repair/update behavior; and
4. #175 final production release checksums/provenance/SBOM/signature publication bound to the same qualified bytes.

Packaging must not silently move/delete user evidence. Uninstall should remove application/runtime/cache state only according to explicit rules while preserving original recordings, canonical transcript evidence, and authoritative research unless the user separately requests destruction.

Public **Linux** binary packaging remains blocked by issue #135 pending representative native Wayland/X11 and candidate qualification. The stable GTK3/GLib dependency remediation and unexempted audit have passed (#293); #259 is closed. GTK4/WebKitGTK 6 remains separate upstream migration work. Windows/macOS packaging should proceed independently. Do not force unsupported GTK/GLib overrides or maintain a Scholion-specific Tauri fork merely to make the advisory disappear.

## 6. Representative release qualification

Hosted Release Qualification now proves the frozen runtime and exact unsigned Windows/macOS preview package can process pinned real JFK media. PR #164 established that artifact boundary, PR #166 added stronger Windows lifecycle/evidence custody and deterministic provenance, and PR #167 removed ambient packaged FFmpeg/FFprobe dependency by proving the bundled reviewed media-tool bytes. PR #170/#172 established native verification/custody mechanics, and PRs #207/#209 completed real production trust qualification. Windows publisher signing and explicit non-Apple-notarized macOS distribution qualification remain active release gates. This remains artifact-level CI evidence, not representative-device evidence. Continue by qualifying what users will actually run:

- Windows 8 GB CPU-only;
- ordinary 16 GB systems;
- Apple Silicon;
- accelerator-capable NVIDIA hardware;
- larger 32/64 GB systems;
- Unicode/long paths and external disks;
- low-disk and interrupted operations;
- offline update/model/transcription behavior;
- upgrades/reinstall;
- scaling/native controls/media codecs;
- keyboard/forced-colors/accessibility behavior; and
- applicable platform trust/disclosure plus release-metadata byte identity.

Issue #114 specifically remains qualification-only until real CPU-only and accelerator-capable React → Tauri → Rust → Python task-transport evidence is recorded. Browser mocks and hosted CI are not a substitute for that evidence.

# Security hardening boundary

Current FFmpeg/FFprobe controls include repository-owned packaged custody, no-shell invocation, file-only media protocols, explicit timeouts, bounded metadata, source mutation checks, and private planned output. These materially reduce risk but are **not an OS sandbox**.

OS-level parser capability reduction remains worthwhile before describing Scholion as highly hardened against malicious media. It is not being converted into an endless blocker for source builds or an early packaged preview. Keychain/application-layer encryption likewise remains threat-model-driven and must not precede recovery/portability design merely because secure-sounding software often has encryption.

# Active product roadmap

The [research, accessibility and interoperability roadmap](docs/post-mvp-roadmap.md) is the detailed development plan. It replaces the former after-MVP-only scheduling rule and does not add gates to #175.

| Priority | Product slices |
|---|---|
| P0 | Guided source setup/repair; model-free research/import; verifiable portable projects and backup/restore; freeform notebooks/journals; evidence citations and quotation review; built-in standards-based adapters |
| P1 | Hierarchical codes/codebooks; model-free acronym, term, concordance and corpus-comparison analysis with adaptive resource policy; participant/case metadata; claim/evidence ledger; comparison and snapshots, chronology; disclosure controls; REFI-QDA and local interoperability; declarative extension packs |
| P2 | Optional local entity/relationship suggestions, semantic clustering and other qualified advanced analysis; evidence-linked writing/script boards, evidence packets, multilingual layers, media handoff; constrained extension SDK if justified by tested adapters; separately gated executable plugins only after isolation design/qualification |
| P3 | Live provisional research capture and other resource/native integration work |

The #324/#325 corpus analyzer reuses verified evidence locators and lexical boundaries without replacing BM25/hybrid retrieval. Its deterministic fixed-ceiling methods need no model. Adaptive job scheduling, aggregate contention control and optional deeper methods remain future work; #315 is a separate coordinator candidate, not integrated into the corpus analyzer. See [adaptive corpus intelligence](docs/architecture/adaptive-corpus-intelligence.md).

Packaged semantic model custody and exact multi-track playback remain separate technical productization boundaries. Backup/restore is P0 for durable human-owned research; the offline CLI first slice is implemented on #323 and preserves glossary history in #324. Native backup/restore UI and broader qualification remain open. It is not an additional first-release prerequisite. The integrated first notebook slice has its own versioned SQLite authority and optional explicit evidence references; the existing ResearchNote anchor remains mandatory and must not be made nullable. See [notebook architecture](docs/architecture/research-notebooks.md) and [user workflow](docs/research-notebooks.md). #308 is not complete until its outstanding acceptance criteria are reviewed.

# Sequencing and release gates

**Distribution:** #168 complete. #173 platform trust and #174 platform-safe activation may progress alongside #114 representative-device qualification, with #174 production activation fail-closed until applicable trust is satisfied. #175 publication requires all three and exact approved bytes. #135 Linux qualification is independent.

**Product:** proceed with the active roadmap in dependency order. Source setup, portability and notebook/citation foundations can progress without distribution funding; prove contracts through reviewed PRs, migrate durable authority safely, then qualify a scoped release candidate once possible. Feature work, unsigned previews and hosted CI do not substitute for production signatures, disclosed platform policy, real-device evidence or safe update activation. Do not reopen completed tranches or claim speculative features are implemented.
