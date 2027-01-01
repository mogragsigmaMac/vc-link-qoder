"""Browser-only capabilities, key recovery and owner downloads."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Request, Response
from sqlmodel import Session

from vcl.adapters.api.deps import get_session
from vcl.adapters.api.errors import domain_error_response
from vcl.adapters.api.responses import KeyListOut, RevealedKeyOut, WebCapabilitiesOut, returns
from vcl.db.settings import get_settings
from vcl.domain.errors import DomainError, ErrorCode
from vcl.domain.principal import Principal
from vcl.services.auth import authenticate_web_session
from vcl.services.key_recovery import (
    audit_key_access,
    personal_download,
    recovery_enabled,
    reveal_key,
)
from vcl.services.keys import my_keys
from vcl.services.web_auth import SESSION_COOKIE

router = APIRouter(prefix="/api/v1/web", tags=["web"])
SessionDep = Annotated[Session, Depends(get_session, scope="function")]


def trusted_origin(request: Request) -> str | None:
    allowed = {s.strip() for s in get_settings().trusted_origins.split(",")}
    origin = f"{request.url.scheme}://{request.url.netloc}"
    if origin not in allowed or len(request.headers.getlist("host")) != 1:
        return None
    if request.url.scheme == "https":
        return origin
    if (
        request.url.scheme == "http"
        and request.url.hostname in {"127.0.0.1", "::1", "localhost"}
        and request.client is not None
        and request.client.host in {"127.0.0.1", "::1"}
    ):
        return origin
    return None


def require_trusted_origin(request: Request) -> None:
    origin = trusted_origin(request)
    if origin is None:
        raise DomainError(ErrorCode.FORBIDDEN, "Use a trusted VC Link address")
    if request.headers.getlist("origin") != [origin]:
        raise DomainError(ErrorCode.CSRF_REJECTED, "A matching Web origin is required")


def _file_origin(request: Request) -> bool:
    return (
        len(request.headers.getlist("host")) == 1
        and get_settings().plaintext_key_file_origin
        == f"{request.url.scheme}://{request.url.netloc}"
    )


def _web_principal(request: Request, session: Session) -> Principal:
    if "authorization" in request.headers:
        raise DomainError(ErrorCode.UNAUTHENTICATED, "Use a Web session, not an API key")
    return authenticate_web_session(session, request.cookies.get(SESSION_COOKIE))


@router.get("/capabilities", **returns(WebCapabilitiesOut))
def capabilities(request: Request, response: Response) -> WebCapabilitiesOut:
    response.headers["Cache-Control"] = "no-store"
    return WebCapabilitiesOut(
        trusted=trusted_origin(request) is not None, recovery_enabled=recovery_enabled()
    )


@router.get("/keys", **returns(KeyListOut))
def personal_keys(request: Request, session: SessionDep, response: Response) -> KeyListOut:
    response.headers["Cache-Control"] = "no-store"
    keys = my_keys(session, _web_principal(request, session), include_files=_file_origin(request))
    return KeyListOut.model_validate({"keys": keys})


@router.post(
    "/keys/{key_id}/download",
    response_class=Response,
    responses={
        200: {
            "content": {
                "application/octet-stream": {"schema": {"type": "string", "format": "binary"}}
            }
        }
    },
)
def download(key_id: UUID, request: Request, session: SessionDep) -> Response:
    token = request.cookies.get(SESSION_COOKIE)
    try:
        principal = _web_principal(request, session)
        trusted = trusted_origin(request) is not None
        allowed = _file_origin(request) if get_settings().plaintext_key_file_origin else trusted
        if not allowed:
            raise DomainError(ErrorCode.FORBIDDEN, "Personal downloads are not enabled here")
        if request.headers.getlist("origin") != [f"{request.url.scheme}://{request.url.netloc}"]:
            raise DomainError(ErrorCode.CSRF_REJECTED, "A matching Web origin is required")
        prefix, value = personal_download(session, principal, key_id, trusted=trusted)
    except DomainError as error:
        audit_key_access(session, token, key_id, error.code, action="web.key.download")
        refusal = domain_error_response(error)
        refusal.headers["Cache-Control"] = "no-store"
        return refusal
    audit_key_access(session, token, key_id, None, action="web.key.download")
    return Response(
        value,
        media_type="application/octet-stream",
        headers={
            "Cache-Control": "no-store",
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": f'attachment; filename="vc-link-{prefix}.key"',
        },
    )


@router.post("/keys/{key_id}/reveal", **returns(RevealedKeyOut))
def reveal(
    key_id: UUID, request: Request, response: Response, session: SessionDep
) -> RevealedKeyOut | Response:
    token = request.cookies.get(SESSION_COOKIE)
    try:
        principal = _web_principal(request, session)
        require_trusted_origin(request)
        value = reveal_key(session, principal, key_id)
    except DomainError as error:
        audit_key_access(session, token, key_id, error.code, action="web.key.reveal")
        refusal = domain_error_response(error)
        refusal.headers["Cache-Control"] = "no-store"
        return refusal
    audit_key_access(session, token, key_id, None, action="web.key.reveal")
    response.headers["Cache-Control"] = "no-store"
    return RevealedKeyOut(api_key=value)
