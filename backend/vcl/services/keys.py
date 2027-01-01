"""API key issue, list, and revoke. Keys inherit the owner's project membership."""

from __future__ import annotations

from datetime import timedelta
from uuid import UUID

from sqlmodel import Session, col, delete, select

from vcl.db.models import ApiKey, PersonalKeyFile, User, WebSession
from vcl.db.settings import get_settings
from vcl.domain.clock import utcnow
from vcl.domain.enums import Channel, UserRole, UserStatus
from vcl.domain.errors import DomainError, ErrorCode
from vcl.domain.keys import issue_key
from vcl.domain.principal import Principal
from vcl.domain.rbac import Operation, require_operation
from vcl.services.audit import record_audit
from vcl.services.key_recovery import encrypt_key, store_personal_file


def issue_user_key(
    session: Session,
    principal: Principal,
    *,
    user_name: str,
    label: str | None = None,
    expires_days: int | None = None,
) -> dict[str, str | bool | None]:
    require_operation(principal, Operation.MANAGE_KEYS)
    user = session.exec(select(User).where(User.name == user_name.strip())).first()
    if user is None:
        raise DomainError(ErrorCode.NOT_FOUND, f'user "{user_name.strip()}" was not found')
    if user.status != UserStatus.ACTIVE.value:
        raise DomainError(ErrorCode.USER_DISABLED, f'user "{user.name}" is disabled')
    if expires_days is not None and expires_days < 1:
        raise DomainError(ErrorCode.VALIDATION_ERROR, "expires-days must be >= 1")

    row, plaintext = create_key(
        session,
        user=user,
        label=(label or "issued").strip() or "issued",
        created_by=principal.user.id,
        expires_days=expires_days,
    )
    record_audit(
        session,
        channel=Channel(principal.channel.value),
        action="admin.key.issue",
        summary=f"issued key {row.prefix} for {user.name}",
        actor_user_id=principal.user.id,
        api_key_id=principal.key_id,
        target_kind="api_key",
        target_id=str(row.id),
    )
    session.flush()
    return {
        "user": user.name,
        "user_id": str(user.id),
        "role": user.role,
        "key_id": str(row.id),
        "key_prefix": row.prefix,
        "label": row.label,
        "api_key": plaintext,
        "recoverable": row.encrypted_key is not None,
        "personal_file": bool(get_settings().plaintext_key_file_origin),
        "expires_at": row.expires_at.isoformat() if row.expires_at else None,
        "note": "Save this key securely."
        if row.encrypted_key is not None or get_settings().plaintext_key_file_origin
        else "This key has no recoverable copy. Save it securely now.",
    }


def list_keys(
    session: Session,
    principal: Principal,
    *,
    user_name: str | None = None,
) -> list[dict[str, str | bool | None]]:
    require_operation(principal, Operation.MANAGE_KEYS)
    return _key_metadata(session, user_name=user_name)


def my_keys(
    session: Session, principal: Principal, *, include_files: bool = False
) -> list[dict[str, str | bool | None]]:
    rows = _key_metadata(session, owner=principal.user.id)
    if include_files:
        ids = session.exec(
            select(PersonalKeyFile.key_id)
            .join(ApiKey, col(ApiKey.id) == col(PersonalKeyFile.key_id))
            .where(ApiKey.user_id == principal.user.id)
        )
        available = {str(key_id) for key_id in ids}
        for row in rows:
            row["personal_file"] = row["key_id"] in available
    return rows


def _key_metadata(
    session: Session, *, user_name: str | None = None, owner: UUID | None = None
) -> list[dict[str, str | bool | None]]:
    statement = select(ApiKey, User).join(User, col(User.id) == col(ApiKey.user_id))
    if owner is not None:
        statement = statement.where(ApiKey.user_id == owner)
    if user_name:
        statement = statement.where(User.name == user_name.strip())
    rows = session.exec(statement.order_by(col(ApiKey.created_at))).all()
    return [
        {
            "key_id": str(api_key.id),
            "prefix": api_key.prefix,
            "label": api_key.label,
            "user": user.name,
            "role": user.role,
            "expires_at": api_key.expires_at.isoformat() if api_key.expires_at else None,
            "revoked_at": api_key.revoked_at.isoformat() if api_key.revoked_at else None,
            "last_used_at": api_key.last_used_at.isoformat() if api_key.last_used_at else None,
            "last_channel": api_key.last_channel,
            "recoverable": api_key.encrypted_key is not None,
        }
        for api_key, user in rows
    ]


def revoke_key(
    session: Session,
    principal: Principal,
    *,
    prefix: str,
    dry_run: bool = False,
) -> dict[str, object]:
    require_operation(principal, Operation.MANAGE_KEYS)
    cleaned = prefix.strip()
    api_key = session.exec(select(ApiKey).where(ApiKey.prefix == cleaned)).first()
    if api_key is None:
        raise DomainError(ErrorCode.NOT_FOUND, f'no API key with prefix "{cleaned}"')
    user = session.get(User, api_key.user_id)
    already = api_key.revoked_at is not None
    sessions = session.exec(
        select(WebSession).where(
            WebSession.api_key_id == api_key.id,
            col(WebSession.revoked_at).is_(None),
        )
    ).all()
    payload: dict[str, object] = {
        "prefix": api_key.prefix,
        "user": user.name if user is not None else None,
        "dry_run": dry_run,
        "already_revoked": already,
        "sessions_to_revoke": len(sessions),
        "changed": not already,
    }
    if dry_run or already:
        return payload
    if user is not None and _would_lock_out_last_admin(session, user, api_key):
        raise DomainError(
            ErrorCode.LAST_ADMIN_KEY,
            "cannot revoke the last active key of the last active admin",
            hint="Issue another admin key before revoking this one.",
        )
    now = utcnow()
    api_key.revoked_at = now
    session.add(api_key)
    session.exec(delete(PersonalKeyFile).where(col(PersonalKeyFile.key_id) == api_key.id))
    for row in sessions:
        row.revoked_at = now
        session.add(row)
    record_audit(
        session,
        channel=Channel(principal.channel.value),
        action="admin.key.revoke",
        summary=f"revoked key {api_key.prefix}",
        actor_user_id=principal.user.id,
        api_key_id=principal.key_id,
        target_kind="api_key",
        target_id=str(api_key.id),
    )
    session.flush()
    payload["revoked_at"] = now.isoformat()
    return payload


def _would_lock_out_last_admin(session: Session, user: User, api_key: ApiKey) -> bool:
    if user.role != UserRole.ADMIN.value or user.status != UserStatus.ACTIVE.value:
        return False
    active_admins = session.exec(
        select(User).where(
            User.role == UserRole.ADMIN.value,
            User.status == UserStatus.ACTIVE.value,
        )
    ).all()
    if len(active_admins) != 1 or active_admins[0].id != user.id:
        return False
    now = utcnow()
    active_keys = [
        row
        for row in session.exec(select(ApiKey).where(ApiKey.user_id == user.id)).all()
        if row.revoked_at is None and (row.expires_at is None or row.expires_at > now)
    ]
    return len(active_keys) == 1 and active_keys[0].id == api_key.id


def create_key(
    session: Session,
    *,
    user: User,
    label: str,
    created_by: UUID,
    expires_days: int | None = None,
) -> tuple[ApiKey, str]:
    expires_at = utcnow() + timedelta(days=expires_days) if expires_days is not None else None
    for _ in range(8):
        issued = issue_key()
        clash = session.exec(select(ApiKey).where(ApiKey.prefix == issued.prefix)).first()
        if clash is not None:
            continue
        row = ApiKey(
            user_id=user.id,
            label=label,
            prefix=issued.prefix,
            secret_hash=issued.secret_hash,
            created_by=created_by,
            expires_at=expires_at,
        )
        if not get_settings().plaintext_key_file_origin:
            row.encrypted_key = encrypt_key(session, row, issued.plaintext)
        session.add(row)
        session.flush()
        store_personal_file(session, row, issued.plaintext)
        return row, issued.plaintext
    raise DomainError(ErrorCode.CONFLICT, "could not allocate a unique API key prefix")
