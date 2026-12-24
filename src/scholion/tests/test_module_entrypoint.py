import hashlib
import json
import os
import shutil
import subprocess
import sys
import wave

import pytest


def run_module(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "scholion", *arguments],
        capture_output=True,
        check=False,
        text=True,
    )


def test_module_entrypoint_exposes_cli_help() -> None:
    result = run_module("--help")

    assert result.returncode == 0
    assert "Local-first audio processing and transcription" in result.stdout
    assert "doctor" in result.stdout


def test_module_entrypoint_rejects_unknown_commands() -> None:
    result = run_module("not-a-command")

    assert result.returncode == 2
    assert "No such command" in result.stderr
    assert "not-a-command" in result.stderr


def test_real_init_json_keeps_logs_on_standard_error(tmp_path) -> None:
    environment = {
        **os.environ,
        "SCHOLION_STATE_DIR": str(tmp_path / "state"),
        "SCHOLION_CACHE_DIR": str(tmp_path / "cache"),
        "SCHOLION_OUTPUT_DIR": str(tmp_path / "output"),
    }
    result = subprocess.run(
        [sys.executable, "-m", "scholion", "init", "--json"],
        capture_output=True,
        check=False,
        text=True,
        env=environment,
    )
    payload = json.loads(result.stdout)
    assert result.returncode == 0
    assert payload["output_dir"] == str(tmp_path / "output")
    assert "File operation completed" not in result.stdout
    assert "File operation completed" in result.stderr
    assert str(tmp_path) not in result.stderr


def test_real_library_rebuild_keeps_imported_canonical_searchable(tmp_path) -> None:
    directory = tmp_path / "canon"
    directory.mkdir()
    canonical = directory / "interview.json"
    canonical.write_text(
        json.dumps(
            {
                "schema_version": 1,
                "job_id": "external",
                "source": {"sha256": "0" * 64, "size_bytes": 4, "modified_ns": 1},
                "detected_language": "en",
                "segments": [
                    {
                        "segment_id": "segment-1",
                        "start_seconds": 1.25,
                        "end_seconds": 2.5,
                        "text": "housing evidence",
                        "language": "en",
                    }
                ],
            }
        )
    )
    canonical_bytes = canonical.read_bytes()
    environment = {
        **os.environ,
        "SCHOLION_STATE_DIR": str(tmp_path / "state"),
        "SCHOLION_CACHE_DIR": str(tmp_path / "cache"),
        "SCHOLION_MODEL_DIR": str(tmp_path / "cache" / "models"),
        "SCHOLION_OUTPUT_DIR": str(tmp_path / "output"),
    }

    def invoke(*args: str):
        result = subprocess.run(
            [sys.executable, "-m", "scholion", "library", *args, "--json"],
            capture_output=True,
            check=False,
            text=True,
            env=environment,
            cwd=tmp_path,
        )
        assert result.returncode == 0, result.stderr
        return json.loads(result.stdout)

    assert invoke("rebuild", "canon")["indexed_documents"] == 1
    assert invoke("rebuild")["indexed_documents"] == 1
    results = invoke("search", "housing")
    assert results["result_count"] == 1
    assert (
        results["results"][0]["canonical_sha256"]
        == hashlib.sha256(canonical_bytes).hexdigest()
    )
    assert results["results"][0]["start_seconds"] == 1.25
    assert canonical.read_bytes() == canonical_bytes


@pytest.mark.skipif(shutil.which("ffprobe") is None, reason="ffprobe is unavailable")
def test_real_dry_run_probes_media_then_refuses_unmanaged_model_without_writes(
    tmp_path,
) -> None:
    source = tmp_path / "incoming" / "participant-001.wav"
    source.parent.mkdir()
    with wave.open(str(source), "wb") as recording:
        recording.setnchannels(1)
        recording.setsampwidth(2)
        recording.setframerate(16_000)
        recording.writeframes(b"\0\0" * 4_000)

    state = tmp_path / "state"
    cache = tmp_path / "cache"
    output = tmp_path / "output"
    environment = {
        **os.environ,
        "SCHOLION_STATE_DIR": str(state),
        "SCHOLION_CACHE_DIR": str(cache),
        "SCHOLION_OUTPUT_DIR": str(output),
        "SCHOLION_FFPROBE_TIMEOUT_SECONDS": "10",
    }
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "scholion",
            "transcribe",
            str(source),
            "--dry-run",
            "--profile",
            "screening",
            "--json",
        ],
        capture_output=True,
        check=False,
        text=True,
        env=environment,
    )

    assert result.returncode == 2
    assert result.stdout == ""
    assert "scholion models install tiny" in result.stderr
    assert "participant-001" not in result.stderr
    assert str(tmp_path) not in result.stderr
    assert not state.exists()
    assert not cache.exists()
    assert not output.exists()
