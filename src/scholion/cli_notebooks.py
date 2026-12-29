"""Model-free notebook commands with path-free output and explicit revisions."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Annotated, cast

import typer

from scholion.app.app_container import AppContainer
from scholion.core.errors import ScholionError
from scholion.library.notebook_presentation import (
    notebook_dict,
    reference_dict,
    summary_dict,
)
from scholion.library.notebook_service import NotebookService
from scholion.library.notebook_templates import template_body, template_catalog


class NotebookCommands:
    def __init__(self, factory: Callable[[typer.Context], AppContainer]) -> None:
        self.factory = factory

    def service(self, context: typer.Context) -> NotebookService:
        return self.factory(
            cast("typer.Context", context.find_root())
        ).notebook_service()

    @staticmethod
    def run(operation: Callable[[], object], *, raw: bool = False) -> None:
        try:
            value = operation()
        except ScholionError as exc:
            typer.echo(exc.public_message, err=True)
            raise typer.Exit(code=exc.exit_code) from None
        except ValueError as exc:
            raise typer.BadParameter(str(exc)) from exc
        typer.echo(str(value) if raw else json.dumps(value, ensure_ascii=False))

    def create(
        self,
        context: typer.Context,
        title: str,
        body: Annotated[str, typer.Option()] = "",
        template: Annotated[str | None, typer.Option()] = None,
    ) -> None:
        def operation() -> dict[str, object]:
            if template is not None and body:
                raise ValueError("Use either --template or --body, not both")
            initial_body = template_body(template) if template is not None else body
            return notebook_dict(self.service(context).create(title, initial_body))

        self.run(operation)

    def templates(self) -> None:
        self.run(template_catalog)

    def list_notebooks(
        self, context: typer.Context, limit: Annotated[int, typer.Option()] = 50
    ) -> None:
        self.run(
            lambda: [
                summary_dict(item) for item in self.service(context).list(limit=limit)
            ]
        )

    def read(
        self,
        context: typer.Context,
        notebook_id: str,
        revision: Annotated[int | None, typer.Option()] = None,
    ) -> None:
        self.run(
            lambda: notebook_dict(self.service(context).read(notebook_id, revision))
        )

    def history(
        self,
        context: typer.Context,
        notebook_id: str,
        limit: Annotated[int, typer.Option()] = 50,
    ) -> None:
        self.run(
            lambda: [
                summary_dict(item)
                for item in self.service(context).history(notebook_id, limit=limit)
            ]
        )

    def save(
        self,
        context: typer.Context,
        notebook_id: str,
        expected_revision: Annotated[int, typer.Option()],
        title: Annotated[str, typer.Option()],
        body: Annotated[str, typer.Option()],
    ) -> None:
        self.run(
            lambda: notebook_dict(
                self.service(context).save(notebook_id, expected_revision, title, body)
            )
        )

    def cite_note(
        self,
        context: typer.Context,
        notebook_id: str,
        note_id: str,
        expected_revision: Annotated[int, typer.Option()],
        expected_note_updated_at: Annotated[str, typer.Option()],
    ) -> None:
        self.run(
            lambda: notebook_dict(
                self.service(context).insert_note_reference(
                    notebook_id, expected_revision, note_id, expected_note_updated_at
                )
            )
        )

    def verify_reference(
        self,
        context: typer.Context,
        notebook_id: str,
        reference_id: str,
        revision: Annotated[int | None, typer.Option()] = None,
    ) -> None:
        def operation() -> dict[str, object]:
            view = self.service(context).open_reference(
                notebook_id, reference_id, revision
            )
            return {"reference": reference_dict(view.reference), "status": view.status}

        self.run(operation)

    def export_text(
        self,
        context: typer.Context,
        notebook_id: str,
        revision: Annotated[int | None, typer.Option()] = None,
    ) -> None:
        self.run(
            lambda: self.service(context).export_text(notebook_id, revision), raw=True
        )


def register_notebook_commands(
    library_app: typer.Typer, factory: Callable[[typer.Context], AppContainer]
) -> None:
    app = typer.Typer(
        help="Create and revise research notebooks with verified evidence references."
    )
    library_app.add_typer(app, name="notebooks")
    commands = NotebookCommands(factory)
    app.command("create")(commands.create)
    app.command("templates")(commands.templates)
    app.command("list")(commands.list_notebooks)
    app.command("read")(commands.read)
    app.command("history")(commands.history)
    app.command("save")(commands.save)
    app.command("cite-note")(commands.cite_note)
    app.command("verify-reference")(commands.verify_reference)
    app.command("export-text")(commands.export_text)
