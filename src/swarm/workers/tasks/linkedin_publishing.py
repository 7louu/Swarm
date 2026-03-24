import logging

async def linkedin_publishing(ctx, draft_id):
    logging.info(f"Starting LinkedIn publishing task for draft_id: {draft_id}")
    return {"status": "mock", "draft_id": draft_id, "linkedin_post_url": "https://www.linkedin.com/posts/test-post"}