from typing import Optional


class DomainError(Exception):
    """Base class for errors a domains/ operation raises on invariant violation.
    Subclasses set `code` once; adapters/http.py translates to an HTTP status
    via the @app.errorhandler registrations in app.py."""

    code: str = "internal_error"
    message: str = "internal error"

    def __init__(self, message: Optional[str] = None, *, code: Optional[str] = None):
        self.code = code or self.code
        self.message = message or self.message
        super().__init__(self.message)


class NotFoundError(DomainError):
    code = "not_found"


class ConflictError(DomainError):
    code = "conflict"


class ValidationError(DomainError):
    code = "validation"


class AuthError(DomainError):
    code = "unauthorized"


class ForbiddenError(DomainError):
    code = "forbidden"


class RateLimitError(DomainError):
    code = "rate_limited"


class ExternalServiceError(DomainError):
    code = "external_service"
