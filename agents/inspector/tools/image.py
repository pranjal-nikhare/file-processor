"""Image tools — Pillow."""

from __future__ import annotations
from pathlib import Path
from typing import Callable


_LARGE_IMAGE_BYTES = 50 * 1024 * 1024


class _ImageCtx:

    def __init__(self, path: Path) -> None:
        from PIL import Image
        self.path = path
        self.warnings: list[str] = []
        self._img = Image.open(path)
        self._img.load()  # force decode — surfaces truncation

        size = 0
        try:
            size = path.stat().st_size
        except OSError:
            pass
        if size > _LARGE_IMAGE_BYTES:
            self.warnings.append(
                f"Large image: {round(size / 1024 / 1024)}MB. "
                "Processing may be slow."
            )

    def close(self) -> None:
        try:
            self._img.close()
        except Exception:
            pass

    # ── tools ─────────────────────────────────────────────────────────

    def basic(self) -> dict:
        img = self._img
        if img.mode == "CMYK":
            self.warnings.append(
                "Image is CMYK. Some processing libraries may require conversion to RGB."
            )

        frame_count = getattr(img, "n_frames", 1)
        dpi_tuple: tuple[float, float] | None = None
        dpi = img.info.get("dpi")
        if isinstance(dpi, tuple) and len(dpi) == 2:
            dpi_tuple = (float(dpi[0]), float(dpi[1]))

        return {
            "format": img.format or "",
            "mode": img.mode,
            "width": img.width,
            "height": img.height,
            "dpi": dpi_tuple,
            "frame_count": frame_count,
            "has_multiple_frames": frame_count > 1,
        }

    def likely_contains_text(self) -> dict:
        img = self._img
        dpi = img.info.get("dpi")
        dpi_tuple: tuple[float, float] | None = None
        if isinstance(dpi, tuple) and len(dpi) == 2:
            dpi_tuple = (float(dpi[0]), float(dpi[1]))

        likely = False
        if dpi_tuple is not None and dpi_tuple[0] >= 150 \
                and img.mode in ("L", "1", "LA") \
                and img.height > img.width:
            likely = True
        return {"likely_contains_text": likely}


TOOLS: dict[str, Callable[[_ImageCtx], dict]] = {
    "image.basic":                _ImageCtx.basic,
    "image.likely_contains_text": _ImageCtx.likely_contains_text,
}


def run(path: Path, tool_names: list[str]) -> tuple[dict, list[str], bool]:
    try:
        ctx = _ImageCtx(path)
    except Exception as e:
        return {}, [f"image open failed: {e}"], True

    try:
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
