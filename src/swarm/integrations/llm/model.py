import torch
import time
import os
from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
from huggingface_hub import login

#login(token = os.getenv("SWARM_HUGGING_FACE_ACCESS_TOKEN"))

bnb_4bit_config = BitsAndBytesConfig(
    load_in_4bit=True,
    bnb_4bit_quant_type="nf4",
    bnb_4bit_compute_type=torch.float16,
    bnb_4bit_use_double_quant=True
)

bnb_8bit_config = BitsAndBytesConfig(
    load_in_8bit=True,
    llm_int8_threshold=5.5
)

load_start = time.time()

model = AutoModelForCausalLM.from_pretrained(
    "Qwen/Qwen2.5-3B-Instruct",
    device_map={"": 0},
    dtype=torch.float16,
    quantization_config=bnb_8bit_config
)

tokenizer = AutoTokenizer.from_pretrained(
    "Qwen/Qwen2.5-3B-Instruct"
)

load_time = time.time() - load_start
print(f"Model loaded in {load_time:.2f} seconds.")

print(f"\n Device Info:")
print(f"  - Model device: {model.device}")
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
    
    chat_history.append({"role": "user", "content": user_input})

    messages = [
        {
            "role": "system",
            "content": "You are a helpful assistant that helps people find information."
        }
    ] + chat_history

    text = tokenizer.apply_chat_template(
        messages,
        tokenize=False,
        add_generation_prompt=True
    )

    model_inputs = tokenizer(
        [text],
        return_tensors="pt",
    ).to(model.device)

    gen_start = time.time()

    generated_ids = model.generate(
        model_inputs.input_ids,
        max_new_tokens=1024,
        max_length=2048,
        do_sample=True,
        temperature=0.7,
        top_k=50,
        top_p=0.95
    )

    gen_time = time.time() - gen_start
    print(f"(Response Generation took {gen_time:.2f} seconds)")

    generated_ids = [
        output_ids[len(input_ids):] for input_ids, output_ids in zip(model_inputs.input_ids, generated_ids)
    ]

    response = tokenizer.batch_decode(generated_ids, skip_special_tokens=True)[0]
    print(f"Assistant: {response}\n")

    chat_history.append({"role": "assistant", "content": response})


