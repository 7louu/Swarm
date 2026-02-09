class ModelNotLoadedError(Exception):
    """Raised when a model is not loaded but an operation requires it."""
    pass

class AuthenticationError(Exception):
    """Failed authentication, missing or invalid huggingface credentials."""
    pass

class GenerationError(Exception):
    """An error occurred during text generation."""
    pass

class QuantizationError(Exception):
    """An error occurred during model quantization. Invalid quantization type or incompatible model."""
    pass