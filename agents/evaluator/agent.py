from agents.state import AgentState, PlanStep


class EvaluatorAgent:
    async def run(self, state: AgentState, step: PlanStep) -> AgentState:
        raise NotImplementedError("EvaluatorAgent is not implemented yet")
