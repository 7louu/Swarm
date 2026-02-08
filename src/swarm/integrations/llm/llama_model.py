import time
import torch
from llama_cpp import Llama # type: ignore

GGUF_MODEL_ID = "mradermacher/ToolRM-Gen-Qwen3-4B-Thinking-2507-i1-GGUF"
GGUF_FILE_NAME = "ToolRM-Gen-Qwen3-4B-Thinking-2507.i1-Q4_K_M.gguf"

load_start = time.time()

llama_model = Llama.from_pretrained(
    repo_id = GGUF_MODEL_ID,
    filename = GGUF_FILE_NAME,
    n_gpu_layers = -1,
    verbose = True
)

load_time = time.time() - load_start
print(f"Model loaded in {load_time:.2f} seconds.")

print(f"\n Device Info:")
print(f"  - CUDA available: {torch.cuda.is_available()}")
if torch.cuda.is_available():
    print(f"  - GPU: {torch.cuda.get_device_name(0)}")
    print(f"  - VRAM allocated: {torch.cuda.memory_allocated(0) / 1024**3:.2f} GB")
    print(f"  - VRAM reserved: {torch.cuda.memory_reserved(0) / 1024**3:.2f} GB")

print("\n" + "="*60)
print("Chat Interface (type 'exit' to quit)")
print("="*60 + "\n")

chat_history = []
while True:
    user_input = input("User: ")

    if user_input.lower() == "exit":
        print('Exiting chat. Goodbye!')
        break

    messages = [
        {
            "role": "system",
            "content": "You are a helpful assistant that helps people find information."
        }
    ]

    for msg in chat_history:
        messages.append(msg)

    messages.append({"role": "user", "content": user_input})

    gen_start = time.time()

    response = llama_model.create_chat_completion(
        messages=messages,
        max_tokens=1024,
        temperature=0.7,
        top_k=50,
        top_p=0.95,
        stream=False
    )
    
    gen_time = time.time() - gen_start

    assistant_message = response['choices'][0]['message']['content']
    print(f"Generation completed in {gen_time:.2f} seconds.")
    print(f"Assistant: {assistant_message}\n")

    chat_history.append({"role": "user", "content": user_input})
    chat_history.append({"role": "assistant", "content": assistant_message})