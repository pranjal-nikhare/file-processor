"""
core/state.py

Stage 1 — Planner agent only.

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
    description: str
    agent: str
    depends_on: list[str] = Field(default_factory=list)
    step_status: StepStatus = StepStatus.PENDING
    step_result: Optional[dict] = None


class Plan(BaseModel):
    task_type: str
    steps: list[PlanStep]
    needs_clarification: bool = False
    clarification_question: Optional[str] = None


class FileContext(BaseModel):
    """
    The file the user attached to this thread.
    Copied from Thread.file() at run start — read-only inside the graph.
    We will pass this to the FileInspector when that agent is added.
    """
    file_name: str
    r2_key: str

class FileInfo(BaseModel):
    name: str
    extension: str
    size_bytes: Optional[int] = None

class AgentState(BaseModel):
    """
    Working memory for one agent run.

    Fields added so far:
      thread_id    — the Thread this run belongs to (for traceability)
      user_message — the latest message from the user
      file_context — file attached to the thread, if any
      plan         — list of steps produced by the Planner
      status       — current phase of the run
      error_log    — errors accumulated during the run

    We will add more fields here as we add more agents.
    """

    # ── Identity ─────────────────────────────────────────────
    thread_id: str = ""                  # set from Thread.thread_id

    # ── Input (read by agents, never written back) ────────────
    user_message: str = ""               # latest message from Thread.messages
    files: list[FileContext] = Field(default_factory=list)  # from Thread.files

    FileInfoList: list[FileInfo] = Field(default_factory=list)  # populated by FileInspector agent, used by later agents

    # ── Planner output ────────────────────────────────────────
    plan: Optional[Plan] = None

    # ── Control ───────────────────────────────────────────────
    status:    Status = Status.STARTED
    error_log: list[str] = Field(default_factory=list)

    files_dir: str = ""  # local path to the downloaded files, set by setup_execution_env helper
    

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