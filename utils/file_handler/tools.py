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

# (magic_prefix, detected_type_name)
_MAGIC_SIGNATURES: list[tuple[bytes, str]] = [
    (b"\x25\x50\x44\x46", "pdf"),
    (b"\x89\x50\x4e\x47\x0d\x0a\x1a\x0a", "png"),
    (b"\xff\xd8\xff", "jpeg"),
    (b"PK\x03\x04", "zip"),                        # xlsx, docx
    (b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1", "ole2"), # xls
    (b"PAR1", "parquet"),
    (b"\x49\x49\x2a\x00", "tiff"),                 # TIFF little-endian
    (b"\x4d\x4d\x00\x2a", "tiff"),                 # TIFF big-endian
]

# Extensions that use a ZIP container (Office Open XML)
_ZIP_CONTAINER_EXTS = frozenset({"xlsx", "docx"})

# Extensions that use OLE2 container (legacy Office)
_OLE2_EXTS = frozenset({"xls"})

# Text-based extensions: no magic bytes, so detected will be None for valid files
_TEXT_EXTS = frozenset({"csv", "json", "xml"})

# Simple one-to-one extension → expected detected type
_EXT_TO_DETECTED: dict[str, str] = {
    "pdf": "pdf",
    "png": "png",
    "jpg": "jpeg",
    "jpeg": "jpeg",
    "tiff": "tiff",
    "parquet": "parquet",
}


def _is_corrupt(path: Path) -> bool:
    if path.stat().st_size == 0:
        return True
    try:
        with open(path, "rb") as f:
            f.read(1)
        return False
    except OSError:
        return True


def _detect_type_from_magic(path: Path) -> str | None:
    try:
        with open(path, "rb") as f:
            header = f.read(16)
    except OSError:
        return None

    for magic, detected in _MAGIC_SIGNATURES:
        if header.startswith(magic):
            return detected

    return None


def _types_are_compatible(extension: str, detected: str) -> bool:
    # _TEXT_EXTS have no magic bytes, so detected=None for genuine text files.
    # This function is only called when detected is not None, so a magic
    # signature found inside a text-extension file is always a mismatch.
    if extension in _ZIP_CONTAINER_EXTS and detected == "zip":
        return True
    if extension in _OLE2_EXTS and detected == "ole2":
        return True
    return _EXT_TO_DETECTED.get(extension) == detected


class FileInfo(TypedDict):
    name: str
    extension: str
    size_bytes: int | None


def inspect_execution_files(execution_path: Path) -> list[FileInfo]:
    """
    List all files in the execution environment with their type and size.
    Raises ValueError if any file's extension does not match its detected type,
    listing all mismatched files in a single message.
    """
    if not execution_path.exists():
        return []

    results: list[FileInfo] = []
    corrupt: list[str] = []
    mismatches: list[str] = []

    for f in execution_path.iterdir():
        if not f.is_file():
            continue

        if _is_corrupt(f):
            corrupt.append(f"'{f.name}'")
            continue

        ext = f.suffix.lstrip(".").lower()
        detected = _detect_type_from_magic(f)
        size = f.stat().st_size

        resolved_ext = ext
        if detected is not None and not _types_are_compatible(ext, detected):
            mismatches.append(
                f"'{f.name}' (extension '.{ext}', detected '{detected}')"
            )
            resolved_ext = detected

        results.append(
            FileInfo(
                name=f.name,
                extension=resolved_ext,
                size_bytes=size if size > _50MB else None,
            )
        )

    if corrupt:
        raise ValueError(
            f"Corrupt file(s) detected - {', '.join(corrupt)} - execution terminated"
        )

    if mismatches:
        raise ValueError(
            f"File type mismatch - {', '.join(mismatches)} - execution terminated"
        )

    return results
