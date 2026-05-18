"""
PDF tools — pdfplumber primary, pymupdf fallback. Each tool produces a partial
PdfMeta dict.
"""

from __future__ import annotations
from pathlib import Path
from typing import Callable

from agents.inspector.tools.limits import sample_rows


_SAMPLE_PAGES = 3
_TABLE_PAGE_LIMIT_EXACT = 20
_TABLE_PAGE_SAMPLE_FOR_ESTIMATE = 10
_SCANNED_TEXT_THRESHOLD = 100


class _PdfCtx:
    """Holds one pdfplumber.PDF open."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.warnings: list[str] = []

        import pdfplumber
        self._pdf = pdfplumber.open(path)
        self._page_count = len(self._pdf.pages)
        self._is_encrypted = bool(getattr(self._pdf.doc, "is_encrypted", False))

    def close(self) -> None:
        try:
            self._pdf.close()
        except Exception:
            pass

    # ── tools ─────────────────────────────────────────────────────────

    def basic_metadata(self) -> dict:
        return {
            "page_count": self._page_count,
            "is_encrypted": self._is_encrypted,
            "pdf_version": self._version(),
            "is_linearized": self._linearized(),
        }

    def scan_and_images(self) -> dict:
        if self._is_encrypted:
            return {"is_scanned": None, "has_images": None}

        text_chars = 0
        has_images = False
        scanned_pages: list[int] = []

        for i in range(min(_SAMPLE_PAGES, self._page_count)):
            page = self._pdf.pages[i]
            text = page.extract_text() or ""
            if text.strip():
                text_chars += len(text)
            else:
                scanned_pages.append(i + 1)
            if page.images:
                has_images = True

        is_scanned = text_chars < _SCANNED_TEXT_THRESHOLD
        if not is_scanned and scanned_pages:
            self.warnings.append(
                f"Mixed PDF: some pages appear scanned (pages {scanned_pages}). "
                "Text extraction may be incomplete."
            )
        return {"is_scanned": is_scanned, "has_images": has_images}

    def tables_overview(self) -> dict:
        if self._is_encrypted:
            return {
                "has_tables": None,
                "total_table_count": None,
                "page_samples": [],
            }

        if self._page_count > 200:
            self.warnings.append(
                f"Large PDF: {self._page_count} pages. Only first "
                f"{_SAMPLE_PAGES} pages sampled."
            )

        page_samples = []
        for i in range(min(_SAMPLE_PAGES, self._page_count)):
            page = self._pdf.pages[i]
            text = page.extract_text() or ""
            tables = page.extract_tables() or []

            first_shape = None
            first_sample: list[list[str | None]] = []
            spanning = False
            if tables:
                first = tables[0]
                first_shape = (len(first), len(first[0]) if first else 0)
                first_sample = sample_rows(iter(first))
                spanning = _detect_spanning_cells(first)

            page_samples.append({
                "page_number": i + 1,
                "has_text": bool(text.strip()),
                "has_tables": bool(tables),
                "table_count": len(tables),
                "first_table_shape": first_shape,
                "first_table_sample": first_sample,
                "has_spanning_cells": spanning,
            })

        total_table_count = self._count_total_tables()
        return {
            "has_tables": any(p["has_tables"] for p in page_samples) or total_table_count > 0,
            "total_table_count": total_table_count,
            "page_samples": page_samples,
        }

    # ── helpers ───────────────────────────────────────────────────────

    def _version(self) -> str:
        raw = getattr(self._pdf.doc, "pdf_version", None) or getattr(self._pdf, "pdf_version", None)
        return str(raw) if raw else ""

    def _linearized(self) -> bool:
        try:
            return bool(getattr(self._pdf.doc, "catalog", {}).get("Linearized"))
        except Exception:
            return False

    def _count_total_tables(self) -> int:
        if self._page_count <= _TABLE_PAGE_LIMIT_EXACT:
            return sum(len(p.extract_tables() or []) for p in self._pdf.pages)
        sample_total = sum(
            len(self._pdf.pages[i].extract_tables() or [])
            for i in range(_TABLE_PAGE_SAMPLE_FOR_ESTIMATE)
        )
        estimate = round(sample_total * self._page_count / _TABLE_PAGE_SAMPLE_FOR_ESTIMATE)
        self.warnings.append("Table count is estimated for large PDF.")
        return estimate


def _detect_spanning_cells(table: list[list]) -> bool:
    if not table:
        return False
    widths = {len(r) for r in table}
    if len(widths) > 1:
        return True
    for row in table:
        for cell in row:
            if cell is None or cell == "":
                return True
    return False


# ── tool registry ─────────────────────────────────────────────────────


TOOLS: dict[str, Callable[[_PdfCtx], dict]] = {
    "pdf.basic_metadata":   _PdfCtx.basic_metadata,
    "pdf.scan_and_images":  _PdfCtx.scan_and_images,
    "pdf.tables_overview":  _PdfCtx.tables_overview,
}


def run(path: Path, tool_names: list[str]) -> tuple[dict, list[str], bool]:
    try:
        ctx = _PdfCtx(path)
    except Exception as primary_err:
        # Try pymupdf fallback for the basic_metadata tool only.
        return _pymupdf_fallback(path, tool_names, primary_err)

    try:
        if ctx._page_count == 0:
            return {"page_count": 0}, ctx.warnings, True
        if ctx._is_encrypted:
            ctx.warnings.append("PDF is password-protected. Cannot inspect content.")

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
    finally:
        ctx.close()


def _pymupdf_fallback(path: Path, tool_names: list[str], primary_err: Exception) \
        -> tuple[dict, list[str], bool]:
    """Last-ditch fallback when pdfplumber can't open the file."""
    warnings = [f"pdfplumber failed: {primary_err}; trying pymupdf fallback"]
    try:
        import fitz  # pymupdf
        doc = fitz.open(str(path))
    except Exception as e:
        return {}, warnings + [f"pymupdf failed: {e}"], True

    try:
        out: dict = {
            "page_count": doc.page_count,
            "is_encrypted": doc.is_encrypted,
            "pdf_version": (
                str(doc.metadata.get("format", "")).split()[-1] if doc.metadata else ""
            ),
        }
        if "pdf.scan_and_images" in tool_names and not doc.is_encrypted:
            text_chars = 0
            has_images = False
            for i in range(min(_SAMPLE_PAGES, doc.page_count)):
                page = doc.load_page(i)
                text_chars += len((page.get_text() or "").strip())
                if page.get_images(full=False):
                    has_images = True
            out["is_scanned"] = text_chars < _SCANNED_TEXT_THRESHOLD
            out["has_images"] = has_images
        return out, warnings, False
    finally:
        doc.close()
