"""
core/state.py

Thread vs AgentState — two different things:
  Thread      = your application's data model (messages, file refs, timestamps)
  AgentState  = the graph's working memory for one run

They stay separate. Thread data is copied into AgentState at run start.
AgentState results are written back to Thread after the run completes.
The graph never imports or touches Thread directly.
"""

from __future__ import annotations
from enum import Enum
from typing import Optional
from pydantic import BaseModel, Field




class Status(str, Enum):
    STARTED               = "started"
    PLANNING              = "planning"
    PLANNED               = "planned"
    NEEDS_CLARIFICATION   = "needs_clarification"
    DONE                  = "done"
    FAILED                = "failed"


class StepStatus(str, Enum):
    PENDING   = "pending"
    QUEUED    = "queued"
    RUNNING   = "running"
    DONE      = "done"
    FAILED    = "failed"


class PlanStep(BaseModel):
    step_id: str
    agent: str
    # Free-text instruction for Analyser / Code Generator / Evaluator steps.
    # Left empty for File Inspector steps — those use `tools` instead.
    description: str = ""
    # Tool names the File Inspector should run for this step.
    # Empty for any other agent. See agents/inspector/tools/registry.TOOLS.
    tools: list[str] = Field(default_factory=list)
    depends_on: list[str] = Field(default_factory=list)
    step_status: StepStatus = StepStatus.PENDING
    step_result: Optional[dict] = None
    step_note: str = ""


class Plan(BaseModel):
    task_type: str
    steps: list[PlanStep]
    needs_clarification: bool = False
    clarification_question: Optional[str] = None


class FileContext(BaseModel):
    """
    The file the user attached to this thread.
    Copied from Thread.file() at run start — read-only inside the graph.
    """
    file_name: str
    r2_key: str


class FileInfo(BaseModel):
    """
    Lightweight pre-Inspector descriptor produced by utils.file_handler.tools.
    Holds the magic-byte-validated extension and size for each downloaded file.
    """
    name: str
    extension: str
    size_bytes: Optional[int] = None


# ── File Inspector output models ──────────────────────────────────


class FileType(str, Enum):
    EXCEL_XLSX = "excel_xlsx"
    EXCEL_XLS  = "excel_xls"
    CSV        = "csv"
    PDF        = "pdf"
    DOCX       = "docx"
    IMAGE_JPEG = "image_jpeg"
    IMAGE_PNG  = "image_png"
    IMAGE_TIFF = "image_tiff"
    UNKNOWN    = "unknown"


class StructureHints(BaseModel):
    likely_header_row: Optional[int] = None
    likely_title_rows: list[int] = Field(default_factory=list)
    likely_footer_start: Optional[int] = None
    confidence: str = "low"  # "low" | "medium" | "high"


# Per-type meta models. All fields default-optional so tool composition is safe:
# any field that wasn't populated by a tool stays None / empty.


class SheetSample(BaseModel):
    row_count: Optional[int] = None
    col_count: Optional[int] = None
    merged_ranges: list[str] = Field(default_factory=list)
    first_n_rows: list[list[Optional[str]]] = Field(default_factory=list)
    empty_row_indices: list[int] = Field(default_factory=list)
    empty_col_indices: list[int] = Field(default_factory=list)
    hints: Optional[StructureHints] = None


class ExcelMeta(BaseModel):
    sheet_count: Optional[int] = None
    sheet_names: list[str] = Field(default_factory=list)
    sheets: dict[str, SheetSample] = Field(default_factory=dict)
    has_formulas: Optional[bool] = None
    has_named_ranges: Optional[bool] = None


class CsvMeta(BaseModel):
    encoding: Optional[str] = None
    encoding_confidence: Optional[float] = None
    delimiter: Optional[str] = None
    has_header: Optional[bool] = None
    row_count: Optional[int] = None
    col_count: Optional[int] = None
    first_n_rows: list[list[Optional[str]]] = Field(default_factory=list)
    hints: Optional[StructureHints] = None
    quoting_issues: Optional[bool] = None


class PageSample(BaseModel):
    page_number: int
    has_text: Optional[bool] = None
    has_tables: Optional[bool] = None
    table_count: Optional[int] = None
    first_table_shape: Optional[tuple[int, int]] = None
    first_table_sample: list[list[Optional[str]]] = Field(default_factory=list)
    has_spanning_cells: Optional[bool] = None


class PdfMeta(BaseModel):
    page_count: Optional[int] = None
    is_scanned: Optional[bool] = None
    has_tables: Optional[bool] = None
    has_images: Optional[bool] = None
    pdf_version: Optional[str] = None
    is_encrypted: Optional[bool] = None
    is_linearized: Optional[bool] = None
    page_samples: list[PageSample] = Field(default_factory=list)
    total_table_count: Optional[int] = None


class DocxTableSample(BaseModel):
    table_index: int
    rows: Optional[int] = None
    cols: Optional[int] = None
    first_n_rows: list[list[Optional[str]]] = Field(default_factory=list)
    has_merged_cells: Optional[bool] = None
    hints: Optional[StructureHints] = None


class DocxMeta(BaseModel):
    paragraph_count: Optional[int] = None
    table_count: Optional[int] = None
    tables: list[DocxTableSample] = Field(default_factory=list)
    has_images: Optional[bool] = None
    has_headers_footers: Optional[bool] = None
    section_count: Optional[int] = None
    is_template: Optional[bool] = None


class ImageMeta(BaseModel):
    format: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None
    mode: Optional[str] = None
    dpi: Optional[tuple[float, float]] = None
    has_multiple_frames: Optional[bool] = None
    frame_count: Optional[int] = None
    likely_contains_text: Optional[bool] = None


class FileMeta(BaseModel):
    file_name: str
    file_type: FileType
    size_bytes: int
    is_corrupt: bool = False
    warnings: list[str] = Field(default_factory=list)

    excel: Optional[ExcelMeta] = None
    csv:   Optional[CsvMeta]   = None
    pdf:   Optional[PdfMeta]   = None
    docx:  Optional[DocxMeta]  = None
    image: Optional[ImageMeta] = None


class AgentState(BaseModel):
    """
    Working memory for one agent run.
    """

    # ── Identity ─────────────────────────────────────────────
    thread_id: str = ""

    # ── Input (read by agents, never written back) ────────────
    user_message: str = ""
    files: list[FileContext] = Field(default_factory=list)

    # ── Pre-Inspector setup (populated by utils.file_handler.tools) ──
    FileInfoList: list[FileInfo] = Field(default_factory=list)

    # ── Planner output ────────────────────────────────────────
    plan: Optional[Plan] = None

    # ── File Inspector output ─────────────────────────────────
    # Owned exclusively by FileInspectorAgent. One FileMeta per attached file.
    file_meta: list[FileMeta] = Field(default_factory=list)
    # Temp directory where source files live and downstream agents write outputs.
    # Set by the pre-Inspector setup; re-affirmed by the Inspector for spec symmetry.
    workspace: str = ""

    # ── Control ───────────────────────────────────────────────
    status:    Status = Status.STARTED
    error_log: list[str] = Field(default_factory=list)
    alert:     Optional[str] = None


    # ── Helpers ───────────────────────────────────────────────

    def with_status(self, status: Status) -> AgentState:
        return self.model_copy(update={"status": status})

    def with_error(self, message: str) -> AgentState:
        return self.model_copy(update={
            "error_log": self.error_log + [message],
            "status": Status.FAILED,
        })

    # ── LangGraph serialisation ───────────────────────────────

    @classmethod
    def from_dict(cls, data: dict) -> AgentState:
        return cls.model_validate(data)

    def to_dict(self) -> dict:
        return self.model_dump(mode="json")
