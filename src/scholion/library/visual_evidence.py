"""Generation-bound, disposable sampled visual context for verified recordings."""

from __future__ import annotations

import base64
import hashlib
import math
import os
import re
import struct
import tempfile
from pathlib import Path
from typing import Literal
from zipfile import BadZipFile, ZipFile

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from scholion.core.file_manager_facade import FileManagerFacade
from scholion.interfaces.private_storage import default_private_storage_policy
from scholion.library.errors import TranscriptLibraryError
from scholion.library.playback import PlaybackAuthorizationService, PlaybackGrant
from scholion.media.tools import media_tool_identity
from scholion.media.visual_frames import (
    FRAME_BYTES,
    MAX_IMAGE_BYTES,
    MAX_SAMPLES,
    decode_samples,
    encode_png,
    materially_changed,
    sample_interval,
    select_video_track,
    validate_png,
)
from scholion.workspace.models import WorkspacePaths

_MAX_RETAINED = 120
_MAX_MANIFEST = 128 * 1024
_MAX_ARCHIVE = _MAX_MANIFEST + _MAX_RETAINED * (MAX_IMAGE_BYTES + 256)
_DIGEST = r"^[0-9a-f]{64}$"


class VisualEvidenceError(TranscriptLibraryError):
    exit_code = 2


class VisualFrame(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)
    timestamp_seconds: float = Field(ge=0)
    png_sha256: str = Field(pattern=_DIGEST)


class VisualManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)
    schema_version: Literal[1]
    method: Literal["rgb-difference-v1"]
    document_id: str = Field(min_length=1, max_length=1024)
    canonical_sha256: str = Field(pattern=_DIGEST)
    source_sha256: str = Field(pattern=_DIGEST)
    video_stream_index: int = Field(ge=0)
    audio_stream_index: int = Field(ge=0)
    audio_start_seconds: float
    max_frames: int = Field(ge=1, le=_MAX_RETAINED)
    duration_seconds: float = Field(gt=0)
    sample_interval_seconds: float = Field(ge=1)
    change_percent: float = Field(ge=0.1, le=100)
    samples_examined: int = Field(ge=1, le=MAX_SAMPLES)
    coverage_until_seconds: float = Field(ge=0)
    capped: bool
    ffmpeg_sha256: str = Field(pattern=_DIGEST)
    ffmpeg_version: str = Field(min_length=1, max_length=256)
    frames: tuple[VisualFrame, ...] = Field(min_length=1, max_length=_MAX_RETAINED)

    @model_validator(mode="after")
    def validate_order(self) -> VisualManifest:
        times = [item.timestamp_seconds for item in self.frames]
        if (
            any(a >= b for a, b in zip(times, times[1:], strict=False))
            or times[-1] > self.coverage_until_seconds
            or self.coverage_until_seconds > self.duration_seconds
            or len(times) > self.samples_examined
            or len(times) > self.max_frames
            or (self.capped and len(times) != self.max_frames)
        ):
            raise ValueError("Invalid visual sample coverage")
        return self


def _cache_key(document_id: str, canonical_sha256: str) -> str:
    if (
        not document_id.strip()
        or len(document_id) > 1024
        or "\0" in document_id
        or not re.fullmatch(_DIGEST, canonical_sha256)
    ):
        raise ValueError(
            "Visual evidence requires a valid transcript identity and canonical SHA-256"
        )
    return hashlib.sha256(f"{document_id}\0{canonical_sha256}".encode()).hexdigest()


def visual_cache_path(cache_dir: Path, document_id: str, canonical_sha256: str) -> Path:
    """Derive exactly one generation cache path; never accept a caller-supplied path."""
    root = cache_dir / "visual-evidence"
    if root.is_symlink():
        raise VisualEvidenceError("Visual evidence cache directory is unsafe")
    path = root / (_cache_key(document_id, canonical_sha256) + ".zip")
    if path.is_symlink():
        raise VisualEvidenceError("Visual evidence cache file is unsafe")
    return path


def _frame_name(index: int) -> str:
    return f"frame-{index:03d}.png"


def _read_member(archive: ZipFile, name: str, maximum: int) -> bytes:
    info = archive.getinfo(name)
    if info.file_size > maximum or info.compress_type != 0:
        raise ValueError("Visual evidence cache member exceeds limits")
    return archive.read(info)


def _validate_archive_directory(path: Path) -> None:
    # Our bounded, comment-free ZIP is never ZIP64 or multi-disk. Reject huge central
    # directory entry counts before ZipFile materializes untrusted cache metadata.
    with path.open("rb") as source:
        source.seek(-22, os.SEEK_END)
        footer = source.read(22)
    signature, disk, central_disk, count_disk, count, size, offset, comment = (
        struct.unpack("<4s4H2IH", footer)
    )
    if (
        signature != b"PK\x05\x06"
        or disk
        or central_disk
        or comment
        or not 2 <= count <= _MAX_RETAINED + 1
        or count_disk != count
        or offset + size + 22 != path.stat().st_size
    ):
        raise ValueError("Invalid visual evidence archive directory")


def _retain_samples(
    raw: Path,
    timestamps: tuple[float, ...],
    archive: ZipFile,
    duration: float,
    threshold: float,
    max_frames: int,
) -> tuple[tuple[VisualFrame, ...], int, float, bool]:
    retained: list[VisualFrame] = []
    previous: bytes | None = None
    coverage = 0.0
    examined = 0
    capped = False
    with raw.open("rb") as stream:
        for timestamp in timestamps:
            rgb = stream.read(FRAME_BYTES)
            if len(rgb) != FRAME_BYTES:
                raise VisualEvidenceError("Video sample bytes are incomplete")
            if not 0 <= timestamp <= duration:
                continue
            changed = previous is None or materially_changed(previous, rgb, threshold)
            if changed and len(retained) >= max_frames:
                capped = True
                break
            if changed:
                png = encode_png(rgb)
                archive.writestr(_frame_name(len(retained)), png)
                retained.append(
                    VisualFrame(
                        timestamp_seconds=timestamp,
                        png_sha256=hashlib.sha256(png).hexdigest(),
                    )
                )
                previous = rgb
            coverage = timestamp
            examined += 1
    if not retained:
        raise VisualEvidenceError(
            "No video sample maps to the verified transcript timeline"
        )
    return tuple(retained), examined, coverage, capped


class VisualEvidenceService:
    """Explicit extraction; never alters canonical evidence or durable research."""

    def __init__(
        self,
        *,
        playback: PlaybackAuthorizationService,
        paths: WorkspacePaths,
        file_manager: FileManagerFacade,
    ) -> None:
        self.playback = playback
        self.root = paths.cache_dir / "visual-evidence"
        self.file_manager = file_manager

    def _path(self, document_id: str, canonical_sha256: str) -> Path:
        return visual_cache_path(self.root.parent, document_id, canonical_sha256)

    def clear(self, document_id: str, canonical_sha256: str) -> dict[str, object]:
        """Remove only the selected generation's disposable cache, even after source loss."""
        destination = self._path(document_id.strip(), canonical_sha256)
        if not destination.exists():
            return {"removed": False}
        if not destination.is_file():
            raise VisualEvidenceError("Visual evidence cache file is unsafe")
        self.file_manager.delete_file(destination)
        return {"removed": True}

    def _authorize(
        self, document_id: str, canonical_sha256: str, seconds: float = 0
    ) -> PlaybackGrant:
        grant = self.playback.authorize(
            document_id,
            expected_canonical_sha256=canonical_sha256,
            seek_seconds=seconds,
        )
        if grant.media_kind != "video":
            raise VisualEvidenceError("This recording has no video evidence")
        return grant

    def build(
        self,
        document_id: str,
        canonical_sha256: str,
        *,
        interval_seconds: float = 5,
        change_percent: float = 2,
        max_frames: int = 60,
    ) -> VisualManifest:
        if (
            type(max_frames) is not int
            or not 1 <= max_frames <= _MAX_RETAINED
            or not math.isfinite(change_percent)
            or not 0.1 <= change_percent <= 100
        ):
            raise ValueError(
                "Frame limit must be 1–120 and change threshold 0.1–100 percent"
            )
        document_id = document_id.strip()
        destination = self._path(document_id, canonical_sha256)
        grant = self._authorize(document_id, canonical_sha256)
        interval = sample_interval(grant.duration_seconds, interval_seconds)
        self.file_manager.ensure_directory_exists(self.root, private=True)
        try:
            with tempfile.TemporaryDirectory(dir=self.root) as directory:
                return self._build_archive(
                    grant,
                    interval,
                    change_percent,
                    max_frames,
                    Path(directory),
                    destination,
                )
        except OSError as exc:
            raise VisualEvidenceError(
                "Visual evidence cache could not be built safely", cause=exc
            ) from exc

    def _build_archive(
        self,
        grant: PlaybackGrant,
        interval: float,
        threshold: float,
        max_frames: int,
        staging: Path,
        destination: Path,
    ) -> VisualManifest:
        default_private_storage_policy().protect_directory(staging)
        source = Path(grant.source_path)
        track = select_video_track(
            source, grant.container_format, grant.audio_stream_index
        )
        identity = media_tool_identity("ffmpeg")
        raw, timestamps = decode_samples(source, track, interval, staging)
        candidate = staging / "visual.zip"
        with ZipFile(candidate, "x") as archive:
            frames, examined, coverage, capped = _retain_samples(
                raw, timestamps, archive, grant.duration_seconds, threshold, max_frames
            )
            manifest = VisualManifest(
                schema_version=1,
                method="rgb-difference-v1",
                document_id=grant.document_id,
                canonical_sha256=grant.canonical_sha256,
                source_sha256=grant.source_sha256,
                video_stream_index=track.index,
                audio_stream_index=grant.audio_stream_index,
                audio_start_seconds=track.audio_start,
                max_frames=max_frames,
                duration_seconds=grant.duration_seconds,
                sample_interval_seconds=interval,
                change_percent=threshold,
                samples_examined=examined,
                coverage_until_seconds=coverage,
                capped=capped,
                ffmpeg_sha256=identity.sha256,
                ffmpeg_version=identity.version,
                frames=frames,
            )
            archive.writestr("manifest.json", manifest.model_dump_json())
        if self._authorize(grant.document_id, grant.canonical_sha256) != grant:
            raise VisualEvidenceError(
                "Recording changed during visual evidence extraction"
            )
        default_private_storage_policy().protect_file(candidate)
        os.replace(candidate, destination)
        return manifest

    def at(
        self, document_id: str, canonical_sha256: str, seconds: float
    ) -> dict[str, object]:
        if not math.isfinite(seconds) or seconds < 0:
            raise ValueError("Position must be finite and nonnegative")
        document_id = document_id.strip()
        destination = self._path(document_id, canonical_sha256)
        if not destination.exists():
            return {"status": "not_built"}
        grant = self._authorize(document_id, canonical_sha256, seconds)
        try:
            return self._read_at(destination, grant)
        except (
            OSError,
            BadZipFile,
            KeyError,
            ValueError,
            ValidationError,
            RuntimeError,
            struct.error,
        ) as exc:
            raise VisualEvidenceError(
                "Visual evidence cache is invalid; rebuild it from the recording",
                cause=exc,
            ) from exc

    @staticmethod
    def _read_at(destination: Path, grant: PlaybackGrant) -> dict[str, object]:
        if not destination.is_file() or destination.stat().st_size > _MAX_ARCHIVE:
            raise ValueError("Invalid visual evidence archive")
        _validate_archive_directory(destination)
        with ZipFile(destination) as archive:
            manifest = VisualManifest.model_validate_json(
                _read_member(archive, "manifest.json", _MAX_MANIFEST)
            )
            if (
                manifest.document_id,
                manifest.canonical_sha256,
                manifest.source_sha256,
                manifest.duration_seconds,
                manifest.audio_stream_index,
            ) != (
                grant.document_id,
                grant.canonical_sha256,
                grant.source_sha256,
                grant.duration_seconds,
                grant.audio_stream_index,
            ):
                raise ValueError("Visual evidence generation mismatch")
            if archive.namelist() != [
                *(_frame_name(i) for i in range(len(manifest.frames))),
                "manifest.json",
            ]:
                raise ValueError("Unexpected visual archive members")
            position = grant.seek_seconds
            selected = next(
                (
                    (i, frame)
                    for i, frame in reversed(list(enumerate(manifest.frames)))
                    if frame.timestamp_seconds <= position
                ),
                None,
            )
            common = {
                "coverage_until_seconds": manifest.coverage_until_seconds,
                "sample_interval_seconds": manifest.sample_interval_seconds,
                "capped": manifest.capped,
            }
            if selected is None or position > manifest.coverage_until_seconds:
                return {"status": "outside_coverage", **common}
            i, frame = selected
            png = _read_member(archive, _frame_name(i), MAX_IMAGE_BYTES)
            validate_png(png)
            if hashlib.sha256(png).hexdigest() != frame.png_sha256:
                raise ValueError("Visual evidence image integrity mismatch")
            return {
                "status": "available",
                **common,
                "timestamp_seconds": frame.timestamp_seconds,
                "png_base64": base64.b64encode(png).decode("ascii"),
                "png_sha256": frame.png_sha256,
                "video_stream_index": manifest.video_stream_index,
            }
