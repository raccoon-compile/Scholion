# Living Research Dossiers — flagship workbench target

Status: full workbench planned; first notebook slice integrated via #313; portable backup and corpus exploration implemented on the unreleased #323–#325 stack. Tracking: [#312](https://github.com/raccoon-compile/Scholion/issues/312).
Product roadmap: [research, accessibility and interoperability](../post-mvp-roadmap.md).
First implementation epic: [#308](https://github.com/raccoon-compile/Scholion/issues/308).
The existing production release gates remain independent.

## User outcome

An individual can start a research investigation, organize evidence without duplicating the
corpus, write and revise human-authored ideas, cite and review the exact recorded passages,
track their questions and conflicting evidence, then publish or hand over inspectable work.
The research path works offline without mandatory model inference, an external account or
plugins. A student can use it to complete a course or thesis; a journalist or creator can
use it to construct a report or script with the same evidence semantics.

## Authority and project boundary

Current state: `ResearchNote` has a required `EvidenceAnchor` (source/canonical SHA-256,
document identity, canonical segment IDs and bounded source-relative coordinates); edits
use stale-version checks. `SqliteResearchStateStore` owns the authoritative transactions,
and the existing note outbox projects to DuckDB. `ResearchWorkspaceService` composes
verification, authority and retrieval. See [research notes](../research-notes.md).
Use these existing services and evidence verification; do not weaken their contracts.

Proposed entities, not final database schema:

| Entity | Authority / semantics |
|---|---|
| Research project | Durable ID/title/purpose/status and membership relations in authoritative human research; organizational scope, not an ACL |
| Research document | Durable freeform notebook or memo, title, body, kind, timestamps, revision; no required evidence anchor |
| Document revision | Immutable human-authored snapshot with its reference set and creation metadata; optimistic concurrency on head, explicit revision restore |
| Evidence reference | Exact anchor identity and verified excerpt snapshot at insertion, linked from a document revision via stable reference ID; no reliance on the current target of a mutable note |
| Source metadata / formatted citation | Separate source-level bibliographic identity and publication view, introduced through #309, not a substitute for an evidence reference |
| Claim/relationship | Human-authored assertion/interpretation, typed supporting/challenging/qualifying/context edges introduced through #311 |
| Views, graph, search, exported reports | Derived projections or publications, never a second authority |

Project membership is reference-based many-to-many where shared research is deliberate.
Do not copy canonical bytes between projects. Existing work remains accessible unfiled
without forced migration to fabricated projects. Project removal, archive and deletion
are separate operations; neither membership removal nor archive destroys original recordings,
transcripts, shared research or historical citations. Confidentiality and publication
authorization require explicit controls (#305 roadmap B4); project filter is not isolation
against another local user or application. Preserve exact historical references even if
the source is missing, moved, reprocessed or an associated note has been deliberately
re-anchored. Human review, anchor resolution and real-world truth remain distinct.

## Planned workbench and the first implementation candidate

![Living Research Dossiers planned integration and first-slice notebook diagram](../diagrams/generated/living-research-dossiers.svg)

[Diagram source (Mermaid)](../diagrams/src/living-research-dossiers.mmd)

Text fallback: existing canonical evidence and evidence notes are the basis for the integrated first notebook slice from [PR #313](https://github.com/raccoon-compile/Scholion/pull/313). Human-authored text and captured evidence references have distinct roles. The first slice supports immutable revisions, attachment from existing notes, reference verification and plain-text publication. Project scope, formal citation formatting, claims/counterevidence and open-format exchange are planned. Independently, #323 implements portable CLI backup/restore and #324/#325 implement bounded model-free corpus exploration and reviewed glossary authority; these do not deliver the full dossier or adaptive execution. The diagram depicts the workbench target, not a shipped UI.

## First implementation slice: notebook + verified evidence reference (#308)

Implement one end-to-end workflow, not every planned document template or widget.
Use the current existing Research workspace; no new navigation surface unless needed.

1. Open an empty notebook (title and freeform Markdown-compatible text, no model needed).
2. Write text and save, reopen, edit and inspect revision history. Explicit empty draft
   semantics, bounded validated fields, stable IDs and optimistic stale-version rejection.
3. From a verified existing passage or evidence note, choose Insert into notebook.
   The application service validates the specific document/canonical/segment/time anchor
   with the same locator used by evidence navigation, records a snapshot of the verified
   excerpt and stable explicit reference, and commits the document revision and reference
   set together. A mutable ResearchNote link alone is insufficient: a later re-anchor
   must not move a historical notebook citation. No frontend-supplied canonical path or
   unverified quote text is accepted as evidence.
4. Reopen the reference through the authoritative verification service. Present current
   verified / older verified / unavailable or invalid explicitly; the saved human document
   remains readable if source bytes are absent. Never fall back to a similar current
   passage. Stored excerpt is labeled a saved snapshot when re-verification is unavailable.
5. Export Markdown/plain text to a user-selected destination through the established
   export boundary with exact stable locators and the reference availability/status.
   Do not include raw private paths, unrelated notes, or source media. Warn that a local
   export can reveal selected quotes; do not claim confidentiality automation until its
   policy exists. Export is not an authoritative backup or active Zotero citation.

### Engineering decomposition

- Audit SQLite schema/version initialization and the application composition root; add
  explicit migratable notebook authority and reference/revision transactions using the
  existing research database and file-manager conventions. Do not introduce another
  persistent research database or scan arbitrary files. Respect legacy note outbox and
  rebuild behavior; notebook projection/search is a later slice if not necessary here.
- Introduce a narrow typed document/reference service port, validation and bounded
  result contracts across CLI/desktop. Existing evidence navigation verifies canonical
  bytes/identity and time/segment constraints before writes. Handle stale document revisions
  and changed evidence explicitly.
- Expose simple list/create/edit/reopen/insert-reference/export affordances; keyboard
  accessible, no unsafe HTML/script rendering. Persist through service calls, not browser
  state alone. Existing note UI, search and custody are unchanged. If project container
  scope is not implemented yet, the notebook exists in the unfiled/default workspace.
- Coordinate #307 versioned transactional SQLite snapshot and portable restore design
  before declaring completion, including all revisions and historical evidence locators.
  Same SQLite database alone is not proof that future backup or relocation works.
- Use #309 for style rendering/citation audits; #311 for claims and comparisons;
  #310 for packs and external adapters. No arbitrary code execution, live synchronization,
  custom rich-text framework, machine-generated conclusions or auto-remapping.

### Acceptance fixtures

| Scenario | Expected observable result |
|---|---|
| Existing library with notes, tags, historical anchors | Migrate/reopen without losing or changing any user-authored state |
| No source or model | Create, edit, save and export standalone notebook without model acquisition or loading |
| Existing verified passage | Insert exact verified reference, restart, reopen same passage and time |
| Reprocess recording / re-anchor source note | Notebook revision still cites original generation and excerpt; historical reference not silently changed |
| Unavailable canonical/source or invalid digest | Explicit availability or integrity state, no unsafe playback or latest-generation substitution |
| Concurrent edit | Stale version rejected; no partial reference/entry commit |
| Unicode, Markdown controls, malicious reference input | Safe rendering and bounded validation; no raw file path, code or script execution |
| Export and backup | Selected human-readable report with stable locators, no leaked paths or source media; portable CLI first slice on #323; native restore and broader qualification tracked by #307 |
| Rebuild/drop derived projection | Notebook, revisions and references remain durable |

Run the repository's affected domain, migration, application, CLI, native transport and
frontend acceptance tests before marking a slice complete. Use synthetic or licensed
fixtures, exercise no-network/no-model paths, and document limitations. Keep feature PRs
reviewable; no partial backend primitive is presented as a fully working notebook.

## Subsequent Workbench slices

- **Project organization:** durable scoped membership and overview, archive/reopen, removal
  semantics, default/unfiled compatibility, no source duplication, query scope correctness.
- **Evidence and bibliography:** source metadata, citation styles, explicit quote-verification
  review, reproducible citation audit and surrounding context (#309).
- **Investigation:** codebooks, participant/case comparison, claim/evidence edges, snapshot
  diffs and reported-event chronology (#311). Counts are not evidence of truth.
- **Corpus intelligence:** [resource-adaptive linguistic and statistical analysis](adaptive-corpus-intelligence.md) offers acronym and terminology candidates, concordances, collocations, corpus/cohort contrasts and optional local entity/relationship suggestions for human review. These are rebuildable observations anchored to evidence, not automatic code assignments, causal claims or requirements for opening a dossier.
- **Publication:** manuscript or paper-edit blocks, selected evidence packets, disclosure
  review, standards-based exchange, readable citations (#310); not a full word processor.
- **Ownership:** qualified #307 snapshot/restore at another location and #306 model-free
  research workflow; portability and source integrity evaluated for every durable object.

Flagship completion is an end-to-end scenario: source selection → project journal → exact
citation → revisable claim with counterevidence → human review → export and portable
restore; verify original anchor after a transcript regeneration. No release-readiness
claim follows from this product milestone automatically.
