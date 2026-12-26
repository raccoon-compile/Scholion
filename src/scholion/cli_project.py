"""Explicit offline project backup, verification and fresh restore commands."""

import json
from collections.abc import Callable
from pathlib import Path
from typing import Annotated, cast

import typer

from scholion.app.app_container import AppContainer
from scholion.core.errors import ScholionError
from scholion.library.portable_project import PortableProjectService


def register_project_commands(
    app: typer.Typer, container_factory: Callable[[typer.Context], AppContainer]
) -> None:
    project = typer.Typer(
        help="Create and verify portable authoritative research backups."
    )
    app.add_typer(project, name="project")

    @project.command("backup")
    def backup(
        context: typer.Context,
        archive: Path,
        historical: Annotated[
            list[Path] | None,
            typer.Option(
                "--historical",
                help="Additional exact historical canonical file; repeat as needed.",
            ),
        ] = None,
        media: Annotated[
            list[Path] | None,
            typer.Option(
                "--media",
                help="Explicit original recording to include; repeat as needed.",
            ),
        ] = None,
    ) -> None:
        container = container_factory(cast("typer.Context", context.find_root()))
        try:
            result = PortableProjectService(container.file_manager()).backup(
                container.transcript_library(),
                container.workspace_paths(),
                archive,
                history=tuple(historical or ()),
                media=tuple(media or ()),
            )
        except ScholionError as exc:
            typer.echo(exc.public_message, err=True)
            raise typer.Exit(exc.exit_code) from exc
        typer.echo(json.dumps(result, indent=2))

    @project.command("verify")
    def verify(context: typer.Context, archive: Path) -> None:
        container = container_factory(cast("typer.Context", context.find_root()))
        try:
            result = PortableProjectService(container.file_manager()).verify(archive)
        except ScholionError as exc:
            typer.echo(exc.public_message, err=True)
            raise typer.Exit(exc.exit_code) from exc
        typer.echo(json.dumps(result, indent=2))

    @project.command("restore")
    def restore(
        context: typer.Context,
        archive: Path,
        destination: Path,
        manifest_sha256: Annotated[
            str,
            typer.Option(
                "--manifest-sha256",
                help="Manifest digest from a successful project verify.",
            ),
        ],
    ) -> None:
        container = container_factory(cast("typer.Context", context.find_root()))
        try:
            result = PortableProjectService(container.file_manager()).restore(
                archive, destination, expected_manifest_sha256=manifest_sha256
            )
        except ScholionError as exc:
            typer.echo(exc.public_message, err=True)
            raise typer.Exit(exc.exit_code) from exc
        typer.echo(json.dumps(result, indent=2))
