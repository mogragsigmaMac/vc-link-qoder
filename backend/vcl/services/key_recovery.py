"""Authenticated copies of new API keys. Authentication never calls this decryption path."""

import base64
import logging
import secrets
from typing import Literal
from uuid import UUID

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import Session, col, select

from vcl.db.models import ApiKey, PersonalKeyFile, User, WebSession
from vcl.db.settings import get_settings
from vcl.domain.clock import utcnow
from vcl.domain.enums import Channel, KeyChannel, UserRole, UserStatus
from vcl.domain.errors import DomainError, ErrorCode
from vcl.domain.keys import hash_secret, hashes_match
from vcl.domain.principal import Principal
from vcl.services.audit import record_audit

_NONCE_BYTES = 12


def _unavailable() -> DomainError:
    return DomainError(
        ErrorCode.KEY_RECOVERY_UNAVAILABLE,
        "Key recovery is unavailable. Ask the server administrator to check the encryption keys.",
    )


def _ciphers() -> list[AESGCM]:
    settings = get_settings()
    if settings.key_encryption_key is None and settings.previous_keys is None:
        return []
    if settings.key_encryption_key is None:
        raise _unavailable()
    values = [settings.key_encryption_key.get_secret_value()]
    if settings.previous_keys is not None:
        values.extend(settings.previous_keys.get_secret_value().split(","))
    keys = []
    for encoded in values:
        try:
            key = base64.b64decode(encoded, altchars=b"-_", validate=True)
        except ValueError:
            raise _unavailable() from None
        if len(key) != 32 or base64.urlsafe_b64encode(key).decode("ascii") != encoded:
            raise _unavailable()
        keys.append(AESGCM(key))
    return keys


def recovery_enabled() -> bool:
    try:
        return bool(_ciphers())
    except DomainError:
        return False


def _binding(key: ApiKey) -> bytes:
    return b"vc-link:api-key:v1:" + key.user_id.bytes + key.id.bytes


def encrypt_key(session: Session, row: ApiKey, plaintext: str) -> bytes | None:
    ciphers = _ciphers()
    if not ciphers:
        existing = select(ApiKey.id).where(col(ApiKey.encrypted_key).is_not(None)).limit(1)
        if session.exec(existing).first() is not None:
            raise _unavailable()
        logging.getLogger(__name__).warning(
            "VCL_KEY_ENCRYPTION_KEY is unset: issuing a hash-only key without recovery"
        )
        return None
    nonce = secrets.token_bytes(_NONCE_BYTES)
    return nonce + ciphers[0].encrypt(nonce, plaintext.encode("ascii"), _binding(row))


def store_personal_file(session: Session, row: ApiKey, value: str) -> None:
    """Only the issuer or a successful Web login supplies the original value."""
    if not get_settings().plaintext_key_file_origin or row.encrypted_key is not None:
        return
    if not hashes_match(row.secret_hash, hash_secret(value)):
        raise _unavailable()
    session.execute(
        insert(PersonalKeyFile)
        .values(key_id=row.id, value=value)
        .on_conflict_do_nothing(index_elements=["key_id"])
    )


def _active_key(
    session: Session, principal: Principal, key_id: UUID, *, allow_admin: bool
) -> ApiKey:
    if principal.channel != KeyChannel.WEB or not principal.session_id_hash:
        raise DomainError(ErrorCode.UNAUTHENTICATED, "A Web session is required")
    row = session.get(ApiKey, key_id)
    if row is None or not (
        row.user_id == principal.user.id or (allow_admin and principal.role == UserRole.ADMIN)
    ):
        raise DomainError(ErrorCode.FORBIDDEN, "Cannot retrieve this key")
    user = session.get(User, row.user_id)
    if (
        user is None
        or user.status != UserStatus.ACTIVE
        or row.revoked_at is not None
        or (row.expires_at is not None and row.expires_at <= utcnow())
    ):
        raise DomainError(ErrorCode.INVALID_STATE, "The selected key or its owner is inactive")
    return row


def personal_download(
    session: Session, principal: Principal, key_id: UUID, *, trusted: bool
) -> tuple[str, str]:
    row = _active_key(session, principal, key_id, allow_admin=False)
    if row.encrypted_key is not None:
        if not trusted:
            raise DomainError(ErrorCode.FORBIDDEN, "Encrypted recovery requires a trusted origin")
        return row.prefix, _decrypt(row)
    file = (
        session.get(PersonalKeyFile, row.id) if get_settings().plaintext_key_file_origin else None
    )
    if file is None:
        raise DomainError(ErrorCode.KEY_NOT_RECOVERABLE, "No personal file for this key")
    if not hashes_match(row.secret_hash, hash_secret(file.value)):
        raise _unavailable()
    return row.prefix, file.value


def reveal_key(session: Session, principal: Principal, key_id: UUID) -> str:
    return _decrypt(_active_key(session, principal, key_id, allow_admin=True))


def _decrypt(row: ApiKey) -> str:
    encrypted = row.encrypted_key
    if encrypted is None:
        raise DomainError(
            ErrorCode.KEY_NOT_RECOVERABLE,
            "No encrypted copy exists. Ask an administrator to issue a replacement.",
        )
    nonce, data = encrypted[:_NONCE_BYTES], encrypted[_NONCE_BYTES:]
    for cipher in _ciphers():
        try:
            value = cipher.decrypt(nonce, data, _binding(row)).decode("ascii")
        except InvalidTag:
            continue
        except ValueError:
            raise _unavailable() from None
        if hashes_match(row.secret_hash, hash_secret(value)):
            return value
    raise _unavailable()


def audit_key_access(
    session: Session,
    token: str | None,
    key_id: UUID,
    refusal: ErrorCode | None,
    *,
    action: Literal["web.key.reveal", "web.key.download"],
) -> None:
    actor = session.get(WebSession, hash_secret(token.strip())) if token else None
    owner = session.exec(select(ApiKey.user_id).where(ApiKey.id == key_id)).first()
    result = refusal.value if refusal else "ok"
    record_audit(
        session,
        channel=Channel.WEB,
        action=action,
        actor_user_id=actor.user_id if actor else None,
        api_key_id=actor.api_key_id if actor else None,
        target_kind="api_key",
        target_id=str(key_id),
        summary=f"owner={owner} result={result}",
    )
