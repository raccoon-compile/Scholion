"""Explicit, offline backup and fresh-location restore of authoritative research."""

from __future__ import annotations

import hashlib
import os
import re
import sqlite3
import struct
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from importlib.metadata import version
from pathlib import Path
from zipfile import BadZipFile, LargeZipFile

from scholion.core.errors import ScholionError
from scholion.core.file_manager_facade import FileManagerFacade
from scholion.interfaces.private_storage import default_private_storage_policy
from scholion.library.errors import TranscriptLibraryError
from scholion.library.evidence import EvidenceLocator
from scholion.library.index import IndexedDocument, IndexedTranscript
from scholion.library.portable_archive import copy_file, extract_verified, write_archive
from scholion.library.portable_contracts import (
    MAX_CANONICAL_BYTES,
    MAX_LABEL_BYTES,
    MAX_RESEARCH_BYTES,
    MAX_TOTAL_BYTES,
    CanonicalReceipt,
    FileReceipt,
    MediaReceipt,
    PortableManifest,
)
from scholion.library.portable_research import (
    read_anchors,
    relocate_anchor,
    research_connection,
    snapshot_research,
    validate_anchor,
    verify_schema,
)
from scholion.library.projection import load_indexed_transcript
from scholion.library.service import TranscriptLibraryService
from scholion.library.speaker_labels import SpeakerLabelStore, canonical_speaker_refs
from scholion.workspace.models import WorkspacePaths
from scholion.workspace.portable_layout import (
    project_paths,
    restored_history,
    restored_media,
)


class PortableProjectError(TranscriptLibraryError):
    exit_code = 2


@contextmanager
def _safe_operation() -> Iterator[None]:
    try:
        yield
    except PortableProjectError:
        raise
    except (
        OSError,
        sqlite3.Error,
        struct.error,
        ValueError,
        TypeError,
        KeyError,
        RuntimeError,
        BadZipFile,
        LargeZipFile,
        ScholionError,
    ) as exc:
        # SQLite and file errors may contain previously private machine-local paths.
        raise PortableProjectError(
            "Portable project operation failed verification or local storage checks",
            cause=exc,
        ) from exc


@contextmanager
def _private_staging(parent: Path) -> Iterator[Path]:
    with tempfile.TemporaryDirectory(
        prefix=".scholion-project-", dir=parent
    ) as directory:
        root = Path(directory)
        default_private_storage_policy().protect_directory(root)
        yield root


def _fresh_destination(path: Path) -> Path:
    path = path.expanduser().absolute()
    if os.path.lexists(path):
        raise PortableProjectError("Portable project destination already exists")
    if not path.parent.is_dir():
        raise PortableProjectError("Portable project destination parent must exist")
    return path.parent.resolve() / path.name


def _receipt(path: Path, limit: int) -> FileReceipt:
    digest = hashlib.sha256()
    size = 0
    with path.open("rb") as source:
        while block := source.read(1024**2):
            size += len(block)
            if size > limit:
                raise ValueError("Portable file exceeds its storage limit")
            digest.update(block)
    return FileReceipt(sha256=digest.hexdigest(), size_bytes=size)


def _as_document(item: IndexedTranscript) -> IndexedDocument:
    return IndexedDocument(
        document_id=item.document_id,
        canonical_path=item.canonical_path,
        source_path=item.source_path,
        source_sha256=item.source_sha256,
        detected_language=item.detected_language,
        segment_count=len(item.segments),
        canonical_sha256=item.canonical_sha256,
        canonical_size_bytes=item.canonical_size_bytes,
        canonical_modified_ns=item.canonical_modified_ns,
    )


class PortableProjectService:
    def __init__(self, file_manager: FileManagerFacade) -> None:
        self.file_manager = file_manager
        self.locator = EvidenceLocator(file_manager)

    def backup(
        self,
        library: TranscriptLibraryService,
        paths: WorkspacePaths,
        destination: Path,
        *,
        history: tuple[Path, ...] = (),
        media: tuple[Path, ...] = (),
    ) -> dict[str, object]:
        destination = _fresh_destination(destination)
        with _safe_operation(), _private_staging(destination.parent) as staging:
            inventory = staging / "inventory"
            inventory.mkdir()
            manifest = self._stage_backup(
                library, paths, inventory, staging, history, media
            )
            candidate = staging / "backup.zip"
            write_archive(candidate, inventory, manifest)
            default_private_storage_policy().protect_file(candidate)
            # Link a complete file atomically without replacing an existing name.
            os.link(candidate, destination)
            return {
                **manifest.preview(),
                "manifest_sha256": hashlib.sha256(
                    manifest.model_dump_json().encode()
                ).hexdigest(),
            }

    def _stage_backup(
        self,
        library: TranscriptLibraryService,
        paths: WorkspacePaths,
        root: Path,
        staging: Path,
        history: tuple[Path, ...],
        media: tuple[Path, ...],
    ) -> PortableManifest:
        user_state = paths.state_dir / "library" / "user-state"
        db = root / "research.sqlite3"
        snapshot_research(user_state / "research.sqlite3", db, self.file_manager)
        tables = verify_schema(db, staging / "template.sqlite3", self.file_manager)
        labels = root / "speaker-labels.json"
        label_source = user_state / labels.name
        if label_source.exists():
            copy_file(label_source, labels, MAX_LABEL_BYTES)
        else:
            labels.write_text('{"schema_version":1,"labels":[]}', encoding="utf-8")
        canonical: dict[str, CanonicalReceipt] = {}
        for item in library.backup_catalog():
            self._add_canonical(
                root,
                canonical,
                Path(item.canonical_path),
                current=True,
                expected=item.canonical_sha256,
            )
        history_root = restored_history(paths.state_dir)
        if history_root.is_dir() and not history_root.is_symlink():
            history = (*history, *sorted(history_root.glob("*.json")))
        for path in history:
            self._add_canonical(root, canonical, path, current=False)
        with research_connection(db) as connection:
            for record in read_anchors(connection, tables):
                anchor = record.anchor
                if anchor.canonical_sha256 not in canonical:
                    self._add_canonical(
                        root,
                        canonical,
                        Path(anchor.canonical_path),
                        current=False,
                        expected=anchor.canonical_sha256,
                    )
        sources = {item.source_sha256 for item in canonical.values()}
        selected_media = self._copy_media(root, media, sources)
        manifest = PortableManifest(
            format="scholion-portable-project",
            schema_version=1,
            app_version=version("scholion"),
            research=_receipt(db, MAX_RESEARCH_BYTES),
            speaker_labels=_receipt(labels, MAX_LABEL_BYTES),
            canonical=tuple(sorted(canonical.values(), key=lambda item: item.sha256)),
            media=selected_media,
        )
        self._validate_evidence(root, manifest, tables)
        return manifest

    def _add_canonical(
        self,
        root: Path,
        canonical: dict[str, CanonicalReceipt],
        path: Path,
        *,
        current: bool,
        expected: str | None = None,
    ) -> None:
        if expected is not None and expected in canonical:
            return
        scratch = root / "canonical-input.json"
        receipt = copy_file(path, scratch, MAX_CANONICAL_BYTES)
        if expected is not None and receipt.sha256 != expected:
            raise PortableProjectError(
                "An exact historical or indexed canonical generation is unavailable"
            )
        item = load_indexed_transcript(
            scratch, source_path=None, file_manager=self.file_manager
        )
        entry = CanonicalReceipt(
            sha256=receipt.sha256,
            size_bytes=receipt.size_bytes,
            document_id=item.document_id,
            source_sha256=item.source_sha256,
            current=current,
        )
        if entry.sha256 in canonical:
            scratch.unlink()
            return
        target = root / entry.member
        target.parent.mkdir(exist_ok=True)
        scratch.rename(target)
        canonical[entry.sha256] = entry

    @staticmethod
    def _copy_media(
        root: Path, media: tuple[Path, ...], sources: set[str]
    ) -> tuple[MediaReceipt, ...]:
        selected: dict[str, MediaReceipt] = {}
        for path in media:
            path = path.expanduser()
            extension = path.suffix.lower().lstrip(".")
            if re.fullmatch(r"[a-z0-9]{1,10}", extension) is None:
                raise PortableProjectError(
                    "Select original recordings with a portable file extension"
                )
            scratch = root / "media-input"
            receipt = copy_file(path, scratch, MAX_TOTAL_BYTES)
            if receipt.sha256 not in sources:
                raise PortableProjectError(
                    "A selected recording does not match canonical source identity"
                )
            if receipt.sha256 in selected:
                scratch.unlink()
                continue
            item = MediaReceipt(
                sha256=receipt.sha256,
                size_bytes=receipt.size_bytes,
                extension=extension,
            )
            target = root / item.member
            target.parent.mkdir(exist_ok=True)
            scratch.rename(target)
            selected[item.sha256] = item
        return tuple(sorted(selected.values(), key=lambda item: item.sha256))

    def _validate_evidence(
        self, root: Path, manifest: PortableManifest, tables: set[str]
    ) -> None:
        indexed: dict[str, IndexedTranscript] = {}
        selected = {item.sha256: item for item in manifest.media}
        for receipt in manifest.canonical:
            item = load_indexed_transcript(
                root / receipt.member, source_path=None, file_manager=self.file_manager
            )
            if (item.document_id, item.canonical_sha256, item.source_sha256) != (
                receipt.document_id,
                receipt.sha256,
                receipt.source_sha256,
            ):
                raise ValueError("Portable canonical evidence identity mismatch")
            source = selected.get(item.source_sha256)
            if source is not None and source.size_bytes != item.source_size_bytes:
                raise ValueError(
                    "Portable original media size disagrees with canonical provenance"
                )
            indexed[receipt.sha256] = item
        labels = SpeakerLabelStore(
            root / "speaker-labels.json", self.file_manager
        ).all_labels()
        for binding in labels:
            document = indexed.get(binding.canonical_sha256)
            if document is None or document.document_id != binding.document_id:
                raise PortableProjectError(
                    "Exact canonical generation for a speaker label is unavailable"
                )
            if binding.speaker_ref not in canonical_speaker_refs(
                _as_document(document), self.file_manager
            ):
                raise ValueError(
                    "Portable speaker label does not match canonical speaker identity"
                )
        with research_connection(root / "research.sqlite3") as connection:
            for record in read_anchors(connection, tables):
                document = indexed.get(record.anchor.canonical_sha256)
                if document is None:
                    raise ValueError(
                        "Portable evidence anchor has no exact canonical generation"
                    )
                validate_anchor(record, Path(document.canonical_path), self.locator)

    def _verify(
        self, archive: Path, staging: Path
    ) -> tuple[PortableManifest, str, set[str]]:
        root = staging / "inventory"
        root.mkdir()
        manifest, manifest_hash = extract_verified(archive, root)
        tables = verify_schema(
            root / "research.sqlite3", staging / "template.sqlite3", self.file_manager
        )
        self._validate_evidence(root, manifest, tables)
        return manifest, manifest_hash, tables

    def verify(self, archive: Path) -> dict[str, object]:
        with (
            _safe_operation(),
            _private_staging(Path(tempfile.gettempdir())) as staging,
        ):
            manifest, digest, _ = self._verify(archive, staging)
            return {**manifest.preview(), "manifest_sha256": digest}

    def restore(
        self, archive: Path, destination: Path, *, expected_manifest_sha256: str
    ) -> dict[str, object]:
        destination = _fresh_destination(destination)
        with _safe_operation(), _private_staging(destination.parent) as staging:
            manifest, digest, tables = self._verify(archive, staging)
            if digest != expected_manifest_sha256:
                raise PortableProjectError(
                    "Portable manifest changed or does not match the verified preview"
                )
            publish = staging / "publish"
            publish.mkdir()
            default_private_storage_policy().protect_directory(publish)
            self._relocate(
                staging / "inventory", publish, destination, manifest, tables
            )
            if os.path.lexists(destination):
                raise PortableProjectError(
                    "Portable project destination already exists"
                )
            # A nonempty destination cannot be replaced by this directory rename.
            publish.rename(destination)
            return {
                **manifest.preview(),
                "manifest_sha256": digest,
                "workspace": str(destination),
            }

    def _relocate(
        self,
        root: Path,
        publish: Path,
        destination: Path,
        manifest: PortableManifest,
        tables: set[str],
    ) -> None:
        staged = project_paths(publish)
        final = project_paths(destination)
        user_state = staged.state_dir / "library" / "user-state"
        for directory in (
            user_state,
            staged.output_dir,
            staged.model_dir,
            restored_history(staged.state_dir),
            restored_media(staged.state_dir),
        ):
            directory.mkdir(parents=True, exist_ok=True)
        canonical: dict[str, Path] = {}
        sources: dict[str, Path] = {}
        for receipt in manifest.canonical:
            folder = (
                staged.output_dir
                if receipt.current
                else restored_history(staged.state_dir)
            )
            relative = folder.relative_to(publish) / f"{receipt.sha256}.json"
            (root / receipt.member).rename(publish / relative)
            canonical[receipt.sha256] = destination / relative
        for media_receipt in manifest.media:
            relative = (
                restored_media(final.state_dir).relative_to(destination)
                / f"{media_receipt.sha256}.{media_receipt.extension}"
            )
            (root / media_receipt.member).rename(publish / relative)
            sources[media_receipt.sha256] = destination / relative
        db = root / "research.sqlite3"
        with research_connection(db, readonly=False) as connection:
            connection.execute("BEGIN IMMEDIATE")
            # Relocation only changes path values, not the row identity or order.
            for record in read_anchors(connection, tables):
                relocate_anchor(
                    connection,
                    record,
                    canonical[record.anchor.canonical_sha256],
                    sources.get(record.anchor.source_sha256),
                )
            connection.commit()
            connection.execute("PRAGMA journal_mode = DELETE")
        db.rename(user_state / db.name)
        (root / "speaker-labels.json").rename(user_state / "speaker-labels.json")
        policy = default_private_storage_policy()
        for file in publish.rglob("*"):
            if file.is_file():
                policy.protect_file(file)
