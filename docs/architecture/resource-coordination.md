# Shared resource coordination and bounded matching

Status: **candidate implementation for review**, not a fully integrated workload scheduler
or a released performance claim. The existing [adaptive execution](adaptive-heterogeneous-execution.md)
and [corpus search](corpus-search.md) services retain their current behavior.

## Implemented foundation

The desktop launches distinct native child processes and Python CLI/bridge requests.
A process-local singleton or semaphore cannot account for another process. The
`AppContainer` now lazily composes a `ResourceCoordinator` using the same
`RunnerInspector` and `RunnerPolicyPlanner` as transcription preflight.
`OrderedMatchingExecutor` uses this coordinator for independent bounded matching
partitions, following a fixed input order even if workers complete out of order.

![Shared resource reservation and bounded matching candidate diagram](../diagrams/generated/resource-coordination.svg)

[Diagram source (Mermaid)](../diagrams/src/resource-coordination.mmd)

Text fallback: each participating process requests an explicit per-worker CPU/memory
and shared input/output budget from a single private local SQLite reservation ledger.
An immediate transaction checks active owners and fresh effective resources, admits only
a fitting worker count, and records the immutable grant. Independent matching partitions
run in bounded waves and are rechecked at boundaries. A full ordered result is returned
only on success. Cancellation or failure waits for running threads to finish before
releasing the reservation. No evidence or research authority is written by the coordinator.

- `ResourceRequest` and `ResourceGrant` are frozen/slotted, with bounded positive values.
  Requested method and input scope belong to the caller; granting fewer workers never
  changes the algorithm or drops partitions.
- The ledger lives at the application-controlled private state location
  `resource-coordination/reservations.sqlite3`. It holds only ephemeral tokens, owner
  PID/start time, worker count and CPU/memory estimates. It is not the research SQLite
  database or a DuckDB projection and has no user text, source identities or media paths.
  It is local execution bookkeeping and must not be copied as portable research.
- A short `BEGIN IMMEDIATE` transaction serializes admission across same-user processes
  sharing this local ledger. Current available memory and effective CPU counts, existing
  reservations and configured planner ceilings constrain the next grant. Failure to fit
  or access the database is explicit; no uncoordinated fallback. The SQLite busy timeout
  is bounded, not a FIFO fairness guarantee or an indefinitely waiting queue.
- Reservations contain PID plus observed process creation time, not just PID. Only a
  definitively gone/reused owner is reclaimed; access-denied/uncertain owner remains
  reserved. Use this only for in-process work that cannot outlive that process. Do not
  share the ledger across different hosts/PID namespaces or remove/replace it while
  participants are active. Future supervised child-process adapters require a separate
  lifetime contract. Unsupported schema/corrupt ledger is refused rather than reset.
- The matching executor accepts up to 10,000 partitions per call and at most 64 workers
  per grant; caller supplies a conservative shared memory estimate including all input
  references, intermediate aggregations, and retained results and a per-worker estimate
  including native threads. One bounded wave is submitted at a time. Running workers
  must be side-effect-free, have bounded execution time and not share unsafe database
  connections; cancellation is cooperative between waves, not a promise to kill a
  blocking native call. Return is all-or-nothing, with no durable result published here.
- Before each wave and final return, re-read the ledger and recheck current available
  resources. If aggregate estimates no longer fit, abandon the incomplete batch rather
  than report full coverage. The conservative memory calculation can double-count live
  allocations; smaller partitions or a later explicit retry are preferable to oversubscription.
  These are admitted estimates, **not OS-enforced RSS/thread limits**, runtime isolation,
  whole-machine scheduling, or real-time foreground guarantees.

The code provides threaded overlap suitable for I/O or GIL-releasing native matching.
It does not claim that pure Python CPU-bound text matching speeds up through threads.
A process-worker version must separately establish parent/child supervision, crash
recovery, serialization and measured resource policy before admission. Existing lexical
and hybrid retrieval ranking, semantic embedding, transcription, and DuckDB handles are
unchanged. They are not yet consumers of the ledger, so it cannot claim aggregate
enforcement across all workloads. Subsequent narrow integrations must qualify real per-job
peak costs and lifecycle, avoid nested thread oversubscription and keep foreground
search/notes responsive before turning on any parallelism by default.

## Hubness and overlinking — candidate policy for future analysis

Do not confuse genuine topical centrality (an actual research subject), lexical ubiquity
(a common term in the corpus) and geometric vector hubness. The latter concerns uneven
k-nearest-neighbor occurrence; see [Radovanović, Nanopoulos and Ivanović, 2010](https://jmlr.org/papers/v11/radovanovic10a.html).
These can coexist but are not interchangeable. The current retrieval ranker already
uses BM25-style IDF and reciprocal-rank fusion; this does not establish hubness control
for semantic retrieval or new candidate relationship graphs.

Prioritize bounded candidate generation, not exhaustive all-pairs matching:

1. Scope evidence by source, language, participant/cohort and user question before
   blocking. Preserve exact lexical occurrences and abbreviated/ambiguous senses;
   document frequency, dispersion, per-cohort denominators and minimum support
   distinguish frequent terms from useful associations without deleting genuine hubs.
2. Generate sparse candidates using lexical/alias blocks, bounded windows and term
   support; keep a bounded top-k per method/node with stable ties. Dedupe overlapping
   evidence and independent source identities rather than treating repeated chunks as
   independent corroboration. A graph edge is a labelled candidate, not a fact.
3. Evaluate reciprocal/mutual nearest-neighbor candidate filtering, hub-aware local
   similarity normalization, result diversification and inbound-degree containment.
   A top-k outbound cap alone does not bound inbound degree. Preserve raw counts,
   exact matches and human-authored links; optional candidate pruning is explicit,
   method-versioned and distinguishable from citation verification.
4. Measure k-occurrence counts/distribution/skew and top-hub share, inbound/outbound
   degree distributions, candidate reduction, evidence-level precision/recall and
   coverage before/after. Use known relevant passages, common-domain-term cases,
   ambiguous polysemes/acronyms, genuinely central concepts and unequal corpora.
   A good reduction in hub degree is not success if relevant evidence is lost.
5. Keep method, scope, model/profile (if any), threshold, tie-break and any coverage
   reduction in derived result provenance. No automatic identity merging, claim or
   code promotion; a verified evidence locator and explicit human review are required.

No hubness suppression, automatic link generation or changes to retrieval scores are
implemented in this coordinator slice. Qualify methods on realistic synthetic/licensed
corpora and report failure cases rather than assert a universal threshold.

## Qualification and remaining work

Focused tests cover immutable/bounded requests, exact resource ceilings, competing
coordinators, a real separate process holding a lease, crash/PID-reuse recovery,
ambiguous ownership, version/corruption refusal, budget changes, worker overlap,
stable outputs, cancellation and exception cleanup. The dedicated qualification workflow
loads and compares declared public types with Griffe (new modules establish their
baseline) and mutates admission, lifecycle and matching decisions using Poodle.
Review surviving load-bearing mutations. Normal dependency/security gates still apply.

Representative 8 GiB CPU-only and larger devices, foreground responsiveness and real
corpus/RSS benchmarks, per-method costs and concurrency/pressure adapters for other
existing workloads, resumable partitions, disk admission and any cross-process worker
supervision remain explicit future qualification. No release gate is waived.
