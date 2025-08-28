"""Custom exceptions for the ACC Issues Reporter application."""

class ACCBaseException(Exception):
    """Base exception for all ACC-related errors."""
    pass


class AuthenticationError(ACCBaseException):
    """Raised when authentication fails."""
    pass


class TokenExpiredError(AuthenticationError):
    """Raised when the access token has expired."""
    pass


class ProjectNotFoundError(ACCBaseException):
    """Raised when the specified project cannot be found."""
    pass


class APIError(ACCBaseException):
    """Raised when an API call fails."""
    
    def __init__(self, message, status_code=None, response_body=None):
        super().__init__(message)
        self.status_code = status_code
        self.response_body = response_body


class RateLimitError(APIError):
    """Raised when rate limit is exceeded."""
    
    def __init__(self, retry_after=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.retry_after = retry_after