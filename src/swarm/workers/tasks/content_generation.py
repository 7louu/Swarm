import logging

async def content_generation(ctx, event_id):
    logging.info(f"Starting content generation task for event_id: {event_id}")
    return {"status": "mock", "event_id": event_id, "draft": "Test LinkedIn post about..."}