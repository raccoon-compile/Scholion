"""Explicit model-free visual context extraction and lookup."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Annotated, cast

import typer

from scholion.app.app_container import AppContainer
from scholion.core.errors import ScholionError
from scholion.library.visual_evidence import VisualEvidenceService


class VisualCommands:
    def __init__(self, factory: Callable[[typer.Context], AppContainer]) -> None:
        self.factory = factory

    def service(self, context: typer.Context) -> VisualEvidenceService:
        return self.factory(
            cast("typer.Context", context.find_root())
        ).visual_evidence()

    @staticmethod
    def run(operation: Callable[[], object]) -> None:
        try:
            value = operation()
        except ScholionError as exc:
            typer.echo(exc.public_message, err=True)
            raise typer.Exit(code=exc.exit_code) from None
        except ValueError as exc:
            raise typer.BadParameter(str(exc)) from exc
        typer.echo(json.dumps(value, ensure_ascii=False))

    def build(
        self,
        context: typer.Context,
        document_id: str,
        canonical_sha256: Annotated[str, typer.Option("--canonical-sha256")],
        interval_seconds: Annotated[
            float,
            typer.Option(
                help="Minimum seconds between samples (1–60); widened for long videos."
            ),
        ] = 5,
        change_percent: Annotated[
            float,
            typer.Option(
                help="Mean RGB difference from last retained frame (0.1–100%)."
            ),
        ] = 2,
        max_frames: Annotated[
            int, typer.Option(help="Maximum retained thumbnails (1–120).")
        ] = 60,
    ) -> None:
        self.run(
            lambda: (
                self.service(context)
                .build(
                    document_id,
                    canonical_sha256,
                    interval_seconds=interval_seconds,
                    change_percent=change_percent,
                    max_frames=max_frames,
                )
                .model_dump(mode="json")
            )
        )

    def at(
        self,
        context: typer.Context,
        document_id: str,
        canonical_sha256: Annotated[str, typer.Option("--canonical-sha256")],
        seconds: Annotated[float, typer.Option("--seconds")],
    ) -> None:
        self.run(
            lambda: self.service(context).at(document_id, canonical_sha256, seconds)
        )

    def clear(
        self,
        context: typer.Context,
        document_id: str,
        canonical_sha256: Annotated[str, typer.Option("--canonical-sha256")],
    ) -> None:
        self.run(lambda: self.service(context).clear(document_id, canonical_sha256))


def register_visual_commands(
    app: typer.Typer, factory: Callable[[typer.Context], AppContainer]
) -> None:
    commands = VisualCommands(factory)
    visual = typer.Typer(
        help="Build and inspect disposable video thumbnails; original evidence remains unchanged."
    )
    visual.command("build")(commands.build)
    visual.command("at")(commands.at)
    visual.command("clear")(commands.clear)
    app.add_typer(visual, name="visual")
