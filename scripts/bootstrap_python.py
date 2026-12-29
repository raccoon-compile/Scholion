from __future__ import annotations

import argparse
import os
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path

UV_VERSION = "0.11.33"


def run(*args: str, cwd: Path | None = None) -> None:
    # Every executable/argument is constructed from repository-controlled paths and
    # fixed literals; no shell is involved and no user-provided command is executed.
    subprocess.run(args, cwd=cwd, check=True)  # noqa: S603


def _sync_args(profile: str) -> tuple[str, ...]:
    if profile == "research":
        return ("sync", "--locked", "--no-dev")
    return ("sync", "--locked", "--extra", "transcription")


def _bootstrap(repo_root: Path, profile: str) -> None:
    tools_root = repo_root / ".tools" / "uv"
    bin_dir = "Scripts" if os.name == "nt" else "bin"
    suffix = ".exe" if os.name == "nt" else ""
    tools_python = tools_root / bin_dir / f"python{suffix}"
    uv_executable = tools_root / bin_dir / f"uv{suffix}"
    project_python = repo_root / ".venv" / bin_dir / f"python{suffix}"

    if not tools_python.exists():
        print(f"Creating project-local uv tool environment at {tools_root}")
        run(sys.executable, "-m", "venv", str(tools_root))

    print(f"Ensuring uv {UV_VERSION} is installed only inside .tools/uv")
    run(
        str(tools_python),
        "-m",
        "pip",
        "install",
        "--disable-pip-version-check",
        f"uv=={UV_VERSION}",
    )

    print(f"Synchronizing Scholion's locked Python environment ({profile})")
    run(str(uv_executable), *_sync_args(profile), cwd=repo_root)
    if not project_python.is_file():
        raise OSError("Bootstrap did not create the project Python interpreter")

    # Exercise the actual CLI import, not just the top-level package marker.
    run(str(project_python), "-m", "scholion", "--help", cwd=repo_root)
    print()
    print(f"Project-local toolchain is ready ({profile}):")
    print(f"  uv tool: {uv_executable}")
    print(f"  project Python: {project_python}")
    print("No system-wide uv installation was required.")
    print(
        "Initialize Scholion if needed, then run its doctor with --scope "
        + profile
        + "."
    )


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Prepare the locked Scholion source environment."
    )
    parser.add_argument(
        "--profile",
        choices=("research", "processing"),
        default="processing",
        help=(
            "research installs core packages only; processing retains the existing "
            "transcription/development environment (default). Exact sync may remove "
            "unselected packages from .venv, never application data."
        ),
    )
    profile = parser.parse_args(argv).profile
    repo_root = Path(__file__).resolve().parents[1]
    if sys.version_info[:2] != (3, 12):
        print(
            "Scholion requires Python 3.12 for source development. "
            f"This bootstrap is running under {sys.version.split()[0]}.",
            file=sys.stderr,
        )
        return 2
    if not all((repo_root / name).is_file() for name in ("pyproject.toml", "uv.lock")):
        print(
            "Scholion checkout is incomplete; restore pyproject.toml and uv.lock.",
            file=sys.stderr,
        )
        return 2
    try:
        _bootstrap(repo_root, profile)
    except (OSError, subprocess.CalledProcessError, KeyboardInterrupt):
        print(
            f"Scholion bootstrap did not complete ({profile}). "
            "Resolve the reported tool/download error and rerun the same command. "
            "Existing recordings, transcripts, and research are not reset.",
            file=sys.stderr,
        )
        return 3
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
