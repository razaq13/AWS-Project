class AppError(Exception):
    """Base application error for controlled JSON HTTP error responses."""

    def __init__(self, message, status_code=400, code="BAD_REQUEST", errors=None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.code = code
        self.errors = errors or {}


class BadRequestError(AppError):
    def __init__(self, message="Invalid request", errors=None):
        super().__init__(message=message, status_code=400, code="BAD_REQUEST", errors=errors)


class UnauthorizedError(AppError):
    def __init__(self, message="Authentication required", errors=None):
        super().__init__(message=message, status_code=401, code="UNAUTHORIZED", errors=errors)


class ForbiddenError(AppError):
    def __init__(self, message="You do not have permission to perform this action", errors=None):
        super().__init__(message=message, status_code=403, code="FORBIDDEN", errors=errors)


class NotFoundError(AppError):
    def __init__(self, message="Resource not found", errors=None):
        super().__init__(message=message, status_code=404, code="NOT_FOUND", errors=errors)


class ConflictError(AppError):
    def __init__(self, message="Resource conflict", errors=None):
        super().__init__(message=message, status_code=409, code="CONFLICT", errors=errors)


class ValidationError(AppError):
    def __init__(self, message="Validation failed", errors=None):
        super().__init__(message=message, status_code=422, code="VALIDATION_ERROR", errors=errors)


class ServiceUnavailableError(AppError):
    def __init__(self, message="Service temporarily unavailable", errors=None):
        super().__init__(
            message=message,
            status_code=503,
            code="SERVICE_UNAVAILABLE",
            errors=errors,
        )


class InternalServerError(AppError):
    def __init__(self, message="An internal error occurred", errors=None):
        super().__init__(
            message=message,
            status_code=500,
            code="INTERNAL_SERVER_ERROR",
            errors=errors,
        )
