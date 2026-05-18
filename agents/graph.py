
from __future__ import annotations
import asyncio
from langgraph.graph import END, StateGraph

from agents.state import AgentState, Status, FileContext
from agents.planner.agent import PlannerAgent
from agents.allocator.allocator import Allocator
from agents.utils.process import prepare_execution
from models.thread import Thread
from utils.file_handler.tools import setup_execution_env, inspect_execution_files

# ── Nodes ─────────────────────────────────────────────────────────
_planner   = PlannerAgent()
_allocator = Allocator()

async def planner_node(state: AgentState) -> dict:
    result = await _planner.run(state)
    return result.model_dump()

def queue_builder_node(state: AgentState) -> dict:
    if state.status != Status.PLANNED or state.plan is None:
        return {}
    updated_state = prepare_execution(state)
    return updated_state.model_dump()

async def allocator_node(state: AgentState) -> dict:
    updated_state = await _allocator.run_all(state)
    return updated_state.model_dump()

# ── Graph ─────────────────────────────────────────────────────────
_builder = StateGraph(AgentState)
_builder.add_node("planner", planner_node)
_builder.add_node("queue_builder", queue_builder_node)
_builder.add_node("allocator", allocator_node)
_builder.set_entry_point("planner")
_builder.add_edge("planner", "queue_builder")
_builder.add_edge("queue_builder", "allocator")
_builder.add_edge("allocator", END)
graph = _builder.compile()

# ── Entry points ──────────────────────────────────────────────────
def build_initial_state(thread: Thread) -> AgentState:
    return AgentState(
        thread_id=thread.thread_id,

        # combining all the messages as a single message
        user_message="\n".join(m.text for m in thread.messages) if thread.messages else "",
        
        # user_message=thread.messages[-1].text if thread.messages else "",
        files=[FileContext(file_name=f.file_name, r2_key=f.r2_key) for f in thread.files],
        status=Status.STARTED,
    )

async def run(thread: Thread) -> AgentState:
    initial = build_initial_state(thread)

    # config is for LangGraph's checkpointer and memory systems currently not used

    config  = {"configurable": {"thread_id": thread.thread_id}}

    exec_dir = setup_execution_env(initial, thread.user_id)
    try:
        file_info = inspect_execution_files(exec_dir)
    except ValueError as e:
        return initial.model_copy(update={
            "alert": str(e),
            "status": Status.FAILED,
        })
    initial = initial.model_copy(update={
        "FileInfoList": file_info,
        "workspace": str(exec_dir),
    })

    final_state = None
    async for state_dict in graph.astream(initial.model_dump(), config=config, stream_mode="values"):
        final_state = state_dict

    return AgentState.from_dict(final_state)

def run_sync(thread: Thread) -> AgentState:
    return asyncio.run(run(thread))
