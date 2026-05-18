"""
File Inspector — deterministic, pure-Python, tool-driven.

The Planner emits a File Inspector step in the form:
    {step_id, agent: "File Inspector", tools: [...], depends_on: [...]}
No free-text description — the tools list IS the instruction.

This agent:
  1. Reads step.tools and state.files / state.FileInfoList / state.workspace.
  2. For each file, maps its extension → FileType, filters tools to those that
     apply to that type, and dispatches them via agents.inspector.tools.registry.
  3. Merges each runner's partial dict into the appropriate FileMeta.<type>.
  4. Writes the FileMeta list into step.step_result and re-confirms state.workspace.
     state.file_meta is left untouched — it holds the pre-graph initial scan only.

No LLM. No sandbox. Type detection is not redone — utils.file_handler.tools
has already validated extension vs magic bytes upstream.
"""

from __future__ import annotations
import logging
from pathlib import Path

from agents.state import (
    AgentState, PlanStep, FileType, FileMeta, FileInfo,
    ExcelMeta, CsvMeta, PdfMeta, DocxMeta, ImageMeta,
)
from agents.inspector.tools.registry import run_tools, tools_for_type

logger = logging.getLogger(__name__)


# Already-validated extension → FileType.
_EXT_TO_TYPE: dict[str, FileType] = {
    "xlsx": FileType.EXCEL_XLSX,
    "xls":  FileType.EXCEL_XLS,
    "csv":  FileType.CSV,
    "pdf":  FileType.PDF,
    "docx": FileType.DOCX,
    "jpg":  FileType.IMAGE_JPEG,
    "jpeg": FileType.IMAGE_JPEG,
    "png":  FileType.IMAGE_PNG,
    "tif":  FileType.IMAGE_TIFF,
    "tiff": FileType.IMAGE_TIFF,
}


# Which prefix maps to which FileMeta field.
_PREFIX_TO_META_FIELD = {
    "excel": "excel",
    "csv":   "csv",
    "pdf":   "pdf",
    "docx":  "docx",
    "image": "image",
}

_META_MODELS = {
    "excel": ExcelMeta,
    "csv":   CsvMeta,
    "pdf":   PdfMeta,
    "docx":  DocxMeta,
    "image": ImageMeta,
}


class FileInspectorAgent:

    async def run(self, state: AgentState, step: PlanStep) -> AgentState:
        if not state.files:
            return state

        workspace = Path(state.workspace)
        if not workspace.exists():
            return state.with_error(
                f"Inspector: workspace '{workspace}' does not exist"
            )

        if not step.tools:
            return state.with_error(
                f"Inspector: step {step.step_id} has no tools — "
                "Planner must specify tools for File Inspector steps"
            )

        info_by_name = {fi.name: fi for fi in state.FileInfoList}
        metas: list[FileMeta] = []
        for ctx in state.files:
            path = workspace / ctx.file_name
            info = info_by_name.get(ctx.file_name)
            metas.append(self._inspect_one(path, ctx.file_name, info, step.tools))

        step_result = {"file_meta": [m.model_dump(mode="json") for m in metas]}
        updated_steps = [
            s.model_copy(update={"step_result": step_result})
            if s.step_id == step.step_id else s
            for s in state.plan.steps
        ]

        return state.model_copy(update={
            "workspace": str(workspace),
            "plan": state.plan.model_copy(update={"steps": updated_steps}),
        })

    # ── per-file dispatch ─────────────────────────────────────────────

    def _inspect_one(
        self, path: Path, file_name: str,
        info: FileInfo | None, requested_tools: list[str],
    ) -> FileMeta:
        try:
            size_bytes = path.stat().st_size
        except OSError as e:
            return FileMeta(
                file_name=file_name, file_type=FileType.UNKNOWN, size_bytes=0,
                is_corrupt=True, warnings=[f"could not stat file: {e}"],
            )

        if size_bytes == 0:
            return FileMeta(
                file_name=file_name, file_type=FileType.UNKNOWN, size_bytes=0,
                is_corrupt=True, warnings=["file is 0 bytes"],
            )

        ext = (info.extension if info else path.suffix.lstrip(".")).lower()
        file_type = _EXT_TO_TYPE.get(ext, FileType.UNKNOWN)

        if file_type is FileType.UNKNOWN:
            return FileMeta(
                file_name=file_name, file_type=FileType.UNKNOWN,
                size_bytes=size_bytes, is_corrupt=False,
                warnings=[f"unsupported file type: extension '{ext}'"],
            )

        applicable = tools_for_type(file_type, requested_tools)
        meta = FileMeta(file_name=file_name, file_type=file_type, size_bytes=size_bytes)

        if not applicable:
            meta.warnings.append(
                f"no requested tools apply to file type {file_type.value}"
            )
            return meta

        prefix = applicable[0].split(".", 1)[0]
        fields, warnings, is_corrupt = run_tools(file_type, path, applicable)
        meta.warnings.extend(warnings)
        meta.is_corrupt = is_corrupt

        meta_field = _PREFIX_TO_META_FIELD.get(prefix)
        model_cls = _META_MODELS.get(prefix)
        if meta_field and model_cls and fields:
            try:
                setattr(meta, meta_field, model_cls.model_validate(fields))
            except Exception as e:
                logger.exception("Inspector: failed to validate %s meta", prefix)
                meta.warnings.append(f"meta validation failed: {e}")

        return meta
