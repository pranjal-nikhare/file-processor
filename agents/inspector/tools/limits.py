"""Sampling limits shared across tool modules."""

MAX_SAMPLE_ROWS  = 5
MAX_SAMPLE_COLS  = 10
CELL_TRUNCATE    = 30
MAX_TOTAL_CHARS  = 500


def truncate_cell(value) -> str | None:
    if value is None:
        return None
    s = str(value)
    return s if len(s) <= CELL_TRUNCATE else s[:CELL_TRUNCATE]


def sample_rows(rows_iter, max_rows: int = MAX_SAMPLE_ROWS,
                max_cols: int = MAX_SAMPLE_COLS,
                total_char_budget: int = MAX_TOTAL_CHARS) -> list[list[str | None]]:
    """
    Collect up to `max_rows`, truncating each to `max_cols` and each cell to
    CELL_TRUNCATE chars. Stops early once `total_char_budget` is reached.
    """
    out: list[list[str | None]] = []
    chars = 0
    for row in rows_iter:
        if len(out) >= max_rows:
            break
        truncated = [truncate_cell(c) for c in list(row)[:max_cols]]
        out.append(truncated)
        chars += sum(len(c) for c in truncated if c is not None)
        if chars >= total_char_budget:
            break
    return out
