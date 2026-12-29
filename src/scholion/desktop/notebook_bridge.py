"""Closed, path-free desktop protocol for notebooks."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from scholion.library.notebook_contracts import MAX_BODY, MAX_ID, MAX_LIST, MAX_TITLE
from scholion.library.notebook_presentation import (
    notebook_dict,
    reference_dict,
    summary_dict,
)
from scholion.library.notebook_service import NotebookService
from scholion.library.notebook_templates import template_catalog


class _Params(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class _List(_Params):
    limit: int = Field(default=50, ge=1, le=MAX_LIST)


class _Create(_Params):
    title: str = Field(min_length=1, max_length=MAX_TITLE)
    body: str = Field(default="", max_length=MAX_BODY)


class _Read(_Params):
    notebook_id: str = Field(min_length=1, max_length=MAX_ID)
    revision: int | None = Field(default=None, ge=1, le=2**53 - 1)


class _History(_List):
    notebook_id: str = Field(min_length=1, max_length=MAX_ID)


class _Save(_Create):
    notebook_id: str = Field(min_length=1, max_length=MAX_ID)
    expected_revision: int = Field(ge=1, le=2**53 - 1)


class _Cite(_Params):
    notebook_id: str = Field(min_length=1, max_length=MAX_ID)
    expected_revision: int = Field(ge=1, le=2**53 - 1)
    note_id: str = Field(min_length=1, max_length=MAX_ID)
    expected_note_updated_at: str = Field(min_length=1, max_length=MAX_ID)


class _Verify(_Read):
    reference_id: str = Field(min_length=1, max_length=MAX_ID)


def dispatch_notebook(
    method: str, params: dict[str, object], service: NotebookService
) -> object:
    if method == "workspace.research.notebook.templates":
        _Params.model_validate(params)
        return template_catalog()
    if method == "workspace.research.notebook.list":
        return [
            summary_dict(item)
            for item in service.list(limit=_List.model_validate(params).limit)
        ]
    if method == "workspace.research.notebook.create":
        create = _Create.model_validate(params)
        return notebook_dict(service.create(create.title, create.body))
    if method == "workspace.research.notebook.read":
        read = _Read.model_validate(params)
        return notebook_dict(service.read(read.notebook_id, read.revision))
    if method == "workspace.research.notebook.history":
        history = _History.model_validate(params)
        return [
            summary_dict(item)
            for item in service.history(history.notebook_id, limit=history.limit)
        ]
    if method == "workspace.research.notebook.save":
        save = _Save.model_validate(params)
        return notebook_dict(
            service.save(
                save.notebook_id, save.expected_revision, save.title, save.body
            )
        )
    if method == "workspace.research.notebook.cite":
        cite = _Cite.model_validate(params)
        return notebook_dict(
            service.insert_note_reference(
                cite.notebook_id,
                cite.expected_revision,
                cite.note_id,
                cite.expected_note_updated_at,
            )
        )
    if method == "workspace.research.notebook.verify":
        verify = _Verify.model_validate(params)
        result = service.open_reference(
            verify.notebook_id, verify.reference_id, verify.revision
        )
        return {"reference": reference_dict(result.reference), "status": result.status}
    if method == "workspace.research.notebook.export":
        export = _Read.model_validate(params)
        return {"text": service.export_text(export.notebook_id, export.revision)}
    raise ValueError("Unsupported notebook desktop method")
