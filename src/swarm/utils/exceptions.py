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


class ServiceError(Exception):
    def __init__(self, message: str, status_code: int):
        self.message = message
        self.status_code = status_code


class EventNotFoundError(ServiceError):
    """Raised when a requested event is not found in the database."""

    def __init__(self, message: str = "Event not found."):
        super().__init__(message, status_code=404)


class EventAlreadyExistsError(ServiceError):
    """Raised when trying to create an event that already exists in the database."""

    def __init__(self, message: str = "Event already exists."):
        super().__init__(message, status_code=409)


class EventAlreadyProcessingError(ServiceError):
    """Raised when trying to generate content for an event that is already being processed."""

    def __init__(self, message: str = "Event is already being processed."):
        super().__init__(message, status_code=409)


class DraftNotFoundError(ServiceError):
    """Raised when a requested content draft is not found in the database."""

    def __init__(self, message: str = "Content draft not found."):
        super().__init__(message, status_code=404)


class DraftNotApprovedError(ServiceError):
    """Raised when trying to publish a content draft that has not been approved."""

    def __init__(self, message: str = "Content draft has not been approved."):
        super().__init__(message, status_code=400)


class InvalidPlatformError(ServiceError):
    """Raised when an invalid content platform is specified."""

    def __init__(self, message: str = "Invalid content platform specified."):
        super().__init__(message, status_code=400)
