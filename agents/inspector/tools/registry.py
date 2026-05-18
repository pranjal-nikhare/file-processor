"""
Single source of truth for the File Inspector tool catalog.

  TOOL_FILE_TYPES   tool_name → set[FileType] it applies to
  run_tools(...)    dispatches a list of tool names to the right per-type runner
                    for a given file, returning the merged fields + warnings.

Tool names are type-prefixed (e.g. `excel.sheets_overview`). If the planner
asks for a tool that doesn't match the file's type, it is silently skipped.
"""

from __future__ import annotations
from pathlib import Path

from agents.state import FileType
from agents.inspector.tools import excel as _excel
from agents.inspector.tools import csv as _csv
from agents.inspector.tools import pdf as _pdf
from agents.inspector.tools import docx as _docx
from agents.inspector.tools import image as _image


# Tool name → file types it applies to. Used to filter step.tools per file.
TOOL_FILE_TYPES: dict[str, set[FileType]] = {
    # Excel
    "excel.sheets_overview":  {FileType.EXCEL_XLSX, FileType.EXCEL_XLS},
    "excel.sheets_sample":    {FileType.EXCEL_XLSX, FileType.EXCEL_XLS},
    "excel.has_formulas":     {FileType.EXCEL_XLSX, FileType.EXCEL_XLS},
    "excel.has_named_ranges": {FileType.EXCEL_XLSX, FileType.EXCEL_XLS},
    # CSV
    "csv.encoding":  {FileType.CSV},
    "csv.dialect":   {FileType.CSV},
    "csv.row_count": {FileType.CSV},
    "csv.sample":    {FileType.CSV},
    # PDF
    "pdf.basic_metadata":  {FileType.PDF},
    "pdf.scan_and_images": {FileType.PDF},
    "pdf.tables_overview": {FileType.PDF},
    # DOCX
    "docx.structure":     {FileType.DOCX},
    "docx.tables_sample": {FileType.DOCX},
    # Image
    "image.basic":                {FileType.IMAGE_JPEG, FileType.IMAGE_PNG, FileType.IMAGE_TIFF},
    "image.likely_contains_text": {FileType.IMAGE_JPEG, FileType.IMAGE_PNG, FileType.IMAGE_TIFF},
}


_RUNNERS = {
    "excel": _excel.run,
    "csv":   _csv.run,
    "pdf":   _pdf.run,
    "docx":  _docx.run,
    "image": _image.run,
}


def tools_for_type(file_type: FileType, requested: list[str]) -> list[str]:
    """Filter `requested` down to tools that apply to `file_type`."""
    return [t for t in requested if file_type in TOOL_FILE_TYPES.get(t, set())]


def run_tools(file_type: FileType, path: Path, tool_names: list[str]) \
        -> tuple[dict, list[str], bool]:
    """
    Run `tool_names` (already filtered to this file_type) against `path`.
    Returns (merged_fields, warnings, is_corrupt).
    """
    if not tool_names:
        return {}, [], False

    prefix = tool_names[0].split(".", 1)[0]
    runner = _RUNNERS.get(prefix)
    if runner is None:
        return {}, [f"no runner for tool prefix '{prefix}'"], False
    return runner(path, tool_names)
