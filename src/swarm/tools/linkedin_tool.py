from langchain.tools import tool
from swarm.tools.response import ToolResponse

@tool
def post_to_linkedin(text: str, image_url: str = None) -> ToolResponse:
    pass