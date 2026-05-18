"""
agents/planner.py

Stage 3 — generates the scripts for the planned analysis step

passed data:
    1. The 
"""

from agents.state import AgentState, PlanStep

class AnalyzerAgent:
    async def run(self, state: AgentState, step: PlanStep) -> AgentState:

        from agents.analyzer.prompts import SYSTEM_PROMPT

        # 1. The instruction the planner wrote for THIS step
        instruction = step.description

        # 2. Outputs from steps this one depends on
        upstream_results = {
            s.step_id: s.step_result
            for s in state.plan.steps
            if s.step_id in step.depends_on
        }

        # 3. Shared context the agent also typically reads
        user_msg   = state.user_message
        files      = state.FileInfoList         # pre-inspector descriptors
        file_meta  = state.file_meta            # initial pre-graph scan only
        workspace  = state.workspace            # temp dir for reading/writing files
        # Inspector output (if any) arrives via `upstream_results` above,
        # keyed by the Inspector step's step_id.

        # 4. Do the work…
        output = {}

        # 5. Write the result back into the plan step
        updated_steps = [
            s.model_copy(update={"step_result": output}) if s.step_id == step.step_id else s
            for s in state.plan.steps
        ]
        updated_plan = state.plan.model_copy(update={"steps": updated_steps})
        return state.model_copy(update={"plan": updated_plan})
