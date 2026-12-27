# Getting started with Scholion 💃

This is the **use-the-thing** guide.

Scholion is a private, local-first workspace for recorded evidence. You do not need to understand CUDA, DuckDB, SQLite, model revisions, signatures, or desktop IPC to use it. Python owns application/evidence decisions so the desktop can speak in recordings, transcripts, speakers, searches, notes, playback, storage, updates, and evidence.

Scholion is still pre-production. There is no public production installer yet, so the supported path remains a source/developer checkout while the release milestone completes Windows platform signing, the documented macOS open-source trust path, native update activation, representative-device qualification, and final publication.

This documentation describes the unreleased source-build stack (#323 → #324 → #325), not the current main branch or a production release. The [integration record](development/feature-integration-2026-12-26.md) tracks readiness.

## Pick the smallest setup

| Goal | First command after cloning | You do not need yet |
|---|---|---|
| inspect/click the frontend with fake local data | `cd frontend && npm ci && npm run dev:mock` | Python backend, Rust, FFmpeg, model |
| run the native desktop window | bootstrap repository Python, follow desktop prerequisites, run `npm run tauri dev` | transcription model until processing media |
| use the Python CLI / process recordings | `python3.12 scripts/bootstrap_python.py` | frontend tooling unless you want the GUI |

The repository bootstrap installs Scholion's pinned `uv` into `.tools/uv` and uses it to create/synchronize `.venv`. A system-wide `uv` installation is not required. See **[Project-local developer toolchain](development/project-local-toolchain.md)** and **[Desktop source-build troubleshooting](development/troubleshooting.md)**.

## Frontend-only mock path

```bash
git clone https://github.com/raccoon-compile/Scholion.git
cd Scholion/frontend
npm ci
npm run doctor:desktop -- --mode=mock
npm run dev:mock
```

`dev:mock` intentionally uses fake local data. Plain `npm run dev` in a browser shows a development-mode explanation rather than pretending the browser has Tauri/Python filesystem authority.

## Native desktop path

Read **[Desktop development prerequisites](development/desktop-development.md)** before the first native build. On a prepared Linux/macOS machine:

```bash
cd Scholion
python3.12 scripts/bootstrap_python.py
cd frontend
npm ci
npm run doctor:desktop
npm run tauri dev
```

On Windows, use `py -3.12 scripts\bootstrap_python.py`; the project-local toolchain guide includes the PowerShell variants.

The debug Tauri host prefers the repository `.venv` for local backend calls. Normally you should not set `SCHOLION_PYTHON` yourself. If you do need an override, preserve the `.venv` launcher path.

## Help is built into the desktop

The sidebar offers **How this screen works** for the active workspace and **How Scholion works** for the overall evidence model. Evidence, Playback, Transcript tools, multi-track preflight, Storage, and Updates add local explanation where their semantics become unusual.

Those explanations are presentation only. They do not recreate backend policy in React. See **[In-app guidance](in-app-guidance.md)**.

## 1. Add or remember recordings

Use **Add evidence** to select recordings, existing transcript JSON, or folders you want Scholion to remember. Remembered locations are explicit permissions, not media custody.

Recording discovery does not itself hash, probe, copy, or transcribe candidates. Manual processing remains the default unless you explicitly choose a different processing policy.

## 2. Process a recording

Choose **Processing**. The current control loop includes:

- machine/resource readiness;
- managed model state;
- outcome-oriented processing profile;
- backend preflight before execution;
- explicit embedded-audio-track confirmation when a source contains more than one audio stream;
- optional deterministic enhancement;
- optional anonymous diarization with automatic, exact, or bounded speaker-count guidance;
- derived publication intent;
- supervised local start/cancel;
- durable job progress/state;
- checkpoint resume versus fresh retry; and
- private execution-state discard that does not delete source media, canonical transcript evidence, or research.

Transcription models download only when you choose. After installation they stay on this computer in Scholion's private app storage, so transcription can run offline.

Scholion has two distinct model-trust layers. Provider/local custody records the immutable revision received and revalidates the managed snapshot. Project policy trust requires the exact approved revision plus complete file-set/size/SHA-256 verification before new-job admission. The reviewed first-release `tiny`, `small`, and `medium` policy is now bundled and production-shaped package qualification has proved that enforcement path end to end. See **[Production trust inputs](security/production-trust-inputs.md)**.

For a normal single-track recording, there is no track choice to make. If preflight finds several embedded audio tracks, Processing Center shows bounded source-declared metadata and keeps **Start local transcription** disabled until you choose one. Scholion then sends that exact index back to Python and re-runs preflight before enabling Start.

When **Label speakers automatically** is enabled, leave **How many speakers?** on **Let Scholion estimate** if you do not know. If you already know there are exactly two, six, or another number of participants, choose the exact-count option and provide that fact. If you only know roughly, provide a minimum and maximum. This removes an unnecessary counting problem from the diarizer, but it does not turn probabilistic speaker attribution into certainty. Difficult overlap, similar voices, noise, or poor microphones may still need human correction later.

Those source labels and speaker-count hints are user intent, not Scholion identity claims. See **[Processing Center](architecture/processing-center.md)**, **[Anonymous speaker diarization](architecture/diarization.md)**, and **[Audio tracks](audio-tracks.md)**.

## 3. Process from the CLI when useful

```bash
python3.12 scripts/bootstrap_python.py
source .venv/bin/activate
scholion init
scholion doctor
scholion models recommend
scholion models install small
scholion transcribe interview.m4a --dry-run
scholion transcribe interview.m4a
```

For a file with several embedded audio tracks, bind an exact FFmpeg stream index:

```bash
scholion transcribe meeting.mkv --audio-stream 3 --dry-run
scholion transcribe meeting.mkv --audio-stream 3
```

An unavailable or non-audio index fails instead of silently falling back. The selected stream is preserved in canonical source provenance and restored on checkpoint resume.

For anonymous speaker labeling, let Community-1 estimate the speaker count or supply knowledge you already have:

```bash
scholion transcribe interview.m4a --diarize
scholion transcribe interview.m4a --diarize --speakers 2
scholion transcribe focus-group.m4a --diarize --min-speakers 4 --max-speakers 7
```

Exact and bounded speaker-count guidance are alternatives. They constrain anonymous speaker grouping; they do not identify people by name.

Publication views can be requested with:

```bash
scholion transcribe interview.m4a --export txt --export srt --export vtt
```

Resume a validated interrupted job with:

```bash
scholion transcribe interview.m4a --resume JOB_ID
```

Resume rechecks source identity and current resource admission rather than silently changing the original execution contract.

## 4. Search the Library

```bash
scholion library rebuild
scholion library refresh
scholion library search "housing insecurity"
scholion library find "housing affordability" --context-segments 1
```

In the desktop **Library**, search transcripts, notes, tags, and collections. A transcript result can open either **Open transcript passage** for exact verified context/playback or **Transcript tools** for transcript/speaker management on that exact canonical generation.

## 5. Play the verified source

Open a transcript passage and choose **Prepare playback**.

Scholion does not hand the recording path to React. The request carries only the exact transcript generation and current source-relative cursor. Python re-verifies canonical bytes, original source fingerprint, duration bounds, and selected audio stream. Rust opens only that approved file and gives the webview an opaque local media session.

Playback is refused when the source is missing/changed, the transcript view is stale, the coordinate is invalid, or a multi-track source cannot yet be proven to render the same embedded stream that produced the transcript. This restriction does not prevent multi-track transcription.

See **[Verified native playback](native-playback.md)**.

## 6. Use transcript and speaker tools

From a transcript result, choose **Transcript tools**. Scholion verifies `(document_id, canonical_sha256)` before returning details or accepting mutations.

The panel can show generation identity, duration/language/segment/speaker summary, source availability, selected-stream/provenance details, anonymous speaker refs with optional human display names, overlap-aware speaker transcript, and post-hoc TXT/SRT/WebVTT publication.

Speaker names never replace anonymous evidence refs. Stale generations are refused rather than silently mutated. See **[Transcript and speaker tools](transcript-tools.md)** and **[Give the anonymous speakers names](speaker-names.md)**.

## 7. Keep durable research

Notes, tags, collections, anchors, and saved searches are authoritative local user state.

```bash
scholion library notes add JOB_ID segment-000042 \
  --body "Compare this with the 2024 survey." \
  --tag methodology \
  --collection "Chapter 3"
```

Saved searches persist question intent rather than frozen result snapshots. Research can reopen the exact older canonical generation cited by a durable note. See **[Research search](research-search.md)** and **[Research notes](research-notes.md)**.

### Explore language and compare recordings without models

1. Open **Research → Corpus analysis and glossary** and select indexed transcripts.
2. Choose term frequency, KWIC (keyword in context), abbreviation candidates, adjacent collocations (logDice), or keyness. Optional segment-language filters restrict eligibility; unknown language does not match an explicit filter.
3. For keyness, choose non-overlapping focus and reference sets. Inspect counts and per-1,000 token rates alongside the scores; differently sized sets are not automatically comparable.
4. Add known short forms, definitions, optional aliases (one per line), language and transcript scope in the glossary editor. Save explicitly; no JSON or external model is required. Glossary matches suggest possible meanings, not confirmed expansions.
5. Open a representative result to verify its original canonical span. If the evidence supports a research observation, record it through the existing note workflow; analysis does not automatically save findings or rewrite a transcript.

See [Local corpus analysis](corpus-analysis.md) for method details, supported spoken cues, CLI reproduction of glossary revisions and fixed scope limits.

## 8. Review storage and retention deliberately

Choose **Storage** to inspect backend-planned custody changes before anything destructive occurs. The desktop previews requested/effective scopes, concrete actions, preserved-note/affected-saved-search counts, and plan-bound confirmation. Source recording deletion requires its own scope and second acknowledgment.

Retention is narrower: it previews old private processing workspaces, excludes running jobs, and marks failed/interrupted candidates whose resume capability would be lost. It does not age-delete canonical transcripts, source recordings, published transcripts, human research, or lightweight lifecycle manifests.

For a portable copy of authoritative research, see **[Portable project backups](portable-projects.md)**. The initial backup/verify/restore commands are CLI only; restore creates a fresh workspace, not a merge. Recordings are opt-in and archives are not encrypted.

See **[Storage and lifecycle controls](storage-lifecycle.md)**.

## 9. Check application update state

Choose **Updates**.

Current repository code supports:

- **Update checking is off** for a source/development build with no production verifier;
- **Never checked** before a manual request;
- explicit **Checking**, **Up to date**, and **Trusted update available** states;
- **Download and verify** staging only after trusted signed metadata authorizes the platform artifact; and
- bounded failure that does not block local evidence work.

The first-release update endpoint is fixed by application policy. React cannot submit a URL, path, header, executable command, or installer argument. Metadata must pass signature, publication/expiry, stable-channel, platform, anti-rollback, and same-sequence equivocation checks. Staged bytes must match the signed size/SHA-256 exactly.

A staged package is **not installed**. The strict native verifier, real production public-key/model policy, production-key signed fixture, and production-shaped Windows/macOS qualification are complete. What remains is Windows platform signing plus macOS open-source distribution qualification, native activation of an already trusted staged candidate, representative-device qualification, and final publication. The macOS release is intentionally planned without Apple Developer ID notarization unless that paid platform service becomes funded.

A manual update check is network activity. GitHub/CDN can observe ordinary connection metadata such as IP address and request time. Scholion sends no installation ID, recordings/transcripts/research content, hardware/model inventory, or behavioral telemetry.

See **[Signed update and model trust channel](security/update-model-trust.md)** and **[Production trust inputs](security/production-trust-inputs.md)**.

## 10. Change the appearance

The header has one **Theme** dropdown with Archive, Midnight, Paper, Moss, Plum, Ember, Pride, and Monochrome. The choice is local presentation preference only. All eight skins use one semantic text/control/focus contract and one registry-driven contrast/a11y matrix.

See **[Desktop themes and accessibility](development/desktop-accessibility.md)**.

## 11. Know the trust boundary

The desktop WebView does not receive arbitrary SQL, shell, subprocess, database, raw canonical/source filesystem, update-network, or installer authority.

Ordinary bounded desktop calls share one fixed-command protocol helper and one capability-blind Python host transport. Transcript tools, lifecycle, and Updates retain separate fixed capability commands because their authority differs. Playback is narrower still: path-bearing authorization stays private to Rust, which opens the file and returns only an opaque session to React.

Long-running Processing tasks remain separate from bounded request/response IPC. Tauri owns supervised child-process lifetime/task identity/status/cancellation; Python remains job/checkpoint/transcription authority.

See **[frontend/SECURITY.md](../frontend/SECURITY.md)**, **[Architecture and redundancy audit](architecture/redundancy-audit.md)**, and **[Pre-release security hardening](security/release-hardening.md)**.

## 12. Optional semantic/hybrid search

Lexical search is the dependency-light default. Semantic search helps when you remember the idea but not the wording; hybrid retrieval combines lexical/semantic ranking using reciprocal rank fusion.

The current optional semantic source path is sufficient for MVP use. Fully packaged immutable embedding dependency/model custody is a **post-MVP** productization tranche, not a reason to block the first packaged Scholion release.

See **[Semantic search](semantic-search.md)**.

## What comes next?

The application, packaging-preview, native verification, deterministic production trust-input custody, real production-key/model-policy qualification, and real Community-1 diarization foundations are complete. The remaining first-release sequence is:

1. complete #173 Windows code signing and the macOS non-notarized open-source distribution qualification/disclosure;
2. complete #174 native activation of already trusted staged updates under each platform's applicable trust policy;
3. complete #114 representative-device qualification, including CPU-only/accelerator task transport and offline/repair/update behavior; and
4. complete #175 by publishing the final qualified MVP artifacts and evidence.

Official Linux binary packaging remains separately blocked by #135. The active track includes guided setup, offline portable backup/restore, the integrated first notebook slice, and model-free corpus exploration with reviewed glossaries and statistical comparison. These source-build features are unreleased and do not add first-release gates. See [Research notebooks](research-notebooks.md) for the source-build workflow; packaged semantic custody remains separate. For the detailed sequence, see **[ROADMAP.md](../ROADMAP.md)**.
