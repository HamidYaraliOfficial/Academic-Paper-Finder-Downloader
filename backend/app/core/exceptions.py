"""Custom exception categories (PART 5.4 of the master prompt) and FastAPI
exception handlers that convert them into clean, consistent JSON responses.
"""

from __future__ import annotations

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse


class AppError(Exception):
    """Base class for all application-level error categories.

    Attributes:
        code: Stable machine-readable error category, e.g. ``"NOT_FOUND"``.
        message: Human-readable explanation.
        http_status: HTTP status code to return.
        details: Optional extra structured context (dict).
    """

    code: str = "APP_ERROR"
    http_status: int = status.HTTP_400_BAD_REQUEST

    def __init__(self, message: str, *, details: dict | None = None):
        super().__init__(message)
        self.message = message
        self.details = details or {}


class NotFoundError(AppError):
    """The requested publication could not be found by any provider."""

    code = "NOT_FOUND"
    http_status = status.HTTP_404_NOT_FOUND


class MetadataOnlyError(AppError):
    """Metadata was found but no full-text copy is available."""

    code = "METADATA_ONLY"
    http_status = status.HTTP_200_OK


class PaywalledError(AppError):
    """A copy exists but is behind a paywall / subscription."""

    code = "PAYWALLED"
    http_status = status.HTTP_200_OK


class AccessRestrictedError(AppError):
    """Access to the resource is restricted (login, institutional access, etc.)."""

    code = "ACCESS_RESTRICTED"
    http_status = status.HTTP_200_OK


class NoOpenAccessCopyError(AppError):
    """No authorized Open Access copy could be located."""

    code = "NO_OPEN_ACCESS_COPY"
    http_status = status.HTTP_200_OK


class APILimitReachedError(AppError):
    """A provider's API rate limit or quota has been reached."""

    code = "API_LIMIT_REACHED"
    http_status = status.HTTP_429_TOO_MANY_REQUESTS


class NetworkError(AppError):
    """A network-level failure occurred while contacting a provider."""

    code = "NETWORK_ERROR"
    http_status = status.HTTP_502_BAD_GATEWAY


class TimeoutError_(AppError):
    """A request timed out."""

    code = "TIMEOUT"
    http_status = status.HTTP_504_GATEWAY_TIMEOUT


class InvalidPDFError(AppError):
    """The downloaded file is not a valid PDF (e.g. an HTML error page)."""

    code = "INVALID_PDF"
    http_status = status.HTTP_422_UNPROCESSABLE_ENTITY


class CorruptedFileError(AppError):
    """The downloaded file appears corrupted or incomplete."""

    code = "CORRUPTED_FILE"
    http_status = status.HTTP_422_UNPROCESSABLE_ENTITY


class AmbiguousMatchError(AppError):
    """Multiple candidate publications match with similar confidence."""

    code = "AMBIGUOUS_MATCH"
    http_status = status.HTTP_409_CONFLICT


class ProviderUnavailableError(AppError):
    """A provider is temporarily unavailable or unreachable."""

    code = "PROVIDER_UNAVAILABLE"
    http_status = status.HTTP_503_SERVICE_UNAVAILABLE


class AuthorizationRequiredError(AppError):
    """The resource requires authorization/credentials this app does not have."""

    code = "AUTHORIZATION_REQUIRED"
    http_status = status.HTTP_401_UNAUTHORIZED


class ManualReviewRequiredError(AppError):
    """Matching confidence is below the configured threshold; needs human review."""

    code = "MANUAL_REVIEW_REQUIRED"
    http_status = status.HTTP_200_OK


class ServiceNotAvailableError(AppError):
    """A dependent service module is not implemented yet (used for stubs)."""

    code = "SERVICE_NOT_AVAILABLE"
    http_status = status.HTTP_501_NOT_IMPLEMENTED


def _error_payload(exc: AppError) -> dict:
    return {
        "error": {
            "code": exc.code,
            "message": exc.message,
            "details": exc.details,
        }
    }


def register_exception_handlers(app: FastAPI) -> None:
    """Register FastAPI exception handlers for all ``AppError`` subclasses."""

    @app.exception_handler(AppError)
    async def _handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(status_code=exc.http_status, content=_error_payload(exc))

    @app.exception_handler(Exception)
    async def _handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "An unexpected error occurred.",
                    "details": {"exception": str(exc)},
                }
            },
        )
