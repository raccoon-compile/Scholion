import pytest
from pydantic import ValidationError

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


def _inventory():
    return {
        "format": "scholion-portable-project",
        "schema_version": 1,
        "app_version": "1.0.0",
        "research": FileReceipt(sha256="a" * 64, size_bytes=12),
        "speaker_labels": FileReceipt(sha256="b" * 64, size_bytes=8),
        "canonical": (
            CanonicalReceipt(
                sha256="c" * 64,
                size_bytes=20,
                document_id="document",
                source_sha256="d" * 64,
                current=True,
            ),
            CanonicalReceipt(
                sha256="e" * 64,
                size_bytes=10,
                document_id="document",
                source_sha256="f" * 64,
                current=False,
            ),
        ),
        "media": (MediaReceipt(sha256="d" * 64, size_bytes=30, extension="wav"),),
    }


def test_closed_inventory_preview() -> None:
    manifest = PortableManifest(**_inventory())
    assert PortableManifest.model_validate_json(manifest.model_dump_json()) == manifest
    assert manifest.preview() == {
        "schema_version": 1,
        "app_version": "1.0.0",
        "current_documents": 1,
        "historical_generations": 1,
        "included_sources": ["d" * 64],
        "missing_sources": ["f" * 64],
        "total_bytes": 80,
    }
    assert set(manifest.files()) == {
        "research.sqlite3",
        "speaker-labels.json",
        f"canonical/{'c' * 64}.json",
        f"canonical/{'e' * 64}.json",
        f"media/{'d' * 64}.wav",
    }


@pytest.mark.parametrize(
    "operation",
    [
        "duplicate_current",
        "duplicate_canonical",
        "duplicate_media",
        "unknown_source",
        "research_limit",
        "label_limit",
        "canonical_limit",
        "total_limit",
    ],
)
def test_reject_invalid_inventory(operation: str) -> None:
    data = _inventory()
    canon = data["canonical"]
    media = data["media"]
    if operation == "duplicate_current":
        data["canonical"] = (canon[0], canon[1].model_copy(update={"current": True}))
    elif operation == "duplicate_canonical":
        data["canonical"] = (canon[0], canon[0].model_copy(update={"current": False}))
    elif operation == "duplicate_media":
        data["media"] = (media[0], media[0])
    elif operation == "unknown_source":
        data["media"] = (media[0].model_copy(update={"sha256": "9" * 64}),)
    elif operation == "research_limit":
        data["research"] = data["research"].model_copy(
            update={"size_bytes": MAX_RESEARCH_BYTES + 1}
        )
    elif operation == "label_limit":
        data["speaker_labels"] = data["speaker_labels"].model_copy(
            update={"size_bytes": MAX_LABEL_BYTES + 1}
        )
    elif operation == "canonical_limit":
        data["canonical"] = (
            canon[0].model_copy(update={"size_bytes": MAX_CANONICAL_BYTES + 1}),
        )
    elif operation == "total_limit":
        data["media"] = (media[0].model_copy(update={"size_bytes": MAX_TOTAL_BYTES}),)
    with pytest.raises(ValidationError):
        PortableManifest(**data)


@pytest.mark.parametrize("size", [0, -1, MAX_TOTAL_BYTES + 1])
def test_receipt_bounds(size: int) -> None:
    with pytest.raises(ValidationError):
        FileReceipt(sha256="a" * 64, size_bytes=size)


@pytest.mark.parametrize("extension", ["../wav", "WAV", "", "abcdefghijk"])
def test_receipt_extension(extension: str) -> None:
    with pytest.raises(ValidationError):
        MediaReceipt(sha256="a" * 64, size_bytes=1, extension=extension)


@pytest.mark.parametrize("change", [{"schema_version": 2}, {"extra": "reject"}])
def test_closed_schema(change: dict) -> None:
    with pytest.raises(ValidationError):
        PortableManifest(**(_inventory() | change))


def test_member_count_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    import scholion.library.portable_contracts as contracts

    monkeypatch.setattr(contracts, "MAX_MEMBERS", 6)
    assert PortableManifest(**_inventory()).canonical
    monkeypatch.setattr(contracts, "MAX_MEMBERS", 5)
    with pytest.raises(ValidationError):
        PortableManifest(**_inventory())


def test_v1_limits_are_stable() -> None:
    from scholion.library.portable_contracts import MAX_MANIFEST_BYTES, MAX_MEMBERS

    assert MAX_CANONICAL_BYTES == 268_435_456
    assert MAX_RESEARCH_BYTES == 2_147_483_648
    assert MAX_LABEL_BYTES == 16_777_216
    assert MAX_MANIFEST_BYTES == 16_777_216
    assert MAX_MEMBERS == 20_000
    assert MAX_TOTAL_BYTES == 68_719_476_736


def test_valid_at_exact_limits() -> None:
    assert FileReceipt(sha256="a" * 64, size_bytes=1).size_bytes == 1
    assert (
        FileReceipt(sha256="a" * 64, size_bytes=MAX_TOTAL_BYTES).size_bytes
        == MAX_TOTAL_BYTES
    )
    data = _inventory()
    data["research"] = FileReceipt(sha256="a" * 64, size_bytes=MAX_RESEARCH_BYTES)
    data["speaker_labels"] = FileReceipt(sha256="b" * 64, size_bytes=MAX_LABEL_BYTES)
    data["canonical"] = (
        CanonicalReceipt(
            sha256="c" * 64,
            size_bytes=MAX_CANONICAL_BYTES,
            document_id="x" * 1024,
            source_sha256="d" * 64,
            current=True,
        ),
    )
    remaining = (
        MAX_TOTAL_BYTES - MAX_RESEARCH_BYTES - MAX_LABEL_BYTES - MAX_CANONICAL_BYTES
    )
    data["media"] = (
        MediaReceipt(sha256="d" * 64, size_bytes=remaining, extension="wav"),
    )
    data["app_version"] = "x" * 128
    manifest = PortableManifest(**data)
    assert manifest.preview()["total_bytes"] == MAX_TOTAL_BYTES
    assert manifest.preview()["current_documents"] == 1
    assert manifest.preview()["historical_generations"] == 0


@pytest.mark.parametrize("digest", ["", "x" * 64, "a" * 63, "a" * 65, "A" * 64])
def test_both_digest_fields_reject_invalid_values(digest: str) -> None:
    with pytest.raises(ValidationError):
        FileReceipt(sha256=digest, size_bytes=1)
    with pytest.raises(ValidationError):
        CanonicalReceipt(
            sha256="c" * 64,
            size_bytes=1,
            document_id="d",
            source_sha256=digest,
            current=True,
        )


@pytest.mark.parametrize("name", ["", "x" * 1025])
def test_document_id_bounds(name: str) -> None:
    with pytest.raises(ValidationError):
        CanonicalReceipt(
            sha256="c" * 64,
            size_bytes=1,
            document_id=name,
            source_sha256="d" * 64,
            current=True,
        )


@pytest.mark.parametrize("version", ["", "x" * 129])
def test_app_version_bounds(version: str) -> None:
    with pytest.raises(ValidationError):
        PortableManifest(**(_inventory() | {"app_version": version}))


def test_strict_and_immutable_receipts() -> None:
    receipt = FileReceipt(sha256="a" * 64, size_bytes=1)
    with pytest.raises(ValidationError):
        receipt.size_bytes = 2
    with pytest.raises(ValidationError):
        FileReceipt.model_validate({"sha256": "a" * 64, "size_bytes": "1"})
    with pytest.raises(ValidationError):
        FileReceipt.model_validate({"sha256": "a" * 64, "size_bytes": 1, "extra": "no"})
    with pytest.raises(ValidationError):
        FileReceipt.model_validate({"size_bytes": 1})
    manifest = PortableManifest(**(_inventory() | {"app_version": "x"}))
    with pytest.raises(ValidationError):
        manifest.app_version = "new"
    with pytest.raises(ValidationError):
        PortableManifest.model_validate(_inventory() | {"canonical": []})
    missing = _inventory()
    del missing["app_version"]
    with pytest.raises(ValidationError):
        PortableManifest(**missing)
    for key in ("document_id", "source_sha256"):
        raw = _inventory()["canonical"][0].model_dump()
        del raw[key]
        with pytest.raises(ValidationError):
            CanonicalReceipt.model_validate(raw)
    with pytest.raises(ValidationError, match="Invalid portable project inventory"):
        PortableManifest(
            **(
                _inventory()
                | {
                    "media": (
                        MediaReceipt(sha256="9" * 64, size_bytes=1, extension="wav"),
                    )
                }
            )
        )
