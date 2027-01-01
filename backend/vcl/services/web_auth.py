"""Web login, logout, and CSRF origin checks."""

from __future__ import annotations

import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from urllib.parse import urlparse

from sqlmodel import Session

from vcl.db.models import ApiKey, WebSession
from vcl.db.session import session_scope
from vcl.db.settings import get_settings
from vcl.domain.clock import utcnow
from vcl.domain.enums import Channel, KeyChannel
from vcl.domain.errors import DomainError, ErrorCode
from vcl.domain.keys import hash_secret
from vcl.domain.principal import Principal
from vcl.services.audit import record_audit
from vcl.services.auth import authenticate_api_key, authenticate_web_session
from vcl.services.key_recovery import store_personal_file

SESSION_COOKIE = "vcl_session"


@dataclass(frozen=True, slots=True)
class LoginResult:
    principal: Principal
    token: str
    expires_at: datetime


def login_with_api_key(
    session: Session, raw_key: str, *, remember_device: bool = False
) -> LoginResult:
    try:
        principal = authenticate_api_key(
            session,
            raw_key,
            channel=KeyChannel.WEB,
            audit_action=None,
        )
    except DomainError as exc:
        # Free the request's connection first: holding two per login can exhaust the pool.
        session.rollback()
        with session_scope() as audit_session:
            record_audit(
                audit_session,
                channel=Channel.WEB,
                action="auth.login_failed",
                summary=f"login failed: {exc.code.value}",
            )
        raise

    token = secrets.token_urlsafe(32)
    lifespan = (
        timedelta(days=7) if remember_device else timedelta(hours=get_settings().session_ttl_hours)
    )
    expires_at = utcnow() + lifespan
    api_key = session.get_one(ApiKey, principal.key_id)
    store_personal_file(session, api_key, raw_key)
    if api_key.expires_at is not None:
        expires_at = min(expires_at, api_key.expires_at.astimezone(UTC))
    session.add(
        WebSession(
            id_hash=hash_secret(token),
            user_id=principal.user.id,
            api_key_id=principal.key_id,
            expires_at=expires_at,
        )
    )
    record_audit(
        session,
        channel=Channel.WEB,
        action="auth.login",
        summary=f"web login for {principal.user.name}",
        actor_user_id=principal.user.id,
        api_key_id=principal.key_id,
        target_kind="user",
        target_id=str(principal.user.id),
    )
    session.flush()
    return LoginResult(
        principal=principal,
        token=token,
        expires_at=expires_at,
    )


def logout_session(session: Session, token: str | None) -> None:
    if token is None or not token.strip():
        return
    principal = authenticate_web_session(session, token)
    row = session.get(WebSession, hash_secret(token.strip()))
    if row is not None and row.revoked_at is None:
        row.revoked_at = utcnow()
        session.add(row)
    record_audit(
        session,
        channel=Channel.WEB,
        action="auth.logout",
        summary=f"web logout for {principal.user.name}",
        actor_user_id=principal.user.id,
        api_key_id=principal.key_id,
        target_kind="user",
        target_id=str(principal.user.id),
    )
    session.flush()


def require_csrf_origin(
    *,
    origin: str | None,
    request_origin: str,
    cookie_authenticated: bool,
    method: str,
) -> None:
    if not cookie_authenticated:
        return
    if method.upper() in {"GET", "HEAD", "OPTIONS"}:
        return
    if origin is None or not origin.strip():
        raise DomainError(
            ErrorCode.CSRF_REJECTED,
            "missing Origin header on cookie-authenticated write",
            hint="Browser writes must send a matching Origin header.",
        )
    parsed = urlparse(origin.strip())
    incoming = f"{parsed.scheme}://{parsed.netloc}"
    if incoming != request_origin:
        raise DomainError(
            ErrorCode.CSRF_REJECTED,
            "Origin does not match this server",
            hint="Retry the write from the VC Link web origin.",
        )
