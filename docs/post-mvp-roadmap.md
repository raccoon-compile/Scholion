# Research, accessibility and interoperability roadmap

This is the active product-development roadmap, maintained alongside the independent
[release qualification roadmap](../ROADMAP.md). The filename is retained for existing links;
these capabilities are no longer required to wait until after the first production release.
Nothing here claims to be implemented merely because it is specified.

## Mission and design constraints

Scholion is intended to be a free, local-first research workbench for people who lack the
budget, hardware, institutional licenses or technical support of a well-funded research
organization. The user owns their recordings and research and can finish work elsewhere.
Success is useful and accessible research, not lock-in, subscriptions, market capture or
a large plugin catalogue.

The product spans collection → evidence → investigation → interpretation → writing →
publication/archival handover. Students, anthropologists, sociologists, oral historians,
independent journalists, legal researchers, documentary makers, video essayists, podcasters
and independent UX researchers use different vocabulary but share this workflow.

- Core research features are free, offline-capable and usable without a paid API, cloud
  account, GPU, optional plugin or mandatory model. Network-bearing actions are explicit.
- Ordinary tasks must not require knowledge of Python, Rust, Git, model sizes, SQL or IPC.
  CPU-only and low-memory use are first-class qualification targets; performance claims
  require representative-device evidence.
- Python remains domain/application authority, SQLite durable human research authority,
  canonical JSON authoritative transcript evidence, and DuckDB/search/embeddings/exports
  rebuildable. React presents intent; Rust brokers narrow native capabilities.
- Original recordings and canonical evidence remain read-only during normal research.
  Human corrections, translations, interpretation and foreign imports retain separate
  provenance. Stable IDs survive migration; no silent quotation remapping.
- Users must be able to export and restore their work without an online service or
  Scholion installed on the recipient's machine. No proprietary-only publication format.
- No automatic conclusion, credibility score, deception detector, generated dissertation,
  cloud dependency, full video editor, or full office suite. Retrieval and optional
  automation help people examine evidence, not decide what is true.

## Parallel tracks and priority

| Track | Near-term scope | Later expansion |
|---|---|---|
| A — Access and ownership (P0) | Guided source installation/repair, model-free research mode, native portable backup/restore | Packaged research-only onboarding, more platform distribution as qualified |
| B — Core research (P0) | Notebooks, evidence citations, metadata, quote review and simple exports | Codebooks, claim/evidence ledger, comparison, chronology, privacy and multilingual layers |
| C — Interoperability (P0/P1) | Built-in versioned import/export contracts; CSL, Markdown, CSV/TSV, Zotero-compatible metadata | REFI-QDA, local Zotero integration, DOCX, PDF evidence packets, media editing exchange |
| D — Extensibility (P1/P2) | Declarative templates, report profiles, coding schemes, built-in adapter registry | Constrained extension SDK after multiple proven adapters; executable plugins only after explicit security qualification |
| E — Adaptive corpus intelligence (P1/P2) | Model-free terminology, abbreviation candidates, concordance, collocation and corpus comparison; bounded CPU/RAM planning | Optional local entity/relationship suggestions, semantic clustering and advanced analyses with explicit consent, measured budgets and method provenance |
| R — Distribution and qualification | #173, #174, #114, #175; Linux #135 separately | Funded signing/distribution work as resources allow, without adding paid core feature gates |

Priorities represent dependencies and value, not promised dates. The following are proposed
implementation slices, not extra requirements for #175. Product work can proceed on main
through normal reviewed PRs while gate-specific release work proceeds independently.
Select an explicit candidate, freeze its scope and qualify the exact candidate bytes; new
features do not waive or retrospectively inherit release evidence. No production artifact
is called ready before its real gates pass.

## Next flagship milestone: Living Research Dossiers (#312)

The next big product target is the [Living Research Dossiers workbench](architecture/research-dossiers.md), tracked by [#312](https://github.com/raccoon-compile/Scholion/issues/312). A durable research project brings question intent, sources, notebooks, evidence citations, human claims and their counterevidence, research revisions and publication together. Project scope is relational and organizational (not a security ACL); sources can belong to multiple projects without duplicating canonical authority. Existing libraries remain usable unfiled. Projects, membership links and manuscript/report exports must not become a second evidence authority.

The first concrete target is **#308: notebooks with exact-generation evidence insertion, revision/reopen and readable export**, coordinated with #307 backup/restore. This proves a human-authored document can retain exact historical references independent of the changing corpus, without requiring inference, and is a visible foundation for #309 citations, #311 investigations, #310 exchange and the project scope. Use a default/unfiled workspace until project migration is qualified. The complete flagship acceptance scenario is collect → journal → cite → investigate/compare → write → export → restore and verify the original evidence. Distribution qualification does not wait for this entire milestone.

Implementation status (December 22, 2026): [PR #313](https://github.com/raccoon-compile/Scholion/pull/313) was squash-merged into main (a187616) and contains the first notebook/revision and existing-note evidence-reference slice with plain-text publication. It does not establish release readiness or completion of #308: the Pillow security audit, cancelled macOS public-media acceptance, skipped downstream quality checks, mutation survivor review, custody review, richer citation workflows and #307 portability remain outstanding. No audit has been suppressed.

## Implementation tracking

The initial implementation epics are intentionally grouped by dependency rather than one issue per speculative feature. Slice them into reviewed PRs and narrower issues as needed.

| Scope | Tracking issue |
|---|---|
| P0: Guided source setup and model-free research workflows | [#306](https://github.com/raccoon-compile/Scholion/issues/306) |
| P0: Versioned portable projects and verified backup/restore | [#307](https://github.com/raccoon-compile/Scholion/issues/307) |
| P0: Evidence-linked research notebooks, journals and templates | [#308](https://github.com/raccoon-compile/Scholion/issues/308) |
| P0: Durable source metadata, evidence citations and quote integrity | [#309](https://github.com/raccoon-compile/Scholion/issues/309) |
| P0/P1: Open interoperability adapters and declarative extension packs | [#310](https://github.com/raccoon-compile/Scholion/issues/310) |
| P1: Qualitative codebooks, claim/evidence ledger and comparison | [#311](https://github.com/raccoon-compile/Scholion/issues/311) |
| P1/P2: Resource-adaptive corpus intelligence | [Planned specification](architecture/adaptive-corpus-intelligence.md); coordinate first slices with #311 / #312 |

Later capabilities remain in this roadmap until their contracts and prerequisites justify implementation slices. The existing distribution/security issues continue unchanged.

## A. Accessible use and durable ownership (P0)

### A1. Low-friction source installation and research-only operation

The current source build is supported but technically demanding. Improve the supported path,
without falsely treating it as a signed production desktop release.

- Audit the existing repository-local bootstrap and desktop prerequisites before adding a
  second bootstrap. Provide a guided cross-platform setup/launch/repair entry point with
  locked prerequisites, preflight disk/memory/OS checks, clear missing-dependency and
  permission errors, explicit downloads, and a reproducible troubleshooting receipt.
- No silent privilege escalation, arbitrary dependency fetching, machine-wide PATH changes,
  disabling OS protections, or overwriting user evidence/configuration. Existing signing,
  package and first-launch policies remain intact.
- Make notebook, lexical search, coding, citation and export work without initializing
  ASR/diarization/embedding models or requiring a capable GPU. Separate processing readiness
  from research readiness. Design and test a model-free import → search → annotate →
  export path on ordinary machines.
- Accept user-owned TXT/SRT/WebVTT first, followed by structured CSV/JSON and document
  sources only after a typed import contract. Keep original bytes, format/schema and
  import provenance; represent unknown speaker/timing explicitly. Imported text is not
  silently promoted to Scholion-generated canonical recording evidence. Where no validated
  source-time relationship exists, offer text locators but not verified playback.
- Preserve existing optional local processing; defer packaged embedding model custody to
  a separate reviewed, offline-capable dependency/model policy tranche.

Acceptance: a fresh supported source environment can follow a documented guided path,
recover from a failed setup/retry, and conduct a complete model-free research task without
network after acquisition. Test no-model/no-accelerator operation, interrupted setup,
missing tools, Unicode paths, and clear release/trust disclosure.

### A2. Portable projects and backup/restore

The first CLI slice is implemented on #323: [create, verify and fresh-workspace restore](portable-projects.md). #324 preserves every retained glossary revision, including historical scopes. This is unreleased; native UI, further custody and representative recovery qualification remain open. The following is the full target, not a claim that all workflows are integrated.

- Versioned manifest of IDs, schema/app compatibility, byte counts, hashes and relationships;
  transactionally consistent SQLite snapshot and exact canonical evidence; optional
  explicitly selected source recordings. Preserve notes, anchors, speaker display names,
  saved query intent, then all later user-authored objects.
- Never make derived DuckDB projections, embedding caches, temp audio or publication
  outputs required for restore. Rebuild on demand.
- Preview/verify before restore; reject corrupted files, unsafe archive paths, collisions,
  unsupported schema, partial restores and identity mismatch. Reconcile moved paths without
  changing identities. Atomic commit or usable rollback; no destructive overwrite or
  implicit merge. Missing source media remains explicit.
- Export selected research separately from a full backup. Confidentiality-aware output,
  manifest portability checks, offline verification/recovery and documentation.

Acceptance: back up a mixed-generation project, restore into a fresh location, rebuild
indexes and reopen original citations and notes; negative fixtures cannot corrupt existing
research. Migration tests cover every new durable feature.

## B. Research-native capabilities

### B1. Notebooks, journals and memos (P0)

The first notebook slice is integrated via #313, unreleased. It supports standalone text, immutable revisions, explicit evidence-note attachments, verification and plain-text publication. The remaining target below extends this without weakening the existing evidence-note contract.

One authoritative research-document type, with stable ID, title, kind, timestamps,
structured or Markdown-compatible body, local revisions and explicit relationships.
Do not weaken the existing evidence-bound ResearchNote invariant to implement unanchored
writing. Allow a notebook entry to refer to a verified evidence range, a note, another
entry, a source or a question; none is mandatory for an independent reflection.

Ship reusable, editable templates for blank notes, field journals, reflexive diaries,
method decisions, analytical memos, interview preparation, lecture notes, literature notes,
case notebooks, essays, and script outlines. Templates are data, not executable code.
Provide autosave/recovery, keyboard-accessible editing, tag/collection organization,
search, link/backlink navigation, revision inspection, promotion of a selected idea to
a note with explicit source identity, and Markdown/plain text export. Build notebook
search as a derived projection, not a second authority.

Acceptance: write a freeform journal, insert an existing exact-generation excerpt,
restart/rebuild/reopen it, edit without changing source evidence, then export an inspectable
document with durable locators. No mandatory transcription, external sync or generative AI.

### B2. Source metadata, citations and quotation review (P0)

Separate bibliographic source metadata, exact evidence citations, and human interpretation.
Store durable source identity, source type, title, creator/interviewee pseudonym, dates,
publication/archive/URL metadata when known, and access/disclosure annotations. Do not
invent missing authorities, metadata or publication dates.

An evidence citation contains generation/source identity, bounded span/word or document
locator, exact quote, speaker presentation and provenance. Distinguish anchor resolution,
transcription/listening review and human assessment of relevance. Support copy quote,
copy with time range, copy citation, attach to notebook, and open surrounding context.
Allow historical generation reopening; preview newer candidates rather than silently
moving references. Provide a citation audit for unresolved, changed-generation, missing
source, unreviewed and disclosure-restricted material. A resolved anchor is not proof of
the factual account.

Use Citation Style Language (CSL) through a reviewed compatible local renderer instead of
inventing all style rules. Start with a small tested set of academic styles and timestamped
media references. Respect the distinction between confidential participant quotations,
personal communications, published recordings and ordinary bibliography entries; don't
assume each belongs in an external bibliography.

Acceptance: export quotes and source references in plain text/Markdown and exchange
metadata; process a newer generation and demonstrate the existing citation survives,
flags a candidate change, and opens its original evidence. No false verification.

### B3. Qualitative analysis, claims and comparison (P1)

- Hierarchical codebooks, definitions, inclusion/exclusion criteria, examples, multiple
  codes on an excerpt, explicit code merge/rename/history and retrieval. Distinguish codes
  from ordinary tags while reusing stable anchors and shared operations. Make codebook
  templates importable and exportable.
- Participant/case profiles and user-defined cohort attributes, pseudonyms distinct from
  anonymous machine speaker IDs; explicit participant mappings rather than automatic
  cross-recording identities. Cross-case/code matrix counts and passage drill-down.
  Uncoded/missing material is not absence of the experience; counts are not proof.
- Claim/evidence ledger with human-authored hypothesis or assertion and typed links
  (supports, challenges, qualifies, context, alternative explanation, unresolved).
  Track revisions, questions and sources, including non-independent corroboration.
  No machine-generated truth or contradiction verdict; no confidence scores implying
  statistical certainty.
- Comparison workspace for side-by-side sources/speakers/sets, inspectable lexical or
  optional semantic retrieval, linked opposing/qualifying evidence and context windows.
- Saved-question snapshots/diffs classify added/removed/unchanged/generation-shifted
  results, distinguish corpus growth from replacement, preserve query parameters and
  index/corpus context. Results do not assert that the real world changed.
- Research chronology separates recording date, time within recording, reported event
  date/range/uncertainty, and researcher interpretation. Conflicting accounts can coexist.

Acceptance: a researcher codes a set of interviews, compares participants, creates a
claim with counterevidence and qualifying context, reruns a saved question after new
material and exports the evidence and decision trail. An uncoded item never becomes
negative evidence by default.

### B4. Ethics, language, and source integrity (P1/P2)

Consent records and user-authored disclosure controls: private/quotation/audio/attribution
permissions, pseudonyms, embargoes, provenance and explicit export policy. Begin with
local metadata and human review; before claiming enforcement, test all export paths
including filenames, attachments, manifests, bibliography fields and media. Fail closed
or clearly refuse restricted exports; never expose the identity mapping in shareable
outputs. Do not promise legal/ethics compliance or irreversible anonymization. Local
privacy is not encryption; threat model and recoverability precede key storage/encryption.

Separate source-language transcription, human corrections, translations, transliteration
and linguistic commentary. Align each to evidence with versioned explicit review, preserve
machine/human origin; no translation overwrites source wording. Add cross-language search
only through qualified retrieval.

Verified multitrack playback stays a distinct native qualification task; preserve exact
stream identity and fail closed until actual decoding can prove the selected stream.

### B5. Writing, evidence packets and production handoff (P2)

Build an evidence-linked outline/manuscript/script board on the notebook and citation
authorities, not a second word processor. User-authored blocks for prose, arguments,
quotations, narration, scene/clip references and unresolved source requirements. Show
citations with provenance and a source audit, then export Markdown/DOCX/plain text/PDF
where appropriate. Evidence packets include selected supporting and challenging passages,
context, claim links, codebook, notes, speakers, exact locators and permitted provenance.
Separate human-readable publications from portable authoritative backup.

For filmmakers and video essayists: paper edits, source time in/out, narration order,
on-screen citations, source list and clip selection export. Keep editing/rendering in
specialist editors. Export OpenTimelineIO only after exact timebase/stream/locator fixtures
and named receiving-tool interoperability tests; no claim of compatibility with every
editor. Do not redistribute source clips without deliberate permission.

### B6. Live provisional capture (P3)

Record locally, optionally show provisional ASR, allow bookmarks and scratch notes during
a session, run normal final processing and explicitly reconcile exact/adjusted/ambiguous/
unresolved anchors. Human notes survive regardless; provisional text is not canonical.
Recording permission/consent is a human responsibility, with clear capture controls.

## C. Integrations and open formats

Prefer a versioned built-in adapter contract before a live connector, and a live connector
only where exchange files demonstrably cost the user time. Implement deterministic exports
first; imports preview identity mapping, validation and loss. Reimport must not silently
duplicate, overwrite or upgrade imported data to source truth. No integration is required
to use the core.

| Integration target | Initial built-in exchange | Later optional path / explicit limit |
|---|---|---|
| Zotero and bibliography tools | CSL-JSON, RIS, BibTeX as applicable; source metadata and citation locators | User-enabled localhost Zotero API, read-only first and explicit selected import; no Zotero DB access or mandatory cloud |
| Obsidian / Markdown editors | Markdown with stable evidence locators, portable relative references, linkable exports | User-selected local folder publishing; no uncontrolled vault sync or execution of embedded scripts |
| Word / LibreOffice / Google Docs users | Markdown, DOCX/plain text, citation/appendix export consumable by receiving application | Native citation fields or dedicated companion integration only after interoperability tests; no required web account |
| NVivo / MAXQDA / ATLAS.ti / QualCoder | REFI-QDA codebook (.qdc), then project (.qdpx) export | Import mapping and explicit unsupported/loss report; verify named tools/formats, not universal round-trip |
| Excel / LibreOffice Calc / R / Python | CSV/TSV and JSON for case matrix, codebook, chronology, selected findings | Published schema and CLI; escape spreadsheet formula injection, never expose private columns by default |
| Oral history / archives | Selected metadata, timestamped transcript and evidence packet | Investigate OHMS XML mapping after actual archive workflow fixtures, no automatic public posting |
| Media production tools | Timestamped CSV cue/clip sheet, script and source list | OpenTimelineIO proof of compatibility; no editing engine |

A single Python application adapter interface should consume validated DTOs from the same
evidence/research services as the UI and CLI, not separate paths to SQLite, canonical
files, native handles or provider caches. Each adapter declares its format ID/version,
supported capabilities, explicit options/loss report, expected output and resource
bounds. Side effects are plan-bound, reviewed and committed by the authoritative service.
Validate schemas, deterministic output, stale plans, unsafe paths/archives, malformed
inputs, large data, disclosure, cancellation, no network by default and reproducible
round trips where representable. Search indexes and foreign exports remain rebuildable.

Reference standards (implementation must verify the actual version/license before pinning):
- [CSL specification](https://docs.citationstyles.org/en/stable/specification.html)
- [Zotero standardized imports](https://www.zotero.org/support/kb/importing_standardized_formats)
- [Zotero local API](https://www.zotero.org/support/dev/web_api/v3/local_api)
- [REFI-QDA project](https://www.qdasoftware.org/project)
- [OpenTimelineIO documentation](https://opentimelineio.readthedocs.io/)

## D. Progressive extensions, not mandatory plugin installations

### D1. Declarative extension packs (P1)

Start with shared, importable data-only notebook templates, codebook schemas, query
recipes, export layouts, citation styles (validated against the chosen renderer) and
metadata profiles. Provide a reviewed built-in catalog plus explicit local import/export,
preview, compatibility/version checking, enable/disable and user customization. Treat
packs as untrusted input with bounded schema validation and no executable template
expressions, arbitrary HTML/scripts, shell commands, remote fetches, or direct DB/path
authority. Render safe text/structured blocks. Existing work remains usable after a
pack is disabled or removed; pinned template/version provenance survives.

This allows specialized anthropology, archival, student lecture, oral history, case
analysis and essay workflows without duplicating the application or making users
install packages to get basic features.

### D2. Built-in extension registry and connector SDK discovery (P1/P2)

Implement and qualify at least two different built-in adapters before stabilizing an SDK;
use their concrete requirements to avoid a speculative framework. Publish versioned
schemas, capability descriptions, example fixtures and conformance tests. Use explicit
discovery/availability and manual user invocations, not automatic imports, package
installation or background syncing. Adapter configuration and grants are machine-local,
not part of portable research authority or a requirement for restoring data.

### D3. Optional executable third-party extensions (P2, design gate)

Only if demonstrated workflows cannot be served by declarative packs or built-in file
adapters, design a separate least-privilege execution host. No arbitrary Python packages,
npm bundles, Electron-like Node bridge, Tauri command access, untrusted in-process code or
arbitrary shell execution as a plugin feature. A signature validates identity/integrity,
not behavior or containment. Do not ship executable extension loading before an explicit
threat model, isolation strategy and security acceptance tests exist.

A viable design must provide versioned typed capabilities, deny-by-default explicit
project/selection scope, bounded IPC and files/temporary outputs, network disabled by
default, explicit destination-specific disclosure and approvals if supported, no raw
canonical/SQLite/native paths, no credentials or model-cache access, resource/time/
cancellation limits, install/update provenance and license review, safe disabling/
revocation, crash containment and rollback. Plugins may propose changes or exports;
only Python's validated application services may commit them. Reject compatibility and
integrity failures. Never trust a manifest's self-declared permissions as an enforcement
mechanism; test isolation on every supported OS before enabling executable plugins.
No centrally hosted marketplace, account, paid plugin requirement or auto-execution.

## E. Resource-adaptive corpus intelligence (P1/P2)

See the [implementation boundary and planned architecture](architecture/adaptive-corpus-intelligence.md).
The existing BM25-style lexical, optional local semantic and hybrid retrieval stack is
the foundation; analysis is not a replacement search engine or a mandatory language model.
The [local corpus analysis](corpus-analysis.md) guide documents the unreleased #324 and #325 desktop/CLI slices. They use fixed admission ceilings, not adaptive scheduling. See the [integration record](development/feature-integration-2026-12-26.md) for hosted qualification.

- **E1 (P1):** model-free concordance, term frequency/dispersion, candidate terminology
  and Schwartz–Hearst abbreviation/definition pairing. Preserve spelling, ambiguity and
  exact evidence spans; use explicit language/tokenization assumptions and denominators.
  Review selected findings and create ordinary evidence notes through existing authority;
  a single revisioned workspace glossary is implemented (#324), with explicit user-entered literal aliases and scoped possible meanings. Evidence-linked acceptance, named glossaries and richer review are still open.
- **E2 (P1):** #325 implements adjacent ordered logDice collocations and disjoint focus/reference unigram keyness (full G², rates, smoothed log ratio), with raw denominators and evidence. Broader scope adapters, non-adjacent association, and lightweight/balanced/extended analysis selections plus an Auto resource planner remain planned. Reuse `RunnerInspector` and `RunnerPolicyPlanner` rather than infer
  performance from advertised RAM or core counts; recheck effective availability, honor
  user ceilings, share budgets across processing, search and analysis, bound intermediate
  storage and work, and preserve deterministic ordering. #315 is a separate coordinator candidate; it is not wired into corpus jobs. Core research stays usable
  without models.
- **E3 (P2):** optional reviewed local model adapters for candidate entities, terminology
  variants, semantic clusters and explicitly sourced possible relationships; reuse qualified
  embeddings rather than require a new vector service. Do not install or activate models
  automatically, infer identities across recordings, assign credibility or assert causality.
- **E4 (P2):** explicit versioned human review (accept/edit/reject) and evidence-linked
  integration with glossary, codebooks, comparisons, claims and export. Current #324/#325 reports are in-memory derived results, not persisted DuckDB views; stored/rebuildable results are future design. Accepted human research belongs in SQLite. Never rewrite
  canonical transcripts or silently replace existing evidence references. Coordinate durable
  additions with #307 and #309.

Acceptance: use an imported model-free corpus and a recording-derived corpus; generate
inspectable, reproducible candidates and comparison statistics; follow exact verified
locators; review one candidate into durable research; repeat using a constrained 8 GiB
reference fixture and changed resource limits; cancel/restart without loss of prior
authority. Qualify all supported profiles on representative devices before promising
capacity or performance. Optional advanced work cannot block basic research or #175.

## Qualification and definition of done for each slice

Backend contracts, migrations and cross-generation integrity first; typed CLI/desktop
integration and accessible workflows second. Test real end-to-end use, failure/rollback,
authority preservation, no-model and offline operation where appropriate, resource
budgets, dependency/license review and security. Update README/help and capability audit
only with evidence of implementation. Use synthetic or licensed fixtures, not private
participant data, and document privacy/compatibility limits. New migrations must be
included in portable backup/restore; release readiness remains independent of feature
completion.

Suggested order: A1 and A2 foundations (can be developed in parallel); B1 + B2 using shared
anchors and migrations; built-in C adapters; B3 + B4; D1 on notebook/codebook schemas;
E1/E2 alongside investigations once scope and evidence contracts are ready; E3/E4 after measured and reviewed baselines; B5 and specialized adapters; D2/D3 only when concrete use warrants them; B6 as later
resource/native capture work. Distribution continues on its own gated track throughout.
