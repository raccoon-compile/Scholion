# Research-only source setup

Scholion's source checkout supports using existing canonical transcript JSON, lexical
search, notes, notebook writing and evidence-reference verification without installing
the local transcription runtime. This is a source-installation profile, not a new
project format, a production installer, or a promise that every research operation
(such as semantic embeddings or source-media playback) is available without optional
dependencies and media tools.

From the repository root, with Python 3.12:

```bash
python3.12 scripts/bootstrap_python.py --profile research
.venv/bin/python -m scholion init
.venv/bin/python -m scholion doctor --scope research
```

On Windows (PowerShell):

```powershell
py -3.12 scripts\bootstrap_python.py --profile research
.venv\Scripts\python.exe -m scholion init
.venv\Scripts\python.exe -m scholion doctor --scope research
```

The bootstrap installs the pinned project-local uv tool and synchronizes the committed
lockfile with `--no-dev`, without transcription or diarization extras. Initial
installation needs the ordinary package downloads; research itself does not need an
ASR model, GPU, hosted transcription service, media-tool installation, or network
connection. Use the existing [native desktop source prerequisites](development/desktop-development.md)
if you need the desktop rather than the CLI. Desktop build prerequisites remain
separate from research readiness.

## Readiness and repair

`doctor --scope research` checks local state-directory writability, disk thresholds
and system resource visibility, without invoking FFmpeg or probing transcription
packages. It describes prerequisites, not every corpus or research database's integrity.
`doctor --scope processing` (also the default) includes FFmpeg and checks whether the
transcription package modules are present. Module presence does not qualify inference,
model trust, accelerator support, source decoding or an actual processing job. Use
Processing Center and actual job preflight for those.

If bootstrap is interrupted or a package download fails, fix the reported problem
and rerun the same profile command. Existing project-local environments are reused;
there is no automatic workspace reset or destructive data migration. A broken
interpreter/toolchain may need separate manual repair. Exact synchronization can
remove unselected packages from the checkout's `.venv`. It does not delete source
recordings, canonical transcripts, research databases, model files or configuration.
An environment with unselected optional packages should not remain active while
another process changes its installation.

To enable recording processing, rerun the bootstrap with `--profile processing`
(the backward-compatible default). It installs the existing transcription/development
environment; optional diarization and models remain explicitly managed. Run
`doctor --scope processing` and the normal processing preflight before processing.
No privilege escalation, audit suppression or dependency override is part of either
profile.

## Current scope

Use existing canonical transcript JSON as described in [Getting started](getting-started.md).
Arbitrary foreign TXT/SRT/VTT import requires a separate provenance-qualified
implementation under #306. A text file is not silently promoted to verified recording
evidence.

The dedicated Research-only Qualification workflow installs just the locked core
environment and exercises real CLI processes, including note creation, notebook
reference verification, exact canonical bytes and no model installation. It removes
media tools from the subprocess PATH and forbids Python-level socket connections;
this is not OS-level network isolation or representative-device certification.
