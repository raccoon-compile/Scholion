# Adaptive corpus intelligence — planned architecture

Status: **planned architecture; first CLI-only E1 model-free slice implemented on the feature branch, pending full hosted qualification.**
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
These are implemented building blocks; the proposed corpus job planning, contention control,
and analysis methods are not implemented by them today.

![Planned adaptive corpus intelligence and evidence review diagram](../diagrams/generated/adaptive-corpus-intelligence.svg)

[Diagram source (Mermaid)](../diagrams/src/adaptive-corpus-intelligence.mmd)

Text fallback: scoped canonical evidence feeds deterministic analysis and, only after
explicit permission and budget preflight, optional local-model analysis. Both produce
versioned, rebuildable candidates with exact evidence locators; verified navigation and
human review precede promotion into durable SQLite research. Runner resource inspection,
user ceilings, corpus size and measured cost constrain both paths. Canonical evidence is
read-only; no candidate or performance profile silently changes an accepted human finding.

## Candidate methods and compute tiers

These are candidate techniques, not promised dependencies or measured performance.
Methods and semantics must be qualified on the relevant transcript languages and domains.
Select an explicit analysis scope (source, speaker/case, collection, selected evidence,
comparison cohort) and record coverage, missing or excluded inputs and actual denominators.

| Tier / proposed method | User outcome and constraints |
|---|---|
| Lightweight: keyword-in-context (KWIC), unigram/n-gram counts, normalized frequency and document/speaker dispersion | Inspect terminology in context, distinguish a repeated phrase in one source from prevalence across independent sources. Bound n-gram length/vocabulary and result count. |
| Lightweight: Schwartz–Hearst-style abbreviation candidates, bounded literal patterns, exact alias/glossary lookup | Find observed short/long forms and variant meanings. Keep one-to-many candidates; do not invent expansions or conflate names. Verify each occurrence. |
| Lightweight: TF-IDF and comparison keyness (e.g. smoothed log-ratio, likelihood-ratio or log-odds with stated smoothing/reference corpus) | Find terms unusually prevalent in selected sets. Display raw and normalized counts, sample sizes, support and assumptions; exploratory rankings, not causal or inferential conclusions. |
| Lightweight/balanced: windowed collocations, pointwise mutual information with minimum support, sparse co-occurrence edges | Surface phrase associations and navigable surrounding evidence. Limit window, vocabulary, top-k and pair counts to avoid dense quadratic matrices; rare-event PMI requires support controls. |
| Balanced: bounded edit distance, token/character n-gram similarity, user-reviewed alias dictionary | Suggest spelling/terminology variants, including transcription variants. Block candidate pairs before matching; never merge entities or overwrite words automatically. |
| Extended: reviewed local token/entity models; clustering over existing qualified embeddings; bounded relation-pattern or model-assisted candidates | Surface possible person/place/organization mentions, topical groupings and relation candidates with source spans and method provenance. Require actual compatible local model, explicit enablement and budget; no automatic identities, claims, code assignment or truth classification. |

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

Use the existing SQLite human-research authority and rebuildable DuckDB projections;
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

1. **E1:** first vertical slice: bounded model-free KWIC, acronym candidates and basic
   term/dispersion counts; select an evidence scope, inspect a candidate, verify a locator.
   Extend lexical tables where justified; avoid duplicating retrieval/tokenization without proof.
2. **E2:** shared resource reservation/preflight and cancellable analytical jobs; normalized
   contrast and bounded sparse collocations, with measured cost and stable ordering.
3. **E3:** opt-in local entity/alias/cluster/relationship adapters, only after baseline
   evaluation shows benefit and reviewed model custody is available.
4. **E4:** durable human review and glossary/codebook/claim integration, with #307 restore,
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
