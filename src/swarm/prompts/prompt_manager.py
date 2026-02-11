from pathlib import Path
from typing import Dict
from dataclasses import asdict
from swarm.prompts.context import PromptContext

class PromptManager:

    def __init__(self, templates_dir: str, cache: Dict[str, str]):
        self.templates_dir = Path(__file__).parent / "system"
        self.cache = cache or {}

    def __load_template(self, agent_name: str) -> str:
        if agent_name in self.cache.keys():
            return self.cache[agent_name]

        template_path = self.templates_dir / f"{agent_name}.txt"
        if not template_path.exists():
            raise FileNotFoundError(f"Template for agent '{agent_name}' not found at {template_path}")

        with open(template_path, "r") as file:
            template_path = file.read()
            self.cache[agent_name] = template_path
            return template_path

    def get_system_prompt(self, agent_name: str, context: PromptContext) -> str:
        template = self.__load_template(agent_name)
        return template.format(**asdict(context))

