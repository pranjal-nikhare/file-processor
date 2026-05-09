"""
agents/planner.py

Stage 1 — generates the scripts for the planned analysis step
"""

from agents.state import AgentState, PlanStep

class AnalyzerAgent:
    async def run(self, state: AgentState, step: PlanStep) -> AgentState:
        raise NotImplementedError("AnalyzerAgent is not implemented yet")
