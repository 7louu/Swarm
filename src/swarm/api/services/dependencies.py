from fastapi import Request

from swarm.api.services.conversation import ConversationService


async def get_conversation_service(request: Request) -> ConversationService:
    return request.app.state.conversation_service
