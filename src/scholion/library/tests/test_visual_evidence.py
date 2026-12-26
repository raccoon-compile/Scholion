import base64
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path
from zipfile import ZipFile

import pytest
from pydantic import ValidationError

from scholion.desktop.visual_bridge import dispatch_visual
from scholion.interfaces.local_file_manager import LocalFileManager
from scholion.library import visual_evidence as visual
from scholion.library.errors import PlaybackAuthorizationError
from scholion.library.index import IndexedDocument
from scholion.library.playback import PlaybackAuthorizationService
from scholion.media.errors import UnsupportedMediaError
from scholion.media.probe import FfprobeMediaProbe
from scholion.media.visual_frames import FRAME_BYTES, PNG_MAGIC
from scholion.workspace.models import WorkspacePaths

DIGEST = "a" * 64


class _TestIndex:
    def __init__(self, document: IndexedDocument) -> None:
        self.document = document

    def documents(self) -> tuple[IndexedDocument, ...]:
        return (self.document,)


def _paths(tmp_path: Path) -> WorkspacePaths:
    return WorkspacePaths(
        tmp_path / "state",
        tmp_path / "cache",
        tmp_path / "cache" / "models",
        tmp_path / "output",
    )


def _real_service(
    tmp_path: Path, source: Path
) -> tuple[visual.VisualEvidenceService, str, Path]:
    probe = FfprobeMediaProbe()
    media = probe.probe(source)
    canonical = tmp_path / "transcript.json"
    payload = json.dumps(
        {
            "schema_version": 1,
            "job_id": "video-1",
            "source": {
                **media.input.to_dict(),
                "duration_seconds": media.duration_seconds,
                "audio_stream_index": media.primary_audio_stream_index,
                "container_format": media.container_format,
            },
            "segments": [
                {
                    "segment_id": "segment-1",
                    "start_seconds": 3,
                    "end_seconds": 4,
                    "text": "blue slide",
                }
            ],
        }
    ).encode()
    canonical.write_bytes(payload)
    canonical_sha = hashlib.sha256(payload).hexdigest()
    doc = IndexedDocument(
        document_id="video-1",
        source_sha256=media.input.sha256,
        detected_language="en",
        canonical_path=str(canonical),
        source_path=str(source),
        segment_count=1,
        canonical_sha256=canonical_sha,
    )
    store = LocalFileManager()
    playback = PlaybackAuthorizationService(
        index=_TestIndex(doc), file_manager=store, media_probe=probe
    )  # type: ignore[arg-type]
    return (
        visual.VisualEvidenceService(
            playback=playback, paths=_paths(tmp_path), file_manager=store
        ),
        canonical_sha,
        canonical,
    )  # type: ignore[arg-type]


@pytest.fixture
def synthetic_video(tmp_path: Path) -> Path:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg or not shutil.which("ffprobe"):
        pytest.skip("local FFmpeg tools are unavailable")
    source = tmp_path / "slides ü.mp4"
    subprocess.run(
        [
            ffmpeg,
            "-nostdin",
            "-v",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=red:s=320x180:r=10:d=3",
            "-f",
            "lavfi",
            "-i",
            "color=blue:s=320x180:r=10:d=3",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=16000:cl=mono",
            "-filter_complex",
            "[0:v][1:v]concat=n=2:v=1:a=0[v]",
            "-map",
            "[v]",
            "-map",
            "2:a",
            "-t",
            "6",
            "-c:v",
            "mpeg4",
            "-c:a",
            "aac",
            str(source),
        ],
        check=True,
        timeout=30,
    )
    return source


def test_real_video_samples_reopen_verified_frames_and_do_not_change_evidence(
    tmp_path, synthetic_video
) -> None:
    service, sha, canonical = _real_service(tmp_path, synthetic_video)
    before = canonical.read_bytes()
    assert service.at("video-1", sha, 3) == {"status": "not_built"}
    manifest = service.build("video-1", sha, interval_seconds=1)
    assert [frame.timestamp_seconds for frame in manifest.frames] == [0, 3]
    assert manifest.samples_examined == 6
    assert manifest.coverage_until_seconds == 5
    assert not manifest.capped
    first = service.at("video-1", sha, 2.9)
    second = dispatch_visual(
        {"document_id": "video-1", "canonical_sha256": sha, "seconds": 3.1}, service
    )
    assert isinstance(second, dict)
    assert first["timestamp_seconds"] == 0 and second["timestamp_seconds"] == 3
    assert first["png_sha256"] != second["png_sha256"]
    png = base64.b64decode(str(second["png_base64"]))
    assert png.startswith(PNG_MAGIC)
    assert hashlib.sha256(png).hexdigest() == second["png_sha256"]
    assert "source_path" not in second and str(tmp_path) not in json.dumps(second)
    assert service.at("video-1", sha, 5.5)["status"] == "outside_coverage"
    assert canonical.read_bytes() == before
    cache_files = list(service.root.iterdir())
    assert len(cache_files) == 1
    if os.name != "nt":
        assert cache_files[0].stat().st_mode & 0o777 == 0o600
        assert service.root.stat().st_mode & 0o777 == 0o700
    assert service.build("video-1", sha, interval_seconds=1).frames == manifest.frames
    assert service.clear("video-1", sha) == {"removed": True}
    assert service.clear("video-1", sha) == {"removed": False}
    assert service.at("video-1", sha, 3) == {"status": "not_built"}
    assert canonical.read_bytes() == before


def test_cap_never_claims_coverage_of_unretained_changes(
    tmp_path, synthetic_video
) -> None:
    service, sha, _ = _real_service(tmp_path, synthetic_video)
    manifest = service.build("video-1", sha, interval_seconds=1, max_frames=1)
    assert manifest.capped and manifest.coverage_until_seconds == 2
    assert service.at("video-1", sha, 2)["status"] == "available"
    assert service.at("video-1", sha, 3)["status"] == "outside_coverage"


def test_generation_and_source_changes_fail_closed_without_replacing_cache(
    tmp_path, synthetic_video, monkeypatch
) -> None:
    service, sha, canonical = _real_service(tmp_path, synthetic_video)
    service.build("video-1", sha, interval_seconds=1)
    path = next(service.root.glob("*.zip"))
    cache_before = path.read_bytes()
    original = visual.decode_samples

    def changed_during_decode(*args):
        sampled = original(*args)
        canonical.write_bytes(canonical.read_bytes() + b" ")
        return sampled

    monkeypatch.setattr(visual, "decode_samples", changed_during_decode)
    with pytest.raises(
        PlaybackAuthorizationError, match="Canonical transcript changed"
    ):
        service.build("video-1", sha, interval_seconds=1)
    assert path.read_bytes() == cache_before
    assert list(service.root.iterdir()) == [path]
    with pytest.raises(PlaybackAuthorizationError):
        service.at("video-1", sha, 1)
    assert service.at("video-1", DIGEST, 1) == {"status": "not_built"}


def test_tampered_cache_is_rejected_and_unsafe_bridge_parameters_fail(
    tmp_path, synthetic_video
) -> None:
    service, sha, _ = _real_service(tmp_path, synthetic_video)
    manifest = service.build("video-1", sha, interval_seconds=1)
    path = next(service.root.glob("*.zip"))
    with ZipFile(path, "w") as archive:
        archive.writestr("frame-000.png", PNG_MAGIC + b"tampered")
        archive.writestr("frame-001.png", PNG_MAGIC)
        archive.writestr("manifest.json", manifest.model_dump_json())
    with pytest.raises(visual.VisualEvidenceError, match="cache is invalid"):
        service.at("video-1", sha, 1)
    path.write_bytes(b"broken")
    with pytest.raises(visual.VisualEvidenceError, match="cache is invalid"):
        service.at("video-1", sha, 1)
    with pytest.raises(ValidationError):
        dispatch_visual(
            {
                "document_id": "video-1",
                "canonical_sha256": sha,
                "seconds": 1,
                "path": str(tmp_path / "injected"),
            },
            service,
        )
    with pytest.raises(ValueError):
        service.at("video-1", "../unsafe", 1)
    with pytest.raises(ValueError):
        service.at("video-1", sha, float("nan"))
    with pytest.raises(ValueError):
        service.build("video-1", sha, max_frames=0)


def test_cumulative_small_changes_compare_last_retained_not_previous_sample(
    tmp_path: Path,
) -> None:
    raw = tmp_path / "samples.rgb"
    raw.write_bytes(b"".join(bytes([value]) * FRAME_BYTES for value in [0, 3, 6, 9]))
    with ZipFile(tmp_path / "cache.zip", "w") as archive:
        frames, examined, coverage, capped = visual._retain_samples(
            raw, (0, 1, 2, 3), archive, 4, 2, 5
        )
        assert archive.namelist() == ["frame-000.png", "frame-001.png"]
    assert [frame.timestamp_seconds for frame in frames] == [0, 2]
    assert (examined, coverage, capped) == (4, 3, False)
    with (
        ZipFile(tmp_path / "bad.zip", "w") as archive,
        pytest.raises(visual.VisualEvidenceError, match="No video sample"),
    ):
        visual._retain_samples(raw, (-2, -1), archive, 4, 2, 5)


def test_build_failed_decode_preserves_previous_cache(
    tmp_path, synthetic_video, monkeypatch
) -> None:
    service, sha, _ = _real_service(tmp_path, synthetic_video)
    service.build("video-1", sha, interval_seconds=1)
    path = next(service.root.glob("*.zip"))
    before = path.read_bytes()

    def fail(*args):
        raise UnsupportedMediaError("test decoding failure")

    monkeypatch.setattr(visual, "decode_samples", fail)
    with pytest.raises(UnsupportedMediaError):
        service.build("video-1", sha, interval_seconds=1)
    assert path.read_bytes() == before
    assert list(service.root.iterdir()) == [path]


def test_real_separate_process_cli_and_desktop_lookup(
    tmp_path, synthetic_video
) -> None:
    import sys

    from scholion.workspace.lifecycle import JobLifecycleRecord, JobStatus
    from scholion.workspace.models import JobId

    _, sha, canonical = _real_service(tmp_path, synthetic_video)
    paths = _paths(tmp_path)
    registry = paths.state_dir / "job-lifecycle"
    registry.mkdir(parents=True)
    record = JobLifecycleRecord(
        job_id=JobId("video-1"),
        input_path=synthetic_video,
        output_dir=canonical.parent,
        status=JobStatus.COMPLETED,
        started_at="2026-12-25T00:00:00+00:00",
        updated_at="2026-12-25T00:00:00+00:00",
        process_id=None,
        process_started_at=None,
        artifact_path=canonical,
    )
    (registry / "video-1.json").write_text(json.dumps(record.to_dict()))
    environment = {
        **os.environ,
        "SCHOLION_STATE_DIR": str(paths.state_dir),
        "SCHOLION_CACHE_DIR": str(paths.cache_dir),
        "SCHOLION_MODEL_DIR": str(paths.model_dir),
        "SCHOLION_OUTPUT_DIR": str(paths.output_dir),
    }

    def run_cli(*args: str):
        return subprocess.run(
            [sys.executable, "-m", "scholion", *args],
            env=environment,
            capture_output=True,
            text=True,
            timeout=60,
        )

    indexed = run_cli("library", "rebuild", "--json")
    assert indexed.returncode == 0, indexed.stderr
    assert json.loads(indexed.stdout)["indexed_documents"] == 1
    built = run_cli(
        "library",
        "visual",
        "build",
        "video-1",
        "--canonical-sha256",
        sha,
        "--interval-seconds",
        "1",
    )
    assert built.returncode == 0, built.stderr
    assert [
        frame["timestamp_seconds"] for frame in json.loads(built.stdout)["frames"]
    ] == [0, 3]
    position = run_cli(
        "library",
        "visual",
        "at",
        "video-1",
        "--canonical-sha256",
        sha,
        "--seconds",
        "3.1",
    )
    assert position.returncode == 0, position.stderr
    result = json.loads(position.stdout)
    assert result["timestamp_seconds"] == 3
    bridge = subprocess.run(
        [sys.executable, "-m", "scholion.desktop.bridge"],
        env=environment,
        input=json.dumps(
            {
                "protocol_version": 1,
                "request_id": "visual-test",
                "method": "workspace.research.visual.at",
                "params": {
                    "document_id": "video-1",
                    "canonical_sha256": sha,
                    "seconds": 3.1,
                },
            }
        ),
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert bridge.returncode == 0, bridge.stderr
    assert json.loads(bridge.stdout)["result"] == result
    cleared = run_cli(
        "library", "visual", "clear", "video-1", "--canonical-sha256", sha
    )
    assert json.loads(cleared.stdout) == {"removed": True}
    assert canonical.is_file() and synthetic_video.is_file()
