"""Pure mutation targets for derived visual cache contracts and selection."""

import hashlib
from dataclasses import replace
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import pytest
from pydantic import ValidationError

from scholion.interfaces.local_file_manager import LocalFileManager
from scholion.library import visual_evidence as visual
from scholion.library.playback import PlaybackGrant
from scholion.media.tools import MediaToolIdentity
from scholion.media.visual_frames import FRAME_BYTES, VideoTrack
from scholion.workspace.models import WorkspacePaths

SHA = "a" * 64
SOURCE_SHA = "b" * 64


def _manifest(**updates) -> visual.VisualManifest:
    fields = dict(
        schema_version=1,
        method="rgb-difference-v1",
        document_id="doc",
        canonical_sha256=SHA,
        source_sha256=SOURCE_SHA,
        video_stream_index=1,
        audio_stream_index=0,
        audio_start_seconds=0,
        max_frames=2,
        duration_seconds=6,
        sample_interval_seconds=2,
        change_percent=2,
        samples_examined=3,
        coverage_until_seconds=4,
        capped=False,
        ffmpeg_sha256="c" * 64,
        ffmpeg_version="ffmpeg test",
        frames=[
            {"timestamp_seconds": 0, "png_sha256": SHA},
            {"timestamp_seconds": 2, "png_sha256": SOURCE_SHA},
        ],
    )
    fields.update(updates)
    return visual.VisualManifest.model_validate(fields)


@pytest.mark.parametrize(
    "updates",
    [
        {"schema_version": 2},
        {"method": "other"},
        {"coverage_until_seconds": 7},
        {"coverage_until_seconds": 1},
        {"samples_examined": 1},
        {"max_frames": 1},
        {"capped": True, "max_frames": 3},
        {"frames": []},
        {
            "frames": [
                {"timestamp_seconds": 2, "png_sha256": SHA},
                {"timestamp_seconds": 1, "png_sha256": SHA},
            ]
        },
        {
            "frames": [
                {"timestamp_seconds": 2, "png_sha256": SHA},
                {"timestamp_seconds": 2, "png_sha256": SHA},
            ]
        },
        {"extra_field": "no"},
        {"change_percent": float("nan")},
    ],
)
def test_manifest_rejects_inconsistent_fields(updates: dict) -> None:
    with pytest.raises(ValidationError):
        _manifest(**updates)


def test_manifest_preserves_valid_edge_bounds() -> None:
    manifest = _manifest(capped=True, coverage_until_seconds=2, samples_examined=2)
    assert manifest.frames[-1].timestamp_seconds == manifest.coverage_until_seconds == 2
    assert manifest.max_frames == len(manifest.frames)
    assert (
        visual.VisualManifest.model_validate_json(manifest.model_dump_json())
        == manifest
    )


class _Playback:
    def __init__(self, grant: PlaybackGrant) -> None:
        self.grant = grant
        self.calls = 0
        self.changed = False

    def authorize(self, document_id, *, expected_canonical_sha256, seek_seconds):
        assert (document_id, expected_canonical_sha256) == (
            self.grant.document_id,
            self.grant.canonical_sha256,
        )
        self.calls += 1
        return replace(
            self.grant,
            seek_seconds=seek_seconds,
            source_modified_ns=9
            if self.changed and self.calls > 1
            else self.grant.source_modified_ns,
        )


@pytest.fixture
def service(tmp_path, monkeypatch):
    grant = PlaybackGrant(
        document_id="doc",
        canonical_sha256=SHA,
        source_sha256=SOURCE_SHA,
        source_path=str(tmp_path / "original.mp4"),
        source_size_bytes=1,
        source_modified_ns=1,
        duration_seconds=5,
        seek_seconds=0,
        audio_stream_index=0,
        media_kind="video",
        container_format="mov,mp4",
    )
    playback = _Playback(grant)
    paths = WorkspacePaths(
        tmp_path / "state",
        tmp_path / "cache",
        tmp_path / "cache" / "models",
        tmp_path / "out",
    )
    monkeypatch.setattr(visual, "select_video_track", lambda *args: VideoTrack(1, 0))
    monkeypatch.setattr(
        visual,
        "media_tool_identity",
        lambda name: MediaToolIdentity(name, "path", "ffmpeg test", 1, "c" * 64),
    )

    def decode(source, track, interval, staging):
        path = staging / "samples.rgb"
        path.write_bytes(
            b"".join(bytes([value]) * FRAME_BYTES for value in [0, 0, 3, 6, 9])
        )
        return path, (-1, 0, 1, 2, 3)

    monkeypatch.setattr(visual, "decode_samples", decode)
    return visual.VisualEvidenceService(
        playback=playback, paths=paths, file_manager=LocalFileManager()
    ), playback  # type: ignore[arg-type]


def test_atomic_cache_identity_lookup_and_coverage(service) -> None:
    subject, playback = service
    assert subject.at("doc", SHA, 0) == {"status": "not_built"}
    assert playback.calls == 0
    manifest = subject.build("doc", SHA, interval_seconds=1, change_percent=2)
    assert playback.calls == 2
    assert [f.timestamp_seconds for f in manifest.frames] == [0, 2]
    assert manifest.samples_examined == 4 and manifest.coverage_until_seconds == 3
    assert subject.at("doc", SHA, 1.9)["timestamp_seconds"] == 0
    assert subject.at("doc", SHA, 2)["timestamp_seconds"] == 2
    assert subject.at("doc", SHA, 3)["timestamp_seconds"] == 2
    assert subject.at("doc", SHA, 3.1)["status"] == "outside_coverage"
    assert subject.at("doc", "e" * 64, 2)["status"] == "not_built"
    assert subject.clear("doc", SHA) == {"removed": True}
    assert subject.clear("doc", SHA) == {"removed": False}


def test_atomic_rebuild_detects_recording_change_and_preserves_existing_cache(
    service,
) -> None:
    subject, playback = service
    subject.build("doc", SHA)
    path = next(subject.root.glob("*.zip"))
    before = path.read_bytes()
    playback.calls = 0
    playback.changed = True
    with pytest.raises(visual.VisualEvidenceError, match="changed during"):
        subject.build("doc", SHA)
    assert path.read_bytes() == before
    assert list(subject.root.iterdir()) == [path]


def test_invalid_cache_fails_closed(service) -> None:
    subject, playback = service
    subject.build("doc", SHA)
    path = next(subject.root.glob("*.zip"))
    manifest = subject.build("doc", SHA)
    with ZipFile(path, "w") as archive:
        archive.writestr("frame-000.png", b"fake")
        archive.writestr("frame-001.png", b"fake")
        archive.writestr("manifest.json", manifest.model_dump_json())
    with pytest.raises(visual.VisualEvidenceError):
        subject.at("doc", SHA, 1)
    with ZipFile(path, "w") as archive:
        archive.writestr("frame-000.png", b"fake")
        archive.writestr("frame-001.png", b"fake")
        archive.writestr(
            "manifest.json",
            manifest.model_copy(update={"source_sha256": "d" * 64}).model_dump_json(),
        )
    with pytest.raises(visual.VisualEvidenceError):
        subject.at("doc", SHA, 1)
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("frame-000.png", b"x" * 100)
        archive.writestr("manifest.json", manifest.model_dump_json())
    with pytest.raises(visual.VisualEvidenceError):
        subject.at("doc", SHA, 1)
    path.write_bytes(b"invalid")
    with pytest.raises(visual.VisualEvidenceError):
        subject.at("doc", SHA, 1)
    fake = b"not a PNG even if its digest matches"
    frame = manifest.frames[0].model_copy(
        update={"png_sha256": hashlib.sha256(fake).hexdigest()}
    )
    changed = manifest.model_copy(update={"frames": (frame, manifest.frames[1])})
    with ZipFile(path, "w") as archive:
        archive.writestr("frame-000.png", fake)
        archive.writestr("frame-001.png", b"fake")
        archive.writestr("manifest.json", changed.model_dump_json())
    with pytest.raises(visual.VisualEvidenceError):
        subject.at("doc", SHA, 1)
    playback.grant = replace(playback.grant, media_kind="audio")
    with pytest.raises(visual.VisualEvidenceError, match="no video"):
        subject.build("doc", SHA)


def test_cache_key_path_is_bound_and_rejects_invalid_identity(tmp_path: Path) -> None:
    expected = hashlib.sha256(f"doc\0{SHA}".encode()).hexdigest() + ".zip"
    assert (
        visual.visual_cache_path(tmp_path, "doc", SHA)
        == tmp_path / "visual-evidence" / expected
    )
    for document_id, sha in [
        ("", SHA),
        ("a" * 1025, SHA),
        ("bad\0id", SHA),
        ("doc", "../bad"),
    ]:
        with pytest.raises(ValueError):
            visual.visual_cache_path(tmp_path, document_id, sha)
