# Adaptive corpus intelligence — current slice and planned architecture

Status: **unreleased #324/#325 desktop and CLI model-free methods, revisioned glossary authority and statistical comparison; adaptive scheduling remains planned.** See the [exact-head integration record](../development/feature-integration-2026-12-26.md).
See [local corpus analysis](../corpus-analysis.md) for actual method, custody and scope limits, including explicit user-reviewed glossary snapshots and separate literal mention candidates. Active product roadmap: [Track E](../post-mvp-roadmap.md#e-resource-adaptive-corpus-intelligence-p1p2). Coordinate with #311 investigation and #312 Living Research Dossiers, #309 exact citations and #307 portability. Distribution gates are unchanged.

## User outcome and existing foundations

A student or researcher can discover recurring wording, specialist terminology, candidate
abbreviation definitions, contextual usages and contrasts between sources without paying for
a language model. They can inspect why a candidate was produced, open its exact evidence and
decide which observations belong in their research. Users with capable hardware can request
more intensive analysis, without limiting lower-resource users' access to the same evidence.

Reuse the [existing corpus search](corpus-search.md): deterministic BM25-style lexical
ranking, optional local Multilingual E5 Small embeddings, reciprocal-rank fusion (RRF),
typed evidence scopes and exact-generation verification. The existing
[adaptive execution architecture](adaptive-heterogeneous-execution.md) supplies
`RunnerInspector` (effective CPU affinity/quota and available memory including applicable
cgroup limits) and `RunnerPolicyPlanner` (user thread/memory ceilings and memory fraction).
These are implemented building blocks. Corpus methods exist with conservative fixed ceilings; proposed aggregate job planning/contended scheduling is not integrated. #315 is a separate coordinator candidate, not a dependency of #324/#325.

The following diagram depicts the planned end state, not the current analyzer execution path.

![Planned adaptive corpus intelligence and evidence review diagram](../diagrams/generated/adaptive-corpus-intelligence.svg)

[Diagram source (Mermaid)](../diagrams/src/adaptive-corpus-intelligence.mmd)

Text fallback: scoped canonical evidence feeds deterministic analysis and, only after
explicit permission and budget preflight, optional local-model analysis. Both produce
versioned, rebuildable candidates with exact evidence locators; verified navigation and
human review precede promotion into durable SQLite research. Runner resource inspection,
user ceilings, corpus size and measured cost constrain both paths. Canonical evidence is
read-only; no candidate or performance profile silently changes an accepted human finding.

## Candidate methods and compute tiers

The current single-worker implementation reads exact canonical generations selected by indexed transcript IDs, optionally filters segment language, and returns bounded deterministic observations with original text spans. It uses 100 combined documents, 250,000 lexical tokens and a shared work ceiling, among other limits; these are admission bounds, not performance guarantees. The report is transient JSON/typed desktop data, not a durable result database. Glossary edits use authoritative SQLite and portable restore preserves revision history.

![Current model-free corpus analysis and glossary custody diagram](../diagrams/generated/current-corpus-analysis.svg)

[Diagram source (Mermaid)](../diagrams/src/current-corpus-analysis.mmd)

Text fallback: verified, explicitly selected canonical generations feed the bounded
model-free analyzer. The user chooses the method; the abbreviation method may read
a retained reviewed glossary snapshot. Reports contain derived counts, scores and
original text spans. Re-verification precedes interpretation; only an explicit human
research action writes SQLite. Portable CLI backup preserves canonical evidence and
research including glossary history, not the transient report or retrieval indexes.

The following table distinguishes implemented techniques from candidates, not promised dependencies or measured performance.
Methods and semantics must be qualified on the relevant transcript languages and domains.
Select an explicit analysis scope (source, speaker/case, collection, selected evidence,
comparison cohort) and record coverage, missing or excluded inputs and actual denominators.

| Tier / proposed method | User outcome and constraints |
|---|---|
| Implemented #324: keyword-in-context (KWIC), 1–3-token n-gram counts, normalized frequency and document dispersion; speaker dispersion planned | Inspect terminology in context, distinguish a repeated phrase in one source from prevalence across independent sources. Bound n-gram length/vocabulary and result count. |
| Implemented #324: bounded Schwartz–Hearst-inspired character alignment, parenthetical and explicit EN/FR/ES/DE cues, exact Unicode literal alias/glossary lookup | Find observed short/long forms and variant meanings. Keep one-to-many candidates; do not invent expansions or conflate names. Verify each occurrence. |
| Implemented #325: unigram keyness (full likelihood-ratio G², smoothed log ratio, raw counts/rates); TF-IDF and log-odds planned | Find terms unusually prevalent in selected sets. Display raw and normalized counts, sample sizes, support and assumptions; exploratory rankings, not causal or inferential conclusions. |
| Implemented #325: ordered adjacent logDice with minimum support 2; windowed collocations, PMI and sparse co-occurrence edges planned | Surface phrase associations and navigable surrounding evidence. Limit window, vocabulary, top-k and pair counts to avoid dense quadratic matrices; rare-event PMI requires support controls. |
| Implemented #324: user-reviewed literal alias dictionary; bounded edit distance and token/character n-gram similarity planned | Suggest spelling/terminology variants, including transcription variants. Block candidate pairs before matching; never merge entities or overwrite words automatically. |
| Planned extended: reviewed local token/entity models; clustering over existing qualified embeddings; bounded relation-pattern or model-assisted candidates | Surface possible person/place/organization mentions, topical groupings and relation candidates with source spans and method provenance. Require actual compatible local model, explicit enablement and budget; no automatic identities, claims, code assignment or truth classification. |

The [Schwartz and Hearst paper (2003)](https://pubmed.ncbi.nlm.nih.gov/12603049/) describes
a training-free abbreviation-definition method in biomedical text. Its reported evaluation
does not establish accuracy for spontaneous speech, multilingual transcripts or ASR errors;
qualify parenthetical/no-punctuation variants and ambiguous expansions before exposing them.

A detected acronym might have several expansions even within one project. An association
between terms or entities is not a confirmed semantic relationship, coreference, speaker
identity, or evidence of causation. For comparison, count tokens, passages, documents,
or participants with explicit units; account for unequal source length, overlap, duplicated
recordings and non-independent observations. Exclude unknown speaker mappings instead of
guessing. Do not report statistical significance without separately validated sampling,
assumptions, testing and multiple-comparison policy.

## Dynamic execution policy

The policy below remains a design target. The current analyzer has one worker, fixed bounds and no optional model permission or shared reservation integration.

Separate **analysis intent** (requested methods, scope, precision, windows, model permissions)
from **execution budget** (available workers, memory, temporary disk, elapsed time).
A more powerful machine can accelerate the same deterministic analysis; it must not silently
change its method, analysis window or coverage. A different algorithm/model produces a
different labelled result, not an interchangeable result of the original query.

Proposed UI and CLI policy modes, distinct from the current transcription
`ProcessingProfile`:

| Mode | Policy |
|---|---|
| Auto — default | Select safe batch size, worker count, spill limits and execution strategy for explicitly requested methods; recommend feasible optional methods in preflight. Never opt in to a model or substitute a method silently. |
| Lightweight | Bounded streaming/batched model-free methods; no accelerator/model requirement. |
| Balanced | Additional model-free comparisons, variants and collocations with measured resource ceilings; no implicit model permission. |
| Extended | Explicitly request optional compatible local models or heavier methods after preflight; user may refuse, defer or select a different scope/method. |

Memory installed is not memory available. Inspect effective CPU/RAM at plan and start;
estimate corpus size/token volume, cardinality, model resident bytes and intermediate/output
bounds from measured profiles and safe metadata. Consider compatible accelerators and
unified memory only when the chosen runtime proves feasibility, and never double-count memory.
Respect explicit user ceilings and sufficient OS/foreground headroom. The planned coordinator
must account for in-flight transcription, embedding, analytics and query memory/threads
together; per-job limits alone cannot enforce an aggregate limit. Bound temporary storage
and queues; use out-of-core/batched aggregation and deterministic reduction when valid.
Do not promise a specific hardware threshold, runtime or throughput before benchmarks.

Expose selected methods, effective budgets, expected work and limiting reasons preflight.
If a limit tightens, pause/cancel or re-plan safe execution within the same method, never
commit a truncated output as complete. Explicitly label coverage-limited previews and
sampling parameters. Allow cancellation and resumable deterministic partitions if proven
safe; atomically publish complete derived generations. Failed or stopped runs leave prior
complete generations and all research usable. No forced model downloads, background
processing, network calls or automatic task escalation.

## Authority, identity and review

Define versioned frozen/slotted request, plan, method/profile, result and review contracts
before UI or persistence expansion. Scope with existing typed queries and verified canonical
hashes, document/segment IDs and exact word/time ranges when available. Imported text without
verified timing retains document locators only. Preserve canonical text unchanged: token
normalization, casing, stemming, language rules and stop lists are transform configuration,
never replacement quotation text. A keyword result re-verifies evidence before navigation
or citation, failing closed on stale/missing/mismatched generations.

The current glossary extension stores immutable bounded snapshots in SQLite; analysis reads a retained snapshot, preserves distinct possible meanings, and never edits evidence or persists a finding automatically. Reports record method/version, request, selected generation hashes, fingerprint, denominators and glossary revision/byte hash as applicable. Statistical method identity is `corpus-statistics-v1`; earlier lexical methods retain their version. The fingerprint covers the generation union; focus/reference assignment is in the request. The typed desktop bridge splits Python code-point text spans before UTF-16 presentation and hides paths.

For future persistence use the existing SQLite human-research authority and rebuildable DuckDB projections;
do not introduce a new authoritative database, external vector store, lakehouse or graph
server. Sparse candidate object/edge views are derived. Record corpus fingerprint, scoped
generation set, method/version, tokenizer/language/configuration, stop list, window/support
and normalization parameters, optional approved model digest, deterministic seeds/order,
coverage and resource/execution receipt. Preserve stable output IDs for identical semantic
inputs with deterministic settings; hardware/worker differences may affect execution receipts
but not deterministic observations. Document numeric tolerances and non-determinism for
model methods; never present a model score as a verified fact or calibrated confidence.

Propose glossary entries, terminology/alias candidates, code suggestions or possible
relationships with labels and individual source anchors. Accept, correct, reject or retain
ambiguity by explicit human action. Only validated application services may create a
durable entry/relationship or historical evidence reference; record reviewer edits and
original method/evidence provenance separately. Schema/backup/custody changes must be
qualified before adding new durable review objects. Removing or rebuilding analysis
must not erase accepted research; changing the corpus makes old candidate views stale
rather than rewriting saved citations. No raw media paths, participant identifiers beyond
authorized scope, or private text in diagnostic logs. Follow existing local privacy and
disclosure policy, including exports and retention; pseudonyms do not imply anonymity.

## Delivery slices and qualification

1. **E1 (implemented on #324, not released):** first vertical slice: bounded model-free KWIC, acronym candidates and basic
   term/dispersion counts; select an evidence scope, inspect a candidate, verify a locator.
   Extend lexical tables where justified; avoid duplicating retrieval/tokenization without proof.
2. **E2 (partial #325):** adjacent logDice and disjoint unigram keyness implemented with stable ordering. Shared reservation/preflight, cancellable analytical jobs, broader normalized contrast and measured cost remain planned.
3. **E3:** opt-in local entity/alias/cluster/relationship adapters, only after baseline
   evaluation shows benefit and reviewed model custody is available.
4. **E4 (partial #324):** durable workspace glossary with immutable revisions implemented; richer evidence-linked review and codebook/claim integration planned, with #307 restore,
   #309 citation audit and #311 investigation contracts. Export selected observations with
   method/coverage/evidence provenance, not a machine conclusion.

Qualification requirements for implementation PRs:

- Real end-to-end CLI and accessible desktop workflows on no-model/offline, ordinary CPU-only
  and optional accelerated environments; representative low-resource reference (8 GiB and
  constrained CPU/RAM) and larger machines. These are test targets, not guarantees.
- Benchmark peak RSS, effective thread usage, elapsed time, temp disk and foreground
  responsiveness by token volume, document count, vocabulary/skew and competing jobs. Test
  zero/unknown capacity, pressure after preflight, caps, cancellation, timeout, disk full,
  stale inputs and restart; no silent incomplete results.
- Synthetic/licensed multilingual and ASR-noise fixtures with known acronym ambiguities,
  repeated/deduplicated evidence, null speakers, rare terms, unequal cohorts, exact spans;
  measure candidate precision/recall and retrieval usefulness per method/language. Test
  statistical edge cases (zero denominators, support thresholds, ties, overflow and
  duplicate/window/boundary semantics), evidence-anchor rejection and repeatability across
  worker and partition sizes. No blanket scientific accuracy or cross-language claims.
- Immutable contract invariants; Griffe compatibility for declared public Python contracts;
  focused mutation qualification (Poodle) of budget enforcement, scope, statistical
  calculations, evidence verification and candidate-to-durable promotion; review surviving
  load-bearing mutants. Run unit/integration/acceptance, migration and restore tests where
  affected, frontend Playwright/accessibility and normal dependency/security/license gates.
  Verify that deleting all derived projections cannot erase research and that no profile
  or local model gains write authority over evidence. Update docs and generated SVGs with
  actual results; no added release prerequisites or bypasses.
