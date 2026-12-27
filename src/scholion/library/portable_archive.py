"""Bounded, content-addressed ZIP transport for portable project storage."""

from __future__ import annotations

import hashlib
import os
import stat
import struct
from pathlib import Path
from typing import IO
from zipfile import ZIP_STORED, ZipFile, ZipInfo

from scholion.library.portable_contracts import (
    MAX_MANIFEST_BYTES,
    MAX_MEMBERS,
    MAX_TOTAL_BYTES,
    FileReceipt,
    PortableManifest,
)

_BLOCK_SIZE = 1024**2
_MAX_DIRECTORY_BYTES = 32 * 1024**2


def _signature(path: Path) -> tuple[int, int, int, int]:
    info = path.stat()
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def _transfer(source: IO[bytes], target: IO[bytes], limit: int) -> FileReceipt:
    digest = hashlib.sha256()
    size = 0
    while block := source.read(_BLOCK_SIZE):
        size += len(block)
        if size > limit:
            raise ValueError("Portable file exceeds its declared size or storage limit")
        digest.update(block)
        target.write(block)
    return FileReceipt(sha256=digest.hexdigest(), size_bytes=size)


def copy_file(source: Path, target: Path, limit: int) -> FileReceipt:
    if source.is_symlink() or not source.is_file():
        raise ValueError("Portable backup requires a regular local file")
    before = _signature(source)
    if not 0 < before[2] <= limit:
        raise ValueError("Portable file exceeds its storage limit or is empty")
    target.parent.mkdir(parents=True, exist_ok=True)
    with source.open("rb") as reader, target.open("xb") as writer:
        receipt = _transfer(reader, writer, limit)
    if _signature(source) != before or receipt.size_bytes != before[2]:
        raise ValueError("A source file changed during portable backup")
    return receipt


def _directory_bounds(path: Path) -> int:
    """Check central directory size/count before ZipFile allocates member metadata."""
    size = path.stat().st_size
    if not 22 <= size <= MAX_TOTAL_BYTES + _MAX_DIRECTORY_BYTES + 16 * 1024**2:
        raise ValueError("Portable archive exceeds its storage limit")
    with path.open("rb") as source:
        source.seek(-22, os.SEEK_END)
        signature, disk, central_disk, local_count, count, length, offset, comment = (
            struct.unpack("<4s4H2IH", source.read(22))
        )
        if (
            signature != b"PK\x05\x06"
            or disk
            or central_disk
            or comment
            or local_count != count
        ):
            raise ValueError("Unsupported portable archive directory")
        footer_start = size - 22
        if size >= 98:
            source.seek(-42, os.SEEK_END)
            locator = source.read(20)
            if locator[:4] == b"PK\x06\x07":
                _, zip_disk, zip_offset, disks = struct.unpack("<4sIQI", locator)
                if zip_disk or disks != 1 or zip_offset != size - 98:
                    raise ValueError("Invalid ZIP64 portable archive locator")
                source.seek(zip_offset)
                (
                    sig,
                    record_size,
                    _made,
                    _needed,
                    disk64,
                    directory_disk64,
                    local64,
                    count64,
                    length64,
                    offset64,
                ) = struct.unpack("<4sQ2H2I4Q", source.read(56))
                if (
                    sig != b"PK\x06\x06"
                    or record_size != 44
                    or disk64
                    or directory_disk64
                    or local64 != count64
                ):
                    raise ValueError("Invalid ZIP64 portable archive directory")
                count, length, offset = count64, length64, offset64
                footer_start = zip_offset
        if (
            not 3 <= count <= MAX_MEMBERS
            or not 0 < length <= _MAX_DIRECTORY_BYTES
            or offset + length != footer_start
        ):
            raise ValueError("Portable archive central directory exceeds its bounds")
        return int(count)


def _check_member(info: ZipInfo, maximum: int) -> None:
    mode = stat.S_IFMT(info.external_attr >> 16)
    if (
        info.is_dir()
        or mode not in {0, stat.S_IFREG}
        or info.compress_type != ZIP_STORED
        or info.flag_bits & 1
        or not 0 < info.file_size <= maximum
        or info.compress_size != info.file_size
    ):
        raise ValueError("Portable archive contains an unsupported member")


def extract_verified(path: Path, root: Path) -> tuple[PortableManifest, str]:
    if path.is_symlink() or not path.is_file():
        raise ValueError("Portable archive must be a regular local file")
    before = _signature(path)
    expected_count = _directory_bounds(path)
    with ZipFile(path) as archive:
        members = archive.infolist()
        names = [member.filename for member in members]
        if (
            len(names) != expected_count
            or len(names) != len(set(names))
            or "manifest.json" not in names
        ):
            raise ValueError("Portable archive has duplicate or missing members")
        manifest_info = archive.getinfo("manifest.json")
        _check_member(manifest_info, MAX_MANIFEST_BYTES)
        raw = archive.read(manifest_info)
        manifest = PortableManifest.model_validate_json(raw)
        files = manifest.files()
        if set(names) != {*files, "manifest.json"}:
            raise ValueError("Portable archive contains unexpected or missing members")
        for name, receipt in files.items():
            info = archive.getinfo(name)
            _check_member(info, receipt.size_bytes)
            if info.file_size != receipt.size_bytes:
                raise ValueError("Portable archive member size mismatch")
            destination = root / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as reader, destination.open("xb") as writer:
                actual = _transfer(reader, writer, receipt.size_bytes)
            if (
                actual.sha256 != receipt.sha256
                or actual.size_bytes != receipt.size_bytes
            ):
                raise ValueError("Portable archive member digest mismatch")
    if _signature(path) != before:
        raise ValueError("Portable archive changed during verification")
    return manifest, hashlib.sha256(raw).hexdigest()


def write_archive(path: Path, root: Path, manifest: PortableManifest) -> None:
    raw = manifest.model_dump_json().encode()
    if len(raw) > MAX_MANIFEST_BYTES:
        raise ValueError("Portable project manifest exceeds its size limit")
    with ZipFile(path, "x", compression=ZIP_STORED, allowZip64=True) as archive:
        for name in sorted(manifest.files()):
            archive.write(root / name, arcname=name)
        archive.writestr("manifest.json", raw)
    with path.open("r+b") as completed:
        os.fsync(completed.fileno())
