class DomainError(Exception):
    """A business rule was violated. Mapped to HTTP 422 and shown to the agent as a tool error."""

    def __init__(self, message: str, code: str = "domain_error"):
        super().__init__(message)
        self.code = code
