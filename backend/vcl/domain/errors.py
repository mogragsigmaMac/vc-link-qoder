"""Domain errors mapped by each adapter into its own error format."""

from enum import StrEnum
from typing import Any


class ErrorCode(StrEnum):
    UNAUTHENTICATED = "UNAUTHENTICATED"
    FORBIDDEN = "FORBIDDEN"
    NOT_FOUND = "NOT_FOUND"
    CONFLICT = "CONFLICT"
    BOOTSTRAP_REFUSED = "BOOTSTRAP_REFUSED"
    INVALID_KEY = "INVALID_KEY"
    USER_DISABLED = "USER_DISABLED"
    KEY_REVOKED = "KEY_REVOKED"
    KEY_EXPIRED = "KEY_EXPIRED"
    KEY_RECOVERY_UNAVAILABLE = "KEY_RECOVERY_UNAVAILABLE"
    KEY_NOT_RECOVERABLE = "KEY_NOT_RECOVERABLE"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    DATABASE_UNAVAILABLE = "DATABASE_UNAVAILABLE"
    VERSION_CONFLICT = "VERSION_CONFLICT"
    AMBIGUOUS_REF = "AMBIGUOUS_REF"
    LAST_ADMIN_KEY = "LAST_ADMIN_KEY"
    LAST_ADMIN = "LAST_ADMIN"
    PAYLOAD_TOO_LARGE = "PAYLOAD_TOO_LARGE"
    CSRF_REJECTED = "CSRF_REJECTED"
    INVALID_STATE = "INVALID_STATE"
    PROJECT_ARCHIVED = "PROJECT_ARCHIVED"
    EVIDENCE_REQUIRED = "EVIDENCE_REQUIRED"
    TARGET_KIND_MISMATCH = "TARGET_KIND_MISMATCH"
    GATE_NOT_SATISFIED = "GATE_NOT_SATISFIED"


class DomainError(Exception):
    def __init__(
        self,
        code: ErrorCode,
        message: str,
        *,
        hint: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.hint = hint
        self.details = details or {}

    def to_error_body(self) -> dict[str, Any]:
        body: dict[str, Any] = {
            "code": self.code.value,
            "message": self.message,
            "hint": self.hint,
        }
        for key, value in self.details.items():
            if key not in {"code", "message", "hint"}:
                body[key] = value
        return body
