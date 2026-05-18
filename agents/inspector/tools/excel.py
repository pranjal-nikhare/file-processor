"""
Excel tools — xlsx via openpyxl, xls via xlrd.

Each tool is a method on _ExcelCtx that returns a dict of partial ExcelMeta
fields. Tools share one workbook open per file.
"""

from __future__ import annotations
from pathlib import Path
from typing import Callable

from agents.inspector.tools.limits import (
    MAX_SAMPLE_COLS, sample_rows,
)


class _ExcelCtx:
    """Holds one workbook open. xlsx and xls share the same tool surface."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.warnings: list[str] = []
        self._is_xls = path.suffix.lower() == ".xls"
        if self._is_xls:
            import xlrd
            self._wb_xls = xlrd.open_workbook(str(path), on_demand=True, formatting_info=False)
            self._wb = None
        else:
            from openpyxl import load_workbook
            self._wb = load_workbook(path, read_only=False, data_only=False)
            self._wb_xls = None

    # ── sheet enumeration helpers ─────────────────────────────────────

    def _sheet_names(self) -> list[str]:
        if self._is_xls:
            return self._wb_xls.sheet_names()
        return list(self._wb.sheetnames)

    def _sheet_shape(self, name: str) -> tuple[int, int]:
        if self._is_xls:
            ws = self._wb_xls.sheet_by_name(name)
            return ws.nrows, ws.ncols
        ws = self._wb[name]
        return (ws.max_row or 0), (ws.max_column or 0)

    # ── tools ─────────────────────────────────────────────────────────

    def sheets_overview(self) -> dict:
        names = self._sheet_names()
        sheets = {}
        for name in names:
            r, c = self._sheet_shape(name)
            sheets[name] = {"row_count": r, "col_count": c}
            if r == 0 or c == 0:
                self.warnings.append(f"Sheet '{name}' is empty")
        return {
            "sheet_count": len(names),
            "sheet_names": names,
            "sheets": sheets,
        }

    def sheets_sample(self) -> dict:
        names = self._sheet_names()
        sheets = {}
        for name in names:
            r, c = self._sheet_shape(name)
            if r == 0 or c == 0:
                sheets[name] = {"first_n_rows": []}
                continue
            if c > 1000:
                self.warnings.append(
                    f"Sheet '{name}' has {c} columns, sample capped at {MAX_SAMPLE_COLS}"
                )
            merged, rows = self._merged_and_rows(name, r, c)
            empty_rows = [i for i, row in enumerate(rows) if all(v in (None, "") for v in row)]
            empty_cols = _empty_col_indices(rows)
            sheets[name] = {
                "merged_ranges": merged,
                "first_n_rows": rows,
                "empty_row_indices": empty_rows,
                "empty_col_indices": empty_cols,
                "hints": _derive_hints(rows, merged),
            }
        return {"sheets": sheets}

    def has_formulas(self) -> dict:
        if self._is_xls:
            # xlrd doesn't surface raw formula text without formatting_info=True.
            # Use a string-prefix heuristic over the first sheet's sample.
            names = self._sheet_names()
            for name in names[:1]:
                ws = self._wb_xls.sheet_by_name(name)
                for r in range(min(ws.nrows, 20)):
                    for c in range(min(ws.ncols, 20)):
                        v = ws.cell_value(r, c)
                        if isinstance(v, str) and v.startswith("="):
                            return {"has_formulas": True}
            return {"has_formulas": False}

        # xlsx: scan first 100 non-empty cells across all sheets
        for name in self._wb.sheetnames:
            ws = self._wb[name]
            if getattr(ws, "formula_attributes", None):
                return {"has_formulas": True}
            seen = 0
            for row in ws.iter_rows(values_only=False):
                for cell in row:
                    if cell.value is not None:
                        if isinstance(cell.value, str) and cell.value.startswith("="):
                            return {"has_formulas": True}
                        seen += 1
                        if seen >= 100:
                            break
                if seen >= 100:
                    break
        return {"has_formulas": False}

    def has_named_ranges(self) -> dict:
        if self._is_xls:
            return {"has_named_ranges": bool(getattr(self._wb_xls, "name_obj_list", None))}
        return {"has_named_ranges": bool(self._wb.defined_names)}

    # ── row/merge readers ─────────────────────────────────────────────

    def _merged_and_rows(self, name: str, r: int, c: int) -> tuple[list[str], list[list]]:
        if self._is_xls:
            ws = self._wb_xls.sheet_by_name(name)
            merged = [
                f"{_a1(r1, c1)}:{_a1(r2 - 1, c2 - 1)}"
                for (r1, r2, c1, c2) in (ws.merged_cells or [])
            ]
            def _iter():
                for ri in range(min(r, 50)):
                    yield [ws.cell_value(ri, ci) for ci in range(min(c, MAX_SAMPLE_COLS))]
            rows = sample_rows(_iter())
            return merged, rows

        ws = self._wb[name]
        merged = [str(rng) for rng in ws.merged_cells.ranges]
        rows = sample_rows(ws.iter_rows(
            min_row=1, max_row=min(r, 50),
            max_col=min(c, MAX_SAMPLE_COLS),
            values_only=True,
        ))
        return merged, rows


# ── shared helpers ────────────────────────────────────────────────────


def _empty_col_indices(rows: list[list]) -> list[int]:
    if not rows:
        return []
    width = max(len(r) for r in rows)
    return [
        c for c in range(width)
        if all(c >= len(r) or r[c] in (None, "") for r in rows)
    ]


def _derive_hints(rows: list[list], merged_ranges: list[str]) -> dict:
    if not rows:
        return {"confidence": "low"}
    first = rows[0]
    if first:
        null_share = sum(1 for v in first if v in (None, "")) / len(first)
        row_1_merged = any(_merged_includes_row(r, 0) for r in merged_ranges)
        if null_share >= 0.5 and row_1_merged and len(rows) > 1:
            return {
                "likely_title_rows": [0],
                "likely_header_row": 1,
                "confidence": "high",
            }
    if first and all(isinstance(v, str) and v.strip() for v in first):
        return {"likely_header_row": 0, "confidence": "medium"}
    return {"confidence": "low"}


def _merged_includes_row(range_str: str, row_idx: int) -> bool:
    try:
        start, end = range_str.split(":")
        start_row = int("".join(ch for ch in start if ch.isdigit())) - 1
        end_row = int("".join(ch for ch in end if ch.isdigit())) - 1
        return start_row <= row_idx <= end_row
    except (ValueError, IndexError):
        return False


def _a1(row: int, col: int) -> str:
    letters = ""
    n = col
    while True:
        letters = chr(ord("A") + (n % 26)) + letters
        n = n // 26 - 1
        if n < 0:
            break
    return f"{letters}{row + 1}"


# ── tool registry ─────────────────────────────────────────────────────


TOOLS: dict[str, Callable[[_ExcelCtx], dict]] = {
    "excel.sheets_overview":  _ExcelCtx.sheets_overview,
    "excel.sheets_sample":    _ExcelCtx.sheets_sample,
    "excel.has_formulas":     _ExcelCtx.has_formulas,
    "excel.has_named_ranges": _ExcelCtx.has_named_ranges,
}


def run(path: Path, tool_names: list[str]) -> tuple[dict, list[str], bool]:
    """Open the workbook once, run each requested tool, merge fields. Returns
    (merged_fields, warnings, is_corrupt)."""
    try:
        ctx = _ExcelCtx(path)
    except Exception as e:
        return {}, [f"excel open failed: {e}"], True

    merged: dict = {}
    for name in tool_names:
        fn = TOOLS.get(name)
        if fn is None:
            continue
        try:
            result = fn(ctx)
        except Exception as e:
            ctx.warnings.append(f"{name} failed: {e}")
            continue
        _deep_merge(merged, result)
    return merged, ctx.warnings, False


def _deep_merge(into: dict, src: dict) -> None:
    """Shallow merge — but recurse one level deep into the `sheets` dict so
    overview's row_count and sample's merged_ranges live on the same SheetSample."""
    for k, v in src.items():
        if k == "sheets" and isinstance(v, dict) and isinstance(into.get(k), dict):
            for sname, sdata in v.items():
                bucket = into[k].setdefault(sname, {})
                bucket.update(sdata)
        else:
            into[k] = v
