import subprocess

import pytest
from scripts import bootstrap_python as bootstrap


@pytest.fixture
def checkout(tmp_path, monkeypatch):
    root = tmp_path / "Scholion – research"
    root.mkdir()
    scripts = root / "scripts"
    scripts.mkdir()
    monkeypatch.setattr(bootstrap, "__file__", str(scripts / "bootstrap_python.py"))
    for name in ("pyproject.toml", "uv.lock"):
        (root / name).touch()
    return root


@pytest.mark.parametrize(
    ("args", "flags"),
    [
        ([], ("sync", "--locked", "--extra", "transcription")),
        (["--profile", "processing"], ("sync", "--locked", "--extra", "transcription")),
        (["--profile", "research"], ("sync", "--locked", "--no-dev")),
    ],
)
def test_bootstrap_profiles_and_retry_preserve_existing_user_files(
    checkout, monkeypatch, args, flags
):
    bin_dir = "Scripts" if bootstrap.os.name == "nt" else "bin"
    suffix = ".exe" if bootstrap.os.name == "nt" else ""
    tool_python = checkout / ".tools" / "uv" / bin_dir / f"python{suffix}"
    project_python = checkout / ".venv" / bin_dir / f"python{suffix}"
    user_file = checkout / "user-research.sqlite3"
    user_file.write_bytes(b"keep exact user bytes")
    calls = []

    def run(*command, cwd=None):
        calls.append((command, cwd))
        if command[1:3] == ("-m", "venv"):
            tool_python.parent.mkdir(parents=True, exist_ok=True)
            tool_python.touch()
        if command[1:2] == ("sync",):
            project_python.parent.mkdir(parents=True, exist_ok=True)
            project_python.touch()

    monkeypatch.setattr(bootstrap, "run", run)
    assert bootstrap.main(args) == 0
    assert any(command[1:] == flags and cwd == checkout for command, cwd in calls)
    assert calls[-1][0] == (str(project_python), "-m", "scholion", "--help")
    calls.clear()
    assert bootstrap.main(args) == 0
    assert not any(command[1:3] == ("-m", "venv") for command, _ in calls)
    assert user_file.read_bytes() == b"keep exact user bytes"


def test_bootstrap_interrupted_sync_reports_retry_without_reset(
    checkout, monkeypatch, capsys
):
    user_file = checkout / "recording.wav"
    user_file.write_bytes(b"original")

    def run(*command, cwd=None):
        if command[1:2] == ("sync",):
            raise subprocess.CalledProcessError(1, command)

    monkeypatch.setattr(bootstrap, "run", run)
    assert bootstrap.main(["--profile", "research"]) == 3
    assert "rerun the same command" in capsys.readouterr().err
    assert user_file.read_bytes() == b"original"


def test_incomplete_checkout_and_bad_profile_do_not_invoke_tools(checkout, monkeypatch):
    (checkout / "uv.lock").unlink()
    monkeypatch.setattr(
        bootstrap,
        "run",
        lambda *args, **kwargs: pytest.fail("unexpected tool execution"),
    )
    assert bootstrap.main(["--profile", "research"]) == 2
    with pytest.raises(SystemExit) as exc:
        bootstrap.main(["--profile", "unknown"])
    assert exc.value.code == 2
