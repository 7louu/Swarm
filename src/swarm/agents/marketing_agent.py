from swarm.agents.base import BaseAgent, AgentResponse
from swarm.prompts.prompt_manager import PromptManager

class MarketingAgent(BaseAgent):

    def __init__(self, model: str="google/gemini-2.0-flash-exp:free"):
        super().__init__(model=model)
    
    def generate_post(self, temperature: float, max_tokens: int, platform:str, company_name:str, user_request:str) -> AgentResponse:
        prompt_manager = PromptManager()
        messages = prompt_manager.format_for_llm(
            platform=platform,
            company_name=company_name,
            user_request=user_request
        )

        response = self.call_llm(
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens
        )

        return response

    def execute(self) -> AgentResponse:
        pass