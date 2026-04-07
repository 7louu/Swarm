from enum import Enum

import torch
from transformers import BitsAndBytesConfig


class QuantizationType(Enum):
    NONE = "none"
    INT8 = "int8"
    INT4 = "int4"


bnb_4bit_config = BitsAndBytesConfig(
    load_in_4bit=True,
    bnb_4bit_quant_type="nf4",
    bnb_4bit_compute_dtype=torch.float16,
    bnb_4bit_use_double_quant=True,
)

bnb_8bit_config = BitsAndBytesConfig(load_in_8bit=True, llm_int8_threshold=5.5)


def factory_quantization_config(
    quantization_type: QuantizationType,
) -> BitsAndBytesConfig:
    if quantization_type == QuantizationType.INT4:
        return bnb_4bit_config
    elif quantization_type == QuantizationType.INT8:
        return bnb_8bit_config
    else:
        return None
