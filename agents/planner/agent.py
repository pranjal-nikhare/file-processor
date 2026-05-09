"""
graph/nodes/planner.py

Stage 1 — Reads user_message, calls the LLM, writes plan back to state.
"""

from __future__ import annotations
import json
from agents.state import AgentState, Status, Plan
from agents.llm import call_llm


def _build_user_prompt(state: AgentState) -> str:
    prompt = state.user_message
    if state.FileInfoList:
        file_lines = "\n".join(
            f"- {f.name} | type: {f.extension}"
            + (f" | size: {f.size_bytes} bytes" if f.size_bytes is not None else "")
            for f in state.FileInfoList
        )
        prompt += f"\n\nAttached files:\n{file_lines}"
    elif state.files:
        file_lines = "\n".join(f"- {f.file_name}" for f in state.files)
        prompt += f"\n\nAttached files:\n{file_lines}"
    return prompt


class PlannerAgent:

    async def run(self, state: AgentState) -> AgentState:
        """
        Reads:  state.user_message
        Writes: state.plan, state.status
        """

        from agents.planner.prompts import SYSTEM_PROMPT

        if not state.user_message:
            return state.with_error("No user message provided")
        
        user_prompt = _build_user_prompt(state)

        text = None
        try:
            state.with_status(Status.PLANNING)
            text = await call_llm(
                messages=[{"role": "user", "content": user_prompt}],
                system=SYSTEM_PROMPT,
            )

            # print(f"Planner LLM response: {text!r}")
            
            # strip markdown code fences if the model wrapped the response
            text = text.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            plan = Plan.model_validate(json.loads(text))
        except Exception as e:
            return state.with_error(f"Planner LLM call failed: {e} | raw response: {text!r}")

        if plan.needs_clarification:
            return state.model_copy(update={
                "plan": plan,
                "status": Status.NEEDS_CLARIFICATION,
            })

        return state.model_copy(update={
            "plan": plan,
            "status": Status.PLANNED,
        })