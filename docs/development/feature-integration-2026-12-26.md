# Feature integration and qualification — December 26, 2026

Point-in-time maintainer record, not a live status dashboard. The source-build
documentation update is based on the exact #325 head below, descended from #324
and #323. All six PRs were open when checked; #315, #324 and #325 were drafts.
The main branch and production release are not equivalent to this feature stack.
Qualification must be repeated against the eventual integration head.

## Scope and authority

| PR | Implemented candidate scope | Deliberate limits |
|---|---|---|
| [#315](https://github.com/raccoon-compile/Scholion/pull/315) | [Shared resource coordination](https://github.com/raccoon-compile/Scholion/blob/4456781b41a9997ddc4b181c69fc90fb94f7078a/docs/architecture/resource-coordination.md): same-user private disposable SQLite lease ledger; inspector/planner-based reservations and bounded matching waves | Separate branch; not wired into transcription, retrieval or corpus analytics. No automatic parallelism or demonstrated hardware throughput guarantee. Consolidated dependency changes still require security qualification. |
| [#320](https://github.com/raccoon-compile/Scholion/pull/320) | [Library rebuild retention](https://github.com/raccoon-compile/Scholion/blob/7fe8251076fbbc53ff69d9f62c46c3f562b1949c/docs/architecture/library-lifecycle.md): lexical and semantic full rebuild retain still-present tracked external canonical paths | Separate branch. Missing paths are omitted, malformed inputs fail before replacement, conflicting IDs rejected; supply paths again for newly introduced files or recovery of a missing index. |
| [#322](https://github.com/raccoon-compile/Scholion/pull/322) | [Sampled visual context](https://github.com/raccoon-compile/Scholion/blob/92a10443e29f2a68ecc718dc2a40670c42a0f8f5/docs/visual-evidence.md): explicit CLI build/at/clear, read-only evidence UI, cached FFmpeg frames and verified manifest | Separate branch; one audio/video stream, actual frame PTS aligned to selected audio start, approximate visual context not exact playback. Private disposable cache; no automatic extraction. |
| [#323](https://github.com/raccoon-compile/Scholion/pull/323) | [Portable project CLI](../portable-projects.md): create/verify/restore, consistent SQLite snapshot, exact canonical evidence, opt-in originals | Fresh workspace only; no implicit merge, encryption, desktop archive UI or requirement for derived indexes. |
| [#324](https://github.com/raccoon-compile/Scholion/pull/324) | [Local corpus analysis and glossary](../corpus-analysis.md): terms/dispersion, KWIC, explicit abbreviation cues and bounded character alignment, literal alias mentions, desktop form and revisioned SQLite glossary, portable preservation and exact evidence navigation | Explicit EN/FR/ES/DE spoken cues plus parenthetical fallback; no general multilingual or semantic disambiguation claim. One workspace glossary, no evidence-linked acceptance or automatic glossary writes. |
| [#325](https://github.com/raccoon-compile/Scholion/pull/325) | [Statistical corpus exploration](../corpus-analysis.md#statistical-corpus-exploration): adjacent ordered logDice, disjoint focus/reference unigram G², raw rates and smoothed log ratio; evidence on each applicable side | Fixed scope/work ceilings; no adaptive scheduling, automatic models, TF-IDF or new extension; exploratory association and contrast, not hypothesis testing or causal inference. |

## Exact-head hosted qualification

These are observed workflow outcomes. A workflow success is not a release
authorization; skipped dependent jobs are not passes. Follow links for jobs,
attempts, timestamps and artifacts.

| PR | Head | Workflows at time of review |
|---|---|---|
| [#315](https://github.com/raccoon-compile/Scholion/pull/315) | [`4456781b41a9`](https://github.com/raccoon-compile/Scholion/commit/4456781b41a9997ddc4b181c69fc90fb94f7078a) | [Resource Coordination Qualification](https://github.com/raccoon-compile/Scholion/actions/runs/51251776713): success; [Acceptance](https://github.com/raccoon-compile/Scholion/actions/runs/51251776731): success; [Quality](https://github.com/raccoon-compile/Scholion/actions/runs/51251776815): failure; [Security](https://github.com/raccoon-compile/Scholion/actions/runs/51251776703): failure; [Release Qualification](https://github.com/raccoon-compile/Scholion/actions/runs/51251776738): success |
| [#320](https://github.com/raccoon-compile/Scholion/pull/320) | [`7fe8251076fb`](https://github.com/raccoon-compile/Scholion/commit/7fe8251076fbbc53ff69d9f62c46c3f562b1949c) | [Quality](https://github.com/raccoon-compile/Scholion/actions/runs/51518642442): failure; [Release Qualification](https://github.com/raccoon-compile/Scholion/actions/runs/51518642433): success |
| [#322](https://github.com/raccoon-compile/Scholion/pull/322) | [`92a10443e29f`](https://github.com/raccoon-compile/Scholion/commit/92a10443e29f2a68ecc718dc2a40670c42a0f8f5) | [Acceptance](https://github.com/raccoon-compile/Scholion/actions/runs/51885546714): success; [Release Qualification](https://github.com/raccoon-compile/Scholion/actions/runs/51885546647): success; [Quality](https://github.com/raccoon-compile/Scholion/actions/runs/51885546691): failure |
| [#323](https://github.com/raccoon-compile/Scholion/pull/323) | [`7db47c233cb3`](https://github.com/raccoon-compile/Scholion/commit/7db47c233cb38489ccfc6279e2c84c5044347fe7) | [Release Qualification](https://github.com/raccoon-compile/Scholion/actions/runs/51920944728): success; [Quality](https://github.com/raccoon-compile/Scholion/actions/runs/51920944721): failure; [Acceptance](https://github.com/raccoon-compile/Scholion/actions/runs/51920944725): success |
| [#324](https://github.com/raccoon-compile/Scholion/pull/324) | [`167bd12464f1`](https://github.com/raccoon-compile/Scholion/commit/167bd12464f14fbd3f8b34b5eb72690011256bd6) | [Quality](https://github.com/raccoon-compile/Scholion/actions/runs/52029800512): failure; [Corpus Analysis Qualification](https://github.com/raccoon-compile/Scholion/actions/runs/52029800522): success; [Acceptance](https://github.com/raccoon-compile/Scholion/actions/runs/52029800600): success; [Release Qualification](https://github.com/raccoon-compile/Scholion/actions/runs/52029800596): success |
| [#325](https://github.com/raccoon-compile/Scholion/pull/325) | [`0e46ab69781d`](https://github.com/raccoon-compile/Scholion/commit/0e46ab69781d3e9f66db5b60072551b5682bd245) | [Quality](https://github.com/raccoon-compile/Scholion/actions/runs/52047814399): failure; [Release Qualification](https://github.com/raccoon-compile/Scholion/actions/runs/52047814351): success; [Corpus Analysis Qualification](https://github.com/raccoon-compile/Scholion/actions/runs/52047814395): success |

Every listed head fails Quality → `static` → **Audit locked runtime
dependencies**. On #325 the [job log](https://github.com/raccoon-compile/Scholion/actions/runs/52047814399/job/160931484033)
identifies Pillow 13.0.0, CVE-2026-137940. Track remediation in
[#321](https://github.com/raccoon-compile/Scholion/issues/321); do not infer
security acceptance from a CVSS cutoff. #315 also fails the complete Python
dependency audit and OSV cross-ecosystem audit. Platform smoke, browser
Playwright and aggregate Quality jobs were skipped on these heads after
the static failure. Native Tauri, frontend static/lint, Rust policy/lint,
workflow hygiene, product identity and Mermaid documentation jobs passed
on these heads. No acceptance run was observed for #320 or #325 under the
pull-request event; that is not a pass or a failure.

The #324/#325 dedicated corpus qualification workflows succeeded. Dedicated
mutation and resource qualification are method-specific evidence: the
[workflow artifacts and logs](https://github.com/raccoon-compile/Scholion/actions/runs/52047814395)
are authoritative for the latest run, including survivors and timeouts.
Do not promote based on a mutation percentage alone. Full integration,
dependency remediation, survivor review and representative-device testing
remain separate decisions.

## Sequence and regression ownership

- Preserve existing qualified heads: the documentation-only follow-up is
  based on #325 rather than rebasing or altering the code branches.
- The portable schema/restore changes (#323) precede the glossary extension
  (#324), then the statistical facet (#325). Independent #315, #320 and #322
  must be integrated against their appropriate base and requalified.
- Keep immutable canonical evidence and durable human state separate from
  rebuildable reports, visual caches, retrieval projections and resource leases.
  Verify backup of new authority before adding durable research types.
- Preserve prior dated audit and qualification records. The live issue and PR
  checks, not this dated page, determine subsequent merge readiness.
- No scope or gate under #175 changes; no released binary is implied.
