from __future__ import annotations
import subprocess
import sys
import venv
from pathlib import Path

VENV_ROOT = Path("execution_env/.venvs").resolve()


def _venv_python(venv_dir: Path) -> Path:
    if sys.platform == "win32":
        return venv_dir / "Scripts" / "python.exe"
    return venv_dir / "bin" / "python"


def ensure_venv(name: str, packages: list[str]) -> Path:
    """Create execution_env/.venvs/{name} with packages installed (idempotent).

    Returns the path to the venv's python interpreter. A sentinel file marks
    a fully-installed venv so re-runs skip the install step.
    """
    venv_dir = VENV_ROOT / name
    sentinel = venv_dir / ".installed"
    python = _venv_python(venv_dir)

    if sentinel.exists() and python.exists():
        return python

    venv_dir.parent.mkdir(parents=True, exist_ok=True)
    if not python.exists():
        venv.create(venv_dir, with_pip=True)

    subprocess.run(
        [
            str(python), "-m", "pip", "install",
            "--disable-pip-version-check", "--quiet",
            *packages,
        ],
        check=True,
    )
    sentinel.write_text("ok")
    return python


def write_and_run(
    code: str,
    files_dir: str | Path,
    script_name: str,
    timeout: int = 60,
    python_executable: str | Path | None = None,
) -> tuple[str, str]:
    """Write code to files_dir/script_name, execute it, return (stdout, stderr)."""
    script_path = Path(files_dir) / script_name
    script_path.write_text(code, encoding="utf-8")

    proc = subprocess.run(
        [str(python_executable or sys.executable), str(script_path)],
        capture_output=True,
        text=True,
        timeout=timeout,
        cwd=str(Path(files_dir)),
    )
    return proc.stdout, proc.stderr
