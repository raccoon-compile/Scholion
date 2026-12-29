# Research notebooks

**Development status:** first implementation slice merged into main via PR #313 (#308), not a released or fully qualified capability. Part of [Living Research Dossiers](architecture/research-dossiers.md) (#312).

A notebook is a private place to write observations, field notes, questions, journal entries or a draft essay without requiring a source recording, a transcription model, or even a transcript. It is distinct from an [evidence note](research-notes.md), which always points to a verified canonical passage.

## Write and revise

1. In a desktop source build containing the notebook slice, open **Research → Research notebooks → Open notebooks**.
2. Select **New notebook**. Optionally select a built-in notebook template and choose **Use template** while the body is empty. Templates (field diary, reflexive journal, method memo, lecture notes, literature notes, essay outline) insert editable plain text; they never overwrite existing writing. Enter a title, edit the text and select **Save revision**. The saved text is owned by the notebook, not tied to the template.
3. Reopen a notebook and save more revisions as your writing develops. Prior revisions are read-only; selecting another notebook or revision requires saving or explicitly discarding pending edits.
4. When the source evidence matters, first create an evidence note from the verified Evidence reader. In the current notebook, select that note and choose **Attach verified evidence**. This creates another immutable revision.

There is no model inference, external account or hosted service required for these operations. An unsaved draft is not durable; save your work before leaving Research or closing Scholion.

## What an evidence reference means

The application verifies the original note's anchor, then stores its exact document identity, source and canonical hashes, canonical segment IDs, selected time range, and complete verified result-segment text. The selected time span may be narrower than the stored complete segment text. The displayed quote is not proof that every word falls inside the selected interval. Attaching a note does not insert its mutable prose as canonical evidence.

A later modification, explicit re-anchor or deletion of the note cannot change the captured notebook reference. Select **Verify reference** to check the exact generation again:

| Status | Meaning |
|---|---|
| Current canonical evidence verified | The captured evidence still matches and is the current indexed generation. |
| Earlier canonical evidence verified | The original generation still verifies, although it is not the current indexed generation. |
| Evidence unavailable or invalid | The original evidence cannot be verified. The saved text remains readable as a historical snapshot, not presently verified evidence. |

Source playback and direct navigation from notebook references are not implemented in this slice. Verification is canonical evidence verification, not an assertion that the speaker's claims are true or a new authorization to play the source recording.

## Publish text

Select **Prepare text export**, then copy the prepared text manually. The export includes notebook title/revision, body and evidence references with their verification status and stable evidence identifiers. It is a derived publication, not an authoritative backup, a formal citation style, or an anonymization feature. It may contain sensitive research. Keep it local unless deliberately sharing it.

## CLI

The equivalent local commands return JSON except for the text export. Start with:

```bash
scholion library notebooks --help
scholion library notebooks templates
scholion library notebooks create "Field diary" --template field-diary
# Or begin without a template:
scholion library notebooks create "Observation" --body "First observation"
scholion library notebooks list
scholion library notebooks read NOTEBOOK_ID
scholion library notebooks save NOTEBOOK_ID --expected-revision 1 \
  --title "Field diary" --body "Revised observation"
scholion library notebooks history NOTEBOOK_ID
scholion library notebooks read NOTEBOOK_ID --revision 1
scholion library notebooks export-text NOTEBOOK_ID --revision 1 > field-diary.txt
```

For attaching verified evidence, obtain a real note ID and its observed update timestamp. Use `cite-note NOTEBOOK_ID NOTE_ID --expected-revision N --expected-note-updated-at TIMESTAMP`, then `verify-reference NOTEBOOK_ID REFERENCE_ID --revision N`. A stale version is rejected; refresh and compare before retrying. Use ordinary shell quoting for IDs, text and timestamps. Do not put sensitive research on a shared shell or in its command history.

## Current boundaries

- Plain-text editing; 200 characters per title, 16,000 per body, 50,000 per captured reference and at most 100 references per notebook. The desktop shows the latest 50 notebooks/revisions; CLI list/history support a limit up to 200 and known historical revisions can be read directly.
- No notebook deletion, reference removal, rich text, formal citation styles, tags/collections on notebooks, corpus search of notebook prose or custom template management yet.
- Notebook records are local SQLite authority, not browser state or the DuckDB note projection. Canonical deletion may leave a historical reference unavailable; existing note deletion and retention plans do not erase notebook snapshots. Do not use these as a complete notebook data-removal mechanism.
- Backup and portable restore are tracked separately in #307. A plain-text export cannot recover immutable revision history.

For the implementation and qualification boundaries, see [notebook authority](architecture/research-notebooks.md), [durable research architecture](architecture/research-state.md) and [the active research roadmap](post-mvp-roadmap.md).
