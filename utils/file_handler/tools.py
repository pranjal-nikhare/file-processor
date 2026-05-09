import shutil
from pathlib import Path
from typing import TypedDict

from agents.state import AgentState
from storage.services import download_file

EXECUTION_ENV = Path("execution_env")


def setup_execution_env(state: AgentState, user_id: str) -> Path:
    """
    Create execution_env/{user_id}/{thread_id}/files/ and download all
    files from R2 into it.  Returns the files directory path.
    """
    files_dir = EXECUTION_ENV / state.thread_id / "files"
    files_dir.mkdir(parents=True, exist_ok=True)

    for file in state.files:
        dest = files_dir / file.file_name
        download_file(key=file.r2_key, local_path=str(dest))

    return files_dir


def clear_execution_env(thread_id: str) -> None:
    """
    Completely remove execution_env/{thread_id}/ and everything inside it.
    """
    thread_dir = EXECUTION_ENV / thread_id
    if thread_dir.exists():
        shutil.rmtree(thread_dir)


_50MB = 50 * 1024 * 1024


class FileInfo(TypedDict):
    name: str
    extension: str
    size_bytes: int | None


def inspect_execution_files(execution_path: Path) -> list[FileInfo]:
    """
    List all files in the execution environment with their type and size.
    """
    if not execution_path.exists():
        return []
    return [
        FileInfo(
            name=f.name,
            extension=f.suffix.lstrip(".").lower(),
            size_bytes=size if (size := f.stat().st_size) > _50MB else None,
        )
        for f in execution_path.iterdir()
        if f.is_file()
    ]
