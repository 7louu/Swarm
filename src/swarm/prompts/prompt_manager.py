from pathlib import Path
from typing import Dict, List
from langchain.prompts import ChatPromptTemplate # type: ignore

class PromptManager:
    
    PLATFORM_CONFIG = {
        #for now we'll test with linkedin only
        "linkedin": {
            "tone":"professional and engaging",
            "role":"expert LinkedIn growth strategist and personal branding consultant",
            "sector":"Artificial Intelligence & Customer Support Technology",
            "max_words":300,
            "structure":"Hook -> Value Proposition -> Call to Action"
        }
    }

    def __init__(self, templates_dir: str="src/swarm/prompts/system"):
        self.templates_dir = Path(templates_dir)
    
    def load_system_template(self, platform: str) -> str:
        template_file = self.templates_dir / f"social_media_{platform}.txt"

        if not template_file.exists():
            raise FileNotFoundError(f"Template for platform '{platform}' not found.")
        
        return template_file.read_text()

    def create_chat_prompt(
            self,
            platform: str,
            company_name: str,
        ) -> ChatPromptTemplate:

        system_template = self.load_system_template(platform)
        platform_config = self.PLATFORM_CONFIG.get(platform, {})

        chat_prompt = ChatPromptTemplate.from_messages([
            ("system", system_template),
            ("user", "{user_request}")
        ])

        return chat_prompt.partial(
            company_name=company_name,
            role=platform_config.get("role"),
            sector=platform_config.get("sector"),
            tone=platform_config.get("tone"),
            max_words=platform_config.get("max_words"),
            structure=platform_config.get("structure")
        )

    def format_for_llm(
            self,
            platform: str,
            company_name: str,
            user_request: str
        ) -> List[Dict[str, str]]:
        
        prompt = self.create_chat_prompt(
            platform=platform,
            company_name=company_name,
        )

        messages = prompt.format_messages(user_request=user_request)

        role_mapping = {
            "system": "system",
            "user": "user",
            "assistant": "assistant",
            "human": "user"
        }

        return [
            {
                "role": role_mapping.get(msg.type, msg.type),
                "content": msg.content
            } 
            for msg in messages
        ]
        