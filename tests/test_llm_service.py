# test_llm.py
import logging
logging.basicConfig(level=logging.INFO)

from dotenv import load_dotenv
load_dotenv()

logging.info("1. Importing modules...")
from swarm.integrations.llm.config import LLMIntegrationConfig
from swarm.integrations.llm.service import LLMService

logging.info("2. Creating config...")
config = LLMIntegrationConfig()
logging.info(f"   Model: {config.model_name}")

logging.info("3. Creating service...")
service = LLMService(
    config,
    adapter_output_save_path="src/swarm/finetuning/adapters"
)

logging.info("4. Loading model (this may take a minute)...")
try:
    service.load_model()
    logging.info("   Model loaded!")
except Exception as e:
    logging.error(f"   ERROR loading model: {e}")
    exit(1)

logging.info("5. Generating response...")
try:
    response = service.generate_response(
        "Can you explain how football works ?",
        adapter_name="v3"
    )
    logging.info(f"   Response: {response.content}")
except Exception as e:
    logging.error(f"   ERROR generating: {e}")
    import traceback
    traceback.print_exc()

logging.info("6. Done!")