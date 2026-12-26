"""Stable local layout for restored projects."""

from pathlib import Path

from scholion.workspace.models import WorkspacePaths


def project_paths(root: Path) -> WorkspacePaths:
    return WorkspacePaths(
        root / "state", root / "cache", root / "cache" / "models", root / "output"
    )


def restored_history(state_dir: Path) -> Path:
    return state_dir / "portable-evidence" / "history"


def restored_media(state_dir: Path) -> Path:
    return state_dir / "portable-evidence" / "media"


def relocated_source(state_dir: Path, source_sha256: str) -> Path | None:
    """Find only an unambiguous, locally restored recording by its content identity."""
    root = restored_media(state_dir)
    if root.is_symlink() or root.parent.is_symlink() or not root.is_dir():
        return None
    if len(source_sha256) != 64 or any(
        c not in "0123456789abcdef" for c in source_sha256
    ):
        return None
    matches = [
        path
        for path in root.glob(f"{source_sha256}.*")
        if path.is_file() and not path.is_symlink()
    ]
    return matches[0] if len(matches) == 1 else None
