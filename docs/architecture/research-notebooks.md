# Research notebooks: first authority slice

Status: first implementation for #308, merged via PR #313 but not released or fully qualified, part of the Living Research Dossiers direction (#312). This is not a complete dossier, academic citation manager, or portable research bundle.

![Notebook authority revision and reference verification diagram](../diagrams/generated/notebook-authority.svg)

[Diagram source (Mermaid)](../diagrams/src/notebook-authority.mmd)

Text fallback: the desktop/CLI sends bounded document and revision intent to NotebookService. An explicit note attachment resolves and verifies its exact evidence anchor before a transaction inserts both a new revision and immutable reference; the expected head prevents lost updates. Independent later verification checks the original canonical generation, distinguishing current, historical and unavailable/invalid status. Plain-text publication is derived and not backup. Existing research-note projections remain separate.

## Authority and compatibility

- The existing private research SQLite database is the authority. The notebook extension has its own schema version (1), three tables, and transactional initialization. It does not reset the core schema, alter notes, or write to the disposable research projection outbox. An incomplete or unknown extension is rejected rather than recreated.
- Notebook text is independent of evidence. The immutable revision contract comprises an identity, revision number, title, body, save time, and tuple of evidence references. Every write creates a new revision. A compare-and-set on the expected head inside a SQLite immediate transaction rejects stale writers. The reference and its introducing revision commit together.
- A reference is a snapshot of an existing research note's exact evidence anchor (source and canonical hashes, canonical segment IDs, and selected time range) and the verified complete result-segment text. The note's expected update time is required when attaching. The client cannot supply a citation's text, hashes or paths as authority. Reanchoring or deleting the original note cannot silently change the notebook reference. A later edit inherits all previous references.
- Verification resolves the original canonical generation again, validates the evidence and compares its segment text. Current, historical, and unavailable/invalid are distinct outcomes. An unavailable reference preserves the saved historical text; it must not be treated as presently verified. Notebook reads and exports do not grant direct media playback authority.
- CLI and desktop response serialization allowlist public notebook fields and exclude internal filesystem paths. The plain-text export is a publication containing private user text and evidence, not automatic anonymization, a backup, or a formal citation style.

## Use

Built-in templates are a stateless catalog of editable plain-text starters. The desktop may insert one only while a new draft body is empty; the CLI selects a starter by a closed template ID. Neither stores a template ID, changes notebook tables, nor changes evidence references or export formats.

In Research → Research notebooks, open notebooks, create a title and text, save a revision, select an existing evidence note to attach, and verify the reference. Browse prior revisions read-only. The text export can be copied manually. The CLI supports equivalent operations under `scholion library notebooks --help`; `export-text NOTEBOOK_ID --revision N` may be redirected to a file.

For this slice, the body limit is 16,000 characters (including headroom for worst-case JSON escapes under the desktop's 128 KiB request limit), title 200, reference text 50,000, and at most 100 evidence references per notebook. Desktop list and history show the newest 50 items; CLI accepts a limit up to 200. Historical revisions remain addressable individually by CLI. No network, external models, plugin runtime, or extra database service is required.

## Qualification

The immutable Python contracts are frozen dataclasses. Explicit schema/authority tests exercise existing-database migration, read-only historical revisions, write conflicts, concurrent writers, failed reference insertion rollback, unsupported schema, cross-notebook isolation, note reanchoring, missing or altered canonical evidence, and CLI/desktop boundaries. The notebook protocol rejects undeclared parameters and coercion of revision numbers.

Griffe is a locked development-only tool. The Quality workflow checks the declared evidence and notebook modules for API breakage against the PR base. The initial notebook contract established its comparison baseline when #313 merged. Griffe complements contract tests, strict typing and lint; it does not establish behavioral correctness or prove a design is good.

Notebook Mutation Qualification uses the existing locked Poodle engine and the repository's mutation Hypothesis profile with an explicit isolated-trial source path and focused notebook tests. The #313 exact-head run detected 396 of 507 mutants (78.1%); 111 survived. The merge was explicitly authorized with survivor review and other qualification outstanding; a mutation score alone does not establish release readiness. The Pillow 13.0.0 audit blocker, cancelled macOS public-media acceptance, and skipped downstream quality jobs remain open.

## Explicitly deferred

- Notebook reference removal, notebook deletion, revision diff/restore, rich editing, custom template management and formal citation styles.
- Direct navigation/playback from notebook references, source selection without an existing note, and retention/custody plan integration. An explicit canonical deletion can render a notebook reference unavailable; the saved quote is durable private research and is not silently deleted by the note deletion flow. This retention interaction requires explicit review before promoting notebooks as generally available.
- Portable backup/import (#307), plugin integrations, pagination and large-document support. A text export does not address those requirements.
