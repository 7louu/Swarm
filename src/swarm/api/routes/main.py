from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from swarm.api.routes import chatwoot_webhook


app = FastAPI(
    title="Swarm API",
    description="API for Swarm, a framework for building and deploying AI agents.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
async def root():
    return {"message": "Welcome to the Swarm API!"}

@app.get("/health")
async def health():
    return {"status": "healthy"}

app.include_router(chatwoot_webhook.router, prefix="/api", tags=["Chatwoot Webhook"])