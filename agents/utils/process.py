"""
agents/utils/process.py

Utilities for processing the Plan produced by the PlannerAgent.

  topological_sort(plan)               → list[PlanStep]   steps in safe execution order
  prepare_execution(state)             → AgentState        sorts plan.steps in-place on state
  update_step_status(state, id, status) → AgentState       returns updated state with new step status
"""

from __future__ import annotations
from agents.state import AgentState, Plan, PlanStep, Status, StepStatus


def topological_sort(plan: Plan) -> list[PlanStep]:
    """
    Return plan.steps sorted so every step appears after all steps it depends on.

    Raises ValueError on unknown dependency references or dependency cycles.
    """
    steps_by_id: dict[str, PlanStep] = {s.step_id: s for s in plan.steps}

    for step in plan.steps:
        for dep in step.depends_on:
            if dep not in steps_by_id:
                raise ValueError(
                    f"Step '{step.step_id}' depends on '{dep}' which does not exist in the plan."
                )

    # Kahn's algorithm
    in_degree: dict[str, int] = {sid: 0 for sid in steps_by_id}
    for step in plan.steps:
        for dep in step.depends_on:
            in_degree[step.step_id] += 1

    ready = [sid for sid, deg in in_degree.items() if deg == 0]
    ordered: list[PlanStep] = []

    while ready:
        sid = ready.pop(0)
        ordered.append(steps_by_id[sid])
        for step in plan.steps:
            if sid in step.depends_on:
                in_degree[step.step_id] -= 1
                if in_degree[step.step_id] == 0:
                    ready.append(step.step_id)

    if len(ordered) != len(plan.steps):
        cycle_steps = [sid for sid, deg in in_degree.items() if deg > 0]
        raise ValueError(f"Dependency cycle detected among steps: {cycle_steps}")

    return ordered


def prepare_execution(state: AgentState) -> AgentState:
    """Topologically sort plan.steps and return updated state — no queue needed."""
    ordered = topological_sort(state.plan)
    updated_plan = state.plan.model_copy(update={"steps": ordered})
    return state.model_copy(update={"plan": updated_plan, "status": Status.PLANNED})


def update_step_status(state: AgentState, step_id: str, status: StepStatus) -> AgentState:
    """Return updated state with the given step's status changed."""
    updated_steps = [
        s.model_copy(update={"step_status": status}) if s.step_id == step_id else s
        for s in state.plan.steps
    ]
    updated_plan = state.plan.model_copy(update={"steps": updated_steps})
    return state.model_copy(update={"plan": updated_plan})


