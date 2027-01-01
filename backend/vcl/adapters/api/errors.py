"""Map domain errors onto HTTP responses."""

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from vcl.domain.errors import DomainError, ErrorCode
from vcl.domain.parsing import describe_errors

_STATUS = {
    ErrorCode.UNAUTHENTICATED: 401,
    ErrorCode.INVALID_KEY: 401,
    ErrorCode.KEY_REVOKED: 401,
    ErrorCode.KEY_EXPIRED: 401,
    ErrorCode.KEY_RECOVERY_UNAVAILABLE: 503,
    ErrorCode.KEY_NOT_RECOVERABLE: 409,
    ErrorCode.USER_DISABLED: 403,
    ErrorCode.FORBIDDEN: 403,
    ErrorCode.CSRF_REJECTED: 403,
    ErrorCode.NOT_FOUND: 404,
    ErrorCode.CONFLICT: 409,
    ErrorCode.BOOTSTRAP_REFUSED: 409,
    ErrorCode.VERSION_CONFLICT: 409,
    ErrorCode.AMBIGUOUS_REF: 409,
    ErrorCode.LAST_ADMIN_KEY: 409,
    ErrorCode.LAST_ADMIN: 409,
    ErrorCode.INVALID_STATE: 409,
    ErrorCode.PROJECT_ARCHIVED: 409,
    ErrorCode.GATE_NOT_SATISFIED: 409,
    ErrorCode.VALIDATION_ERROR: 422,
    ErrorCode.EVIDENCE_REQUIRED: 422,
    ErrorCode.TARGET_KIND_MISMATCH: 422,
    ErrorCode.PAYLOAD_TOO_LARGE: 413,
    ErrorCode.DATABASE_UNAVAILABLE: 503,
}


def domain_error_response(error: DomainError) -> JSONResponse:
    return JSONResponse(
        status_code=_STATUS.get(error.code, 400),
        content={"error": error.to_error_body()},
    )


async def domain_error_handler(_request: Request, exc: Exception) -> JSONResponse:
    if not isinstance(exc, DomainError):
        raise exc
    return domain_error_response(exc)


async def request_validation_handler(_request: Request, exc: Exception) -> JSONResponse:
    """Report malformed requests in the same error format as every other failure."""
    if not isinstance(exc, RequestValidationError):
        raise exc
    return domain_error_response(
        DomainError(
            ErrorCode.VALIDATION_ERROR,
            describe_errors(exc.errors()),
            hint="Check the field names and types in /openapi.json.",
        )
    )
