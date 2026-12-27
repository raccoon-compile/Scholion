# Portable project backups

This describes #323 with the #324 glossary-history extension on the unreleased source-build stack. See the [integration record](development/feature-integration-2026-12-26.md). The desktop does not yet expose archive creation or restoration.

Scholion's portable project format preserves authoritative research rather than a
machine-specific installation. The first version is an offline CLI workflow;
it restores into a new workspace and does not merge workspaces.

## Create and verify a backup

Close the desktop app and stop active processing while backing up. The research
database is captured as a consistent SQLite snapshot (including committed WAL
pages), but other evidence files and speaker labels are separate stores. Refresh
the library before backup if its canonical evidence has changed.

```sh
scholion project backup /existing/private-folder/research.zip
scholion project verify /existing/private-folder/research.zip
```

To include selected original recordings or a historical canonical generation
that was moved from its recorded path:

```sh
scholion project backup /existing/private-folder/research.zip \
  --media /recordings/interview.wav \
  --historical /evidence/previous-generation.json
```

Repeat the options for additional files. Original recordings are **opt-in**:
each included file must match the source digest and size in canonical evidence.
Verification reports included and missing original source identities; missing
original media does not invalidate a transcript-only backup. Playback requires
the corresponding original recording. If a note, historical anchor, notebook
reference, or speaker label needs a canonical generation that cannot be found,
backup fails rather than silently losing that evidence. Supply the exact
historical bytes, not a newly generated transcript.

The archive includes:

- Current canonical transcript files discovered by the library, including
  indexed external canonical files; exact historical generations retained for
  research or supplied explicitly.
- Notes, tags, collections, saved searches, anchor history, notebook revisions
  and references, speaker display labels, and every retained reviewed glossary
  revision (including older definitions and empty revisions).
- Selected matching original recordings, if requested.
- A versioned manifest with sizes, SHA-256 receipts and current/historical
  classifications.

Indexes, semantic vectors, caches, model downloads, subtitle/publication
exports, local directory grants, settings and unfinished processing jobs are
not backup authority. Rebuild them or configure them locally as appropriate.

## Restore to a clean workspace

Use the `manifest_sha256` from a successful verification:

```sh
scholion project restore /existing/private-folder/research.zip \
  /existing/private-folder/restored-research --manifest-sha256 YOUR_MANIFEST_SHA256

scholion --project /existing/private-folder/restored-research library rebuild
```

The destination must not exist and its parent must exist. Restore rechecks
the whole archive, including evidence identities, database integrity and
historical citations, before publishing the new workspace. Research identities
and notebook and glossary revision history are preserved; canonical and included
recording paths are rebound to their restored locations. Glossary payloads and
their document/language scopes remain byte-for-byte unchanged. A glossary scope
can refer to a recording that was removed from the library; that identity stays
in the glossary rather than being broadened or silently rewritten. Omitted originals are not
silently rebound to old machine-local paths. Open the restored workspace with
the global `--project` option on subsequent CLI commands. To back it up again,
explicitly select any original recordings you still want included.

## Format and trust boundary

Version 1 uses a non-compressed ZIP with a closed manifest and content-addressed
member paths. It rejects unexpected members, duplicates, symlinks, unsupported
schema versions, modified payloads, and incompatible SQLite schema objects.
All glossary revisions are checked in order, including their bounded canonical
JSON payloads. A missing revision or invalid historical definition rejects backup,
verification and restore, even if the latest revision is valid.
Limits are 20,000 members, 64 GiB of payload, 2 GiB for research SQLite,
256 MiB per canonical transcript, and 16 MiB each for the manifest and labels.
Verification and restore need sufficient private temporary disk space.
Backup publication requires a filesystem that supports hard links; no existing
archive is overwritten. Use a local filesystem and a private destination
directory not shared with untrusted writers.

This is an integrity check, not a signature or proof of authorship. Treat an
untrusted archive as untrusted evidence even after successful verification.
Archives contain private research and may retain private paths embedded in
original canonical evidence and in the database snapshot. They are not
anonymized or encrypted. Keep them in protected storage and do not distribute
them without reviewing their contents.
