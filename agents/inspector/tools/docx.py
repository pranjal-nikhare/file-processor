"""DOCX tools — python-docx for structure, python's zipfile for the template check."""

from __future__ import annotations
import zipfile
from pathlib import Path
from typing import Callable

from agents.inspector.tools.limits import sample_rows


_TABLE_SAMPLE_LIMIT = 3


class _DocxCtx:

    def __init__(self, path: Path) -> None:
        from docx import Document
        self.path = path
        self.warnings: list[str] = []
        self._doc = Document(str(path))

    # ── tools ─────────────────────────────────────────────────────────

    def structure(self) -> dict:
        return {
            "paragraph_count": len(self._doc.paragraphs),
            "table_count": len(self._doc.tables),
            "section_count": len(self._doc.sections),
            "has_images": self._has_images(),
            "has_headers_footers": self._has_headers_footers(),
            "is_template": self._is_template(),
        }

    def tables_sample(self) -> dict:
        all_tables = self._doc.tables
        out: list[dict] = []
        for idx, t in enumerate(all_tables[:_TABLE_SAMPLE_LIMIT]):
            rows = len(t.rows)
            cols = len(t.columns) if t.columns else 0
            cell_rows = [[c.text for c in r.cells] for r in t.rows]
            first_n = sample_rows(iter(cell_rows))
            out.append({
                "table_index": idx,
                "rows": rows,
                "cols": cols,
                "first_n_rows": first_n,
                "has_merged_cells": self._has_merged_cells(t),
                "hints": (
                    {"likely_header_row": 0, "confidence": "medium"}
                    if first_n and first_n[0] and all(
                        isinstance(c, str) and c.strip() for c in first_n[0]
                    ) else {"confidence": "low"}
                ),
            })

        single_cell_layout = sum(
            1 for t in all_tables
            if len(t.rows) == 1 and len(t.columns) == 1
        )
        if single_cell_layout:
            self.warnings.append(
                "Document contains single-cell tables that may be layout elements, "
                "not data tables."
            )
        if any(self._has_nested_tables(t) for t in all_tables[:_TABLE_SAMPLE_LIMIT]):
            self.warnings.append(
                "Nested tables detected. Only outer tables are reported."
            )
        return {"tables": out}

    # ── helpers ───────────────────────────────────────────────────────

    @staticmethod
    def _has_merged_cells(table) -> bool:
        seen: set[int] = set()
        for row in table.rows:
            for cell in row.cells:
                cid = id(cell._tc)
                if cid in seen:
                    return True
                seen.add(cid)
        return False

    @staticmethod
    def _has_nested_tables(table) -> bool:
        for row in table.rows:
            for cell in row.cells:
                if cell.tables:
                    return True
        return False

    def _has_images(self) -> bool:
        for rel in self._doc.part.rels.values():
            if "image" in rel.target_ref.lower() or "media" in rel.target_ref.lower():
                return True
        return False

    def _has_headers_footers(self) -> bool:
        for section in self._doc.sections:
            if section.header.paragraphs and any(p.text.strip() for p in section.header.paragraphs):
                return True
            if section.footer.paragraphs and any(p.text.strip() for p in section.footer.paragraphs):
                return True
        return False

    def _is_template(self) -> bool:
        try:
            with zipfile.ZipFile(self.path) as zf:
                content_types = zf.read("[Content_Types].xml").decode("utf-8", errors="replace")
            return "template" in content_types.lower()
        except (KeyError, zipfile.BadZipFile, OSError):
            return False


# ── tool registry ─────────────────────────────────────────────────────


TOOLS: dict[str, Callable[[_DocxCtx], dict]] = {
    "docx.structure":     _DocxCtx.structure,
    "docx.tables_sample": _DocxCtx.tables_sample,
}


def run(path: Path, tool_names: list[str]) -> tuple[dict, list[str], bool]:
    try:
        ctx = _DocxCtx(path)
    except zipfile.BadZipFile:
        return {}, ["Document appears to be password-protected."], False
    except Exception as e:
        return {}, [f"docx open failed: {e}"], True

    merged: dict = {}
    for name in tool_names:
        fn = TOOLS.get(name)
        if fn is None:
            continue
        try:
            merged.update(fn(ctx))
        except Exception as e:
            ctx.warnings.append(f"{name} failed: {e}")
    return merged, ctx.warnings, False
