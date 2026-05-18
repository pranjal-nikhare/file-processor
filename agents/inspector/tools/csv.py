"""
CSV tools — chardet for encoding, csv.Sniffer for delimiter, streaming row count.
"""

from __future__ import annotations
import csv as _csv
from pathlib import Path
from typing import Callable

from agents.inspector.tools.limits import sample_rows


_PROBE_BYTES = 10240
_SNIFF_BYTES = 2048
_CANDIDATE_DELIMITERS = (",", "\t", "|", ";")


class _CsvCtx:

    def __init__(self, path: Path) -> None:
        self.path = path
        self.warnings: list[str] = []
        self._encoding: str | None = None
        self._delimiter: str | None = None

    # ── tools ─────────────────────────────────────────────────────────

    def encoding(self) -> dict:
        import chardet
        with open(self.path, "rb") as f:
            sample = f.read(_PROBE_BYTES)
        result = chardet.detect(sample) or {}
        enc = (result.get("encoding") or "utf-8").lower()
        conf = float(result.get("confidence") or 0.0)

        if conf < 0.7:
            try:
                sample.decode("utf-8")
                enc, conf = "utf-8", max(conf, 0.6)
            except UnicodeDecodeError:
                enc = "latin-1"

        if conf < 0.5:
            self.warnings.append(
                f"Encoding uncertain ({enc}, {conf:.0%} confidence). "
                "May have decoding errors."
            )
        self._encoding = enc
        return {"encoding": enc, "encoding_confidence": conf}

    def dialect(self) -> dict:
        encoding = self._encoding or self._fallback_encoding()
        delimiter, has_header = self._sniff(encoding)
        self._delimiter = delimiter
        return {"delimiter": delimiter, "has_header": has_header}

    def row_count(self) -> dict:
        count = 0
        with open(self.path, "rb") as f:
            for _ in f:
                count += 1
        if count > 1_000_000:
            self.warnings.append(
                f"Large file: {count} rows. Analysis steps may be slow."
            )
        return {"row_count": count}

    def sample(self) -> dict:
        encoding = self._encoding or self._fallback_encoding()
        delimiter = self._delimiter or self._sniff(encoding)[0]

        rows: list[list[str | None]] = []
        col_counts: list[int] = []
        quoting_issues = False
        has_header: bool | None = None

        try:
            with open(self.path, "r", encoding=encoding, errors="replace", newline="") as f:
                head = f.read(_SNIFF_BYTES)
                try:
                    has_header = _csv.Sniffer().has_header(head)
                except _csv.Error:
                    pass
                f.seek(0)
                reader = _csv.reader(f, delimiter=delimiter)
                for i, raw in enumerate(reader):
                    if i >= 50:
                        break
                    col_counts.append(len(raw))
                    rows.append([c if c != "" else None for c in raw])
        except _csv.Error as e:
            self.warnings.append(f"CSV parser issue while sampling: {e}")
            quoting_issues = True

        if col_counts:
            cmin, cmax = min(col_counts), max(col_counts)
            if cmin != cmax:
                self.warnings.append(
                    f"Inconsistent column count detected. Expected {col_counts[0]}, "
                    f"found rows with {cmin}–{cmax} columns."
                )

        first_n = sample_rows(iter(rows))
        col_count = col_counts[0] if col_counts else 0

        if not quoting_issues:
            quoting_issues = self._unbalanced_quotes(encoding)

        if col_count == 1:
            self.warnings.append(
                "Only one column detected. Delimiter may be incorrect."
            )

        out = {
            "first_n_rows": first_n,
            "col_count": col_count,
            "quoting_issues": quoting_issues,
            "hints": (
                {"likely_header_row": 0, "confidence": "medium"}
                if has_header else {"confidence": "low"}
            ),
        }
        # Surface has_header here too if dialect wasn't called.
        if has_header is not None:
            out["has_header"] = has_header
        return out

    # ── internals ─────────────────────────────────────────────────────

    def _fallback_encoding(self) -> str:
        return self.encoding()["encoding"]

    def _sniff(self, encoding: str) -> tuple[str, bool]:
        try:
            with open(self.path, "r", encoding=encoding, errors="replace", newline="") as f:
                head = f.read(_SNIFF_BYTES)
            sniffer = _csv.Sniffer()
            try:
                dialect = sniffer.sniff(head, delimiters="".join(_CANDIDATE_DELIMITERS))
                delim = dialect.delimiter
            except _csv.Error:
                delim = self._guess_delimiter(head)
            try:
                has_header = sniffer.has_header(head)
            except _csv.Error:
                has_header = False
            return delim, has_header
        except OSError:
            return ",", False

    def _guess_delimiter(self, head: str) -> str:
        lines = [l for l in head.splitlines() if l.strip()][:5]
        best, best_score = ",", -1
        for delim in _CANDIDATE_DELIMITERS:
            counts = [l.count(delim) for l in lines]
            if not counts or counts[0] == 0:
                continue
            score = counts[0] if len(set(counts)) == 1 else 0
            if score > best_score:
                best, best_score = delim, score
        if best_score <= 0:
            self.warnings.append(
                "Delimiter could not be reliably detected, defaulted to comma"
            )
        return best

    def _unbalanced_quotes(self, encoding: str) -> bool:
        try:
            with open(self.path, "r", encoding=encoding, errors="replace") as f:
                for i, line in enumerate(f):
                    if i >= 50:
                        break
                    if line.count('"') % 2 != 0:
                        return True
        except OSError:
            return False
        return False


# ── tool registry ─────────────────────────────────────────────────────


TOOLS: dict[str, Callable[[_CsvCtx], dict]] = {
    "csv.encoding":  _CsvCtx.encoding,
    "csv.dialect":   _CsvCtx.dialect,
    "csv.row_count": _CsvCtx.row_count,
    "csv.sample":    _CsvCtx.sample,
}


def run(path: Path, tool_names: list[str]) -> tuple[dict, list[str], bool]:
    try:
        size = path.stat().st_size
    except OSError as e:
        return {}, [f"stat failed: {e}"], True
    if size == 0:
        return {}, ["CSV file is empty"], False

    ctx = _CsvCtx(path)
    # Encoding is a soft prerequisite; if anything depends on it but the user
    # didn't request it, run it once silently to make the other tools work.
    needs_encoding = any(
        t in tool_names for t in ("csv.dialect", "csv.sample")
    )
    if needs_encoding and "csv.encoding" not in tool_names:
        try:
            ctx.encoding()
        except Exception as e:
            ctx.warnings.append(f"implicit encoding detection failed: {e}")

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
