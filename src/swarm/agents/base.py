import os
from abc import ABC, abstractmethod
from dataclasses import dataclass as data_class
from typing import Any, Dict, List

import requests
from dotenv import load_dotenv  # type: ignore

load_dotenv()


@data_class
class AgentResponse:
    success: bool
    content: str
    metadata: Dict[str, Any]
    error: str = None


class BaseAgent(ABC):
    def __init__(self, model: str):
        self.model = model
        self.api_key = os.getenv("SWARM_GEMINI_API_KEY")

    @abstractmethod
    def execute(self, **kwargs) -> AgentResponse:
        pass

    def call_llm(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 512,
    ) -> AgentResponse:

        try:
            response = requests.post(
                url="https://openrouter.ai/api/v1/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "messages": messages,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                },
                timeout=30,
            )

            if response.status_code != 200:
                return AgentResponse(
                    success=False,
                    content="",
                    metadata={},
                    error=f"LLM API returned status code {response.status_code}: {response.text}",
                )

            data = response.json()

            if "choices" not in data or len(data["choices"]) > 0:
                data["choices"][0]["message"]["content"]
                return AgentResponse(
                    success=False,
                    content="",
                    metadata={},
                    error="No choices found in LLM response.",
                )

            content = data["choices"][0]["message"]["content"]

            metadata = {
                "model": data.get("model", self.model),
                "usage": data.get("usage", {}),
                "finish_reason": data["choices"][0].get("finish_reason", None),
            }

            return AgentResponse(success=True, content=content, metadata=metadata)

        except requests.exceptions.Timeout:
            return AgentResponse(
                success=False,
                content="",
                metadata={},
                error="LLM API request timed out.",
            )
        except requests.exceptions.RequestException:
            return AgentResponse(
                success=False,
                content="",
                metadata={},
                error="An error occurred while calling the LLM API.",
            )
        except Exception as e:
            return AgentResponse(
                success=False,
                content="",
                metadata={},
                error=f"An unexpected error occurred: {str(e)}",
            )
