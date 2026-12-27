"""Versioned, closed backup inventory. Paths are generated from identities."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

DIGEST = r"^[0-9a-f]{64}$"
MAX_CANONICAL_BYTES = 256 * 1024**2
MAX_RESEARCH_BYTES = 2 * 1024**3
MAX_LABEL_BYTES = 16 * 1024**2
MAX_MANIFEST_BYTES = 16 * 1024**2
MAX_MEMBERS = 20_000
MAX_TOTAL_BYTES = 64 * 1024**3


class FileReceipt(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    sha256: str = Field(pattern=DIGEST)
    size_bytes: int = Field(ge=1, le=MAX_TOTAL_BYTES)


class CanonicalReceipt(FileReceipt):
    document_id: str = Field(min_length=1, max_length=1024)
    source_sha256: str = Field(pattern=DIGEST)
    current: bool

    @property
    def member(self) -> str:
        return f"canonical/{self.sha256}.json"


class MediaReceipt(FileReceipt):
    extension: str = Field(pattern=r"^[a-z0-9]{1,10}$")

    @property
    def member(self) -> str:
        return f"media/{self.sha256}.{self.extension}"


class PortableManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    format: Literal["scholion-portable-project"]
    schema_version: Literal[1]
    app_version: str = Field(min_length=1, max_length=128)
    research: FileReceipt
    speaker_labels: FileReceipt
    canonical: tuple[CanonicalReceipt, ...]
    media: tuple[MediaReceipt, ...]

    @model_validator(mode="after")
    def validate_inventory(self) -> "PortableManifest":
        current = [item.document_id for item in self.canonical if item.current]
        canon = {item.sha256 for item in self.canonical}
        media = {item.sha256 for item in self.media}
        sources = {item.source_sha256 for item in self.canonical}
        if (
            len(current) != len(set(current))
            or len(canon) != len(self.canonical)
            or len(media) != len(self.media)
            or not media <= sources
            or len(canon) + len(media) + 3 > MAX_MEMBERS
            or self.research.size_bytes > MAX_RESEARCH_BYTES
            or self.speaker_labels.size_bytes > MAX_LABEL_BYTES
            or any(item.size_bytes > MAX_CANONICAL_BYTES for item in self.canonical)
            or sum(item.size_bytes for item in self.files().values()) > MAX_TOTAL_BYTES
        ):
            raise ValueError("Invalid portable project inventory")
        return self

    def files(self) -> dict[str, FileReceipt]:
        return {
            "research.sqlite3": self.research,
            "speaker-labels.json": self.speaker_labels,
            **{item.member: item for item in self.canonical},
            **{item.member: item for item in self.media},
        }

    def preview(self) -> dict[str, object]:
        sources = {item.source_sha256 for item in self.canonical}
        included = {item.sha256 for item in self.media}
        return {
            "schema_version": self.schema_version,
            "app_version": self.app_version,
            "current_documents": sum(item.current for item in self.canonical),
            "historical_generations": sum(not item.current for item in self.canonical),
            "included_sources": sorted(included),
            "missing_sources": sorted(sources - included),
            "total_bytes": sum(item.size_bytes for item in self.files().values()),
        }
