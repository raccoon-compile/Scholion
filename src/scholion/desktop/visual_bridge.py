"""Read-only, path-free desktop lookup of explicitly generated visual context."""

from pydantic import BaseModel, ConfigDict, Field

from scholion.library.visual_evidence import VisualEvidenceService


class _VisualParams(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    document_id: str = Field(min_length=1, max_length=1024)
    canonical_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    seconds: float = Field(ge=0)


def dispatch_visual(
    params: dict[str, object], service: VisualEvidenceService
) -> object:
    request = _VisualParams.model_validate(params)
    return service.at(request.document_id, request.canonical_sha256, request.seconds)
