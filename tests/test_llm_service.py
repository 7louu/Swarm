# test_llm.py
import logging
logging.basicConfig(level=logging.INFO)

from dotenv import load_dotenv
load_dotenv()

print("1. Importing modules...")
from swarm.integrations.llm.config import LLMIntegrationConfig
from swarm.integrations.llm.service import LLMService

print("2. Creating config...")
config = LLMIntegrationConfig()
print(f"   Model: {config.model_name}")

print("3. Creating service...")
service = LLMService(
    config,
    adapter_output_save_path="src/swarm/finetuning/adapters"
)

print("4. Loading model (this may take a minute)...")
try:
    service.load_model()
    print("   Model loaded!")
except Exception as e:
    print(f"   ERROR loading model: {e}")
    exit(1)

print("5. Generating response...")
try:
    response = service.generate_response(
        "Tell me about sales prospection in 150 words max.",
        adapter_name="v3"
    )
    print(f"   Response: {response.content}")
except Exception as e:
    print(f"   ERROR generating: {e}")
    import traceback
    traceback.print_exc()

print("6. Done!")