"""
agents/allocator/allocator.py

Routes each PlanStep to the correct agent based on step.agent.

Usage:
    allocator = Allocator()
    state = await allocator.run_all(state)
"""

from __future__ import annotations
import logging

from agents.state import AgentState, PlanStep, Status, StepStatus

logger = logging.getLogger(__name__)

# Agent names as produced by the planner prompt
_AGENT_FILE_INSPECTOR = "File Inspector"
_AGENT_ANALYSER       = "Analyser"
_AGENT_CODE_GENERATOR = "Code Generator"
_AGENT_EVALUATOR      = "Evaluator"

KNOWN_AGENTS = {
    _AGENT_FILE_INSPECTOR,
    _AGENT_ANALYSER,
    _AGENT_CODE_GENERATOR,
    _AGENT_EVALUATOR,
}


class Allocator:
    """
    Maps each PlanStep to its agent and executes steps sequentially in the
    topological order already established by prepare_execution().
    """

    def __init__(self) -> None:
        # Lazy-imported to avoid circular imports at module load time
        from agents.inspector.agent import FileInspectorAgent
        from agents.analyzer.agent import AnalyzerAgent
        from agents.code_generator.agent import CodeGeneratorAgent
        from agents.evaluator.agent import EvaluatorAgent

        self._registry: dict[str, object] = {
            _AGENT_FILE_INSPECTOR: FileInspectorAgent(),
            _AGENT_ANALYSER:       AnalyzerAgent(),
            _AGENT_CODE_GENERATOR: CodeGeneratorAgent(),
            _AGENT_EVALUATOR:      EvaluatorAgent(),
        }

    # ── Public API ────────────────────────────────────────────────────

    async def run_all(self, state: AgentState) -> AgentState:
        """Execute every step in plan order, stopping on first failure."""
        if state.plan is None or state.status != Status.PLANNED:
            return state

        for step in state.plan.steps:
            state = await self._run_step(state, step)
            if state.status == Status.FAILED:
                break

        if state.status != Status.FAILED:
            state = state.with_status(Status.DONE)

        return state

    # ── Internal ──────────────────────────────────────────────────────

    async def _run_step(self, state: AgentState, step: PlanStep) -> AgentState:
        agent_name = step.agent

        if agent_name not in self._registry:
            msg = f"Allocator: no agent registered for '{agent_name}' (step {step.step_id})"
            logger.error(msg)
            return self._mark_step(state, step.step_id, StepStatus.FAILED).with_error(msg)

        state = self._mark_step(state, step.step_id, StepStatus.RUNNING)
        logger.info("Allocator: running step %s via %s", step.step_id, agent_name)

        try:
            agent = self._registry[agent_name]
            # Retrieve the current (possibly updated) step object from state
            current_step = self._get_step(state, step.step_id)
            result = await agent.run(state, current_step)
            if result is None:
                raise RuntimeError(f"{agent_name}.run() returned None instead of AgentState")
            state = result
            state = self._mark_step(state, step.step_id, StepStatus.DONE)
            logger.info("Allocator: step %s completed", step.step_id)
        except NotImplementedError:
            logger.warning("Allocator: %s is not implemented — skipping step %s", agent_name, step.step_id)
            state = self._mark_step(state, step.step_id, StepStatus.DONE)
        except Exception as exc:
            msg = f"Allocator: step {step.step_id} ({agent_name}) failed — {exc}"
            logger.exception(msg)
            state = self._mark_step(state, step.step_id, StepStatus.FAILED).with_error(msg)

        return state

    @staticmethod
    def _mark_step(state: AgentState, step_id: str, status: StepStatus) -> AgentState:
        updated_steps = [
            s.model_copy(update={"step_status": status}) if s.step_id == step_id else s
            for s in state.plan.steps
        ]
        updated_plan = state.plan.model_copy(update={"steps": updated_steps})
        return state.model_copy(update={"plan": updated_plan})

    @staticmethod
    def _get_step(state: AgentState, step_id: str) -> PlanStep:
        for s in state.plan.steps:
            if s.step_id == step_id:
                return s
        raise KeyError(f"Step '{step_id}' not found in plan")
