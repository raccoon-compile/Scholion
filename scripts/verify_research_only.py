"""Real CLI acceptance for a locked core-only source environment."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

# Block Python-level network operations for every actual CLI subprocess.
# This is not an operating-system network sandbox.
_OFFLINE_ENTRY = """import runpy, sys
def offline(event, args):
    if event in ('socket.connect', 'socket.getaddrinfo', 'socket.gethostbyname'):
        raise RuntimeError('Research acceptance forbids network access')
sys.addaudithook(offline)
runpy.run_module('scholion', run_name='__main__')
"""


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def _cli(env: dict[str, str], *args: str, expected_code: int = 0) -> Any:
    result = subprocess.run(  # noqa: S603
        [sys.executable, "-c", _OFFLINE_ENTRY, *args],
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        timeout=60,
        check=False,
    )
    if result.returncode != expected_code:
        raise RuntimeError(
            f"Unexpected CLI exit {result.returncode}: {args}; {result.stderr}"
        )
    return json.loads(result.stdout)


def _verify(root: Path) -> None:
    env = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith("SCHOLION_")
    }
    env.update(
        SCHOLION_STATE_DIR=str(root / "state"),
        SCHOLION_CACHE_DIR=str(root / "cache"),
        SCHOLION_MODEL_DIR=str(root / "cache" / "models"),
        SCHOLION_OUTPUT_DIR=str(root / "output"),
        SCHOLION_MIN_FREE_DISK_BYTES="0",
        SCHOLION_WARN_FREE_DISK_BYTES="0",
        HF_HUB_OFFLINE="1",
        TRANSFORMERS_OFFLINE="1",
        PATH="",
        PYTHONIOENCODING="utf-8",
    )
    _cli(env, "init", "--json")
    report = _cli(env, "doctor", "--scope", "research", "--strict", "--json")
    _require(report["status"] == "healthy", "Research prerequisites must pass")
    _require(
        {item["check_id"] for item in report["checks"]}
        == {"workspace", "disk_space", "system_resources"},
        "Research doctor ran unexpected processing checks",
    )
    processing = _cli(env, "doctor", "--scope", "processing", "--json", expected_code=1)
    _require(
        any(
            c["error_code"] == "transcription_runtime_missing"
            for c in processing["checks"]
        ),
        "Processing doctor must expose absent optional runtime",
    )
    # Synthetic canonical transcript fixture; no claimed recording playback.
    source = b"synthetic fixture bytes"
    canonical = root / "synthetic transcript.json"
    canonical.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "job_id": "research-fixture",
                "source": {
                    "sha256": hashlib.sha256(source).hexdigest(),
                    "size_bytes": len(source),
                    "modified_ns": 1,
                },
                "detected_language": "en",
                "segments": [
                    {
                        "segment_id": "segment-000000",
                        "start_seconds": 1.25,
                        "end_seconds": 2.5,
                        "text": "housing affordability evidence",
                        "language": "en",
                        "speaker_ref": "speaker-01",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    original = canonical.read_bytes()
    report = _cli(env, "library", "rebuild", str(canonical), "--json")
    _require(report["indexed_documents"] == 1, "Research fixture was not indexed")
    result = _cli(env, "library", "search", "housing", "--mode", "lexical", "--json")
    _require(
        "housing affordability evidence" in json.dumps(result),
        "Lexical evidence missing",
    )
    note = _cli(
        env,
        "library",
        "notes",
        "add",
        "research-fixture",
        "segment-000000",
        "--body",
        "Research observation",
        "--json",
    )
    notebook = _cli(
        env,
        "library",
        "notebooks",
        "create",
        "Offline field journal",
        "--body",
        "Research only",
    )
    saved = _cli(
        env,
        "library",
        "notebooks",
        "cite-note",
        notebook["notebook_id"],
        note["note_id"],
        "--expected-revision",
        str(notebook["revision"]),
        "--expected-note-updated-at",
        note["updated_at"],
    )
    reopened = _cli(env, "library", "notebooks", "read", notebook["notebook_id"])
    _require(reopened == saved, "Notebook did not persist across CLI processes")
    verified = _cli(
        env,
        "library",
        "notebooks",
        "verify-reference",
        notebook["notebook_id"],
        saved["references"][0]["reference_id"],
    )
    _require(
        verified["status"] == "current_verified", "Notebook evidence did not verify"
    )
    _require(canonical.read_bytes() == original, "Canonical fixture bytes changed")
    _require(
        not any((root / "cache" / "models").iterdir()), "Unexpected model installation"
    )


def main() -> int:
    forbidden = (
        "faster_whisper",
        "lingua",
        "ctranslate2",
        "pyannote",
        "torch",
        "sentence_transformers",
    )
    _require(
        not any(importlib.util.find_spec(name) for name in forbidden),
        "Requires a core-only environment",
    )
    with tempfile.TemporaryDirectory(prefix="Scholion research – ") as directory:
        _verify(Path(directory))
    print(
        "Core-only research acceptance passed: lexical evidence, durable notes and notebooks, verified reference, no model install."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
