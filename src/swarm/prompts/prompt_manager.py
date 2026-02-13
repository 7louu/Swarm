from pathlib import Path
from typing import Dict
from dataclasses import asdict
from swarm.prompts.context import PromptContext

class PromptManager:

    def __init__(self, templates_dir: str):
        self.templates_dir = Path(templates_dir) / "system"
        self.cache = {}

    def _load_template(self, agent_name: str) -> str:
        if agent_name in self.cache.keys():
            return self.cache[agent_name]

        template_path = self.templates_dir / f"{agent_name}.txt"
        if not template_path.exists():
            raise FileNotFoundError(f"Template for agent '{agent_name}' not found at {template_path}")

        with open(template_path, "r") as file:
            template_content = file.read()
            self.cache[agent_name] = template_content
            return self.cache[agent_name]

    def flatten_dict(self, d: Dict, parent_key: str = '', seperator: str = '_') -> Dict:
        items = []
        for key, value in d.items():
            new_key = f"{parent_key}{seperator}{key}" if parent_key else key
            if isinstance(value, dict):
                items.extend(self.flatten_dict(value, new_key, seperator=seperator).items())
            else:
                items.append((new_key, value))
        return dict(items)

    def get_system_prompt(self, agent_name: str, context: PromptContext) -> str:
        template = self._load_template(agent_name)
        template_variables = self.flatten_dict(asdict(context))
        return template.format(**template_variables)

