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

class EventNotFoundError(Exception):
    """Raised when a requested event is not found in the database."""
    pass

class EventAlreadyExistsError(Exception):
    """Raised when trying to create an event that already exists in the database."""
    pass