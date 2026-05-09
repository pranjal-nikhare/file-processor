from agents.state import AgentState, PlanStep


class CodeGeneratorAgent:
    async def run(self, state: AgentState, step: PlanStep) -> AgentState:
        raise NotImplementedError("CodeGeneratorAgent is not implemented yet")
