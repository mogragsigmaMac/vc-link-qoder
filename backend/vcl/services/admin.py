"""Local bootstrap and key recovery. Direct database access is intentional."""

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import func
from sqlmodel import Session, select

from vcl.db.models import ApiKey, User
from vcl.domain.enums import Channel, UserRole, UserStatus
from vcl.domain.errors import DomainError, ErrorCode
from vcl.services.audit import record_audit
from vcl.services.keys import create_key


@dataclass(frozen=True, slots=True)
class IssuedAdminKey:
    user_id: str
    user_name: str
    role: str
    key_id: str
    key_prefix: str
    plaintext: str
    label: str


def bootstrap_admin(session: Session, name: str) -> IssuedAdminKey:
    cleaned = _require_name(name)
    existing = session.exec(select(func.count()).select_from(User)).one()
    if existing:
        raise DomainError(
            ErrorCode.BOOTSTRAP_REFUSED,
            "bootstrap refused: at least one user already exists",
            hint=(
                "bootstrap runs only on an empty database. "
                'Recover a lost admin key with: vcl-admin reset-key --name "<admin_name>"'
            ),
        )

    user = User(name=cleaned, role=UserRole.ADMIN.value, status=UserStatus.ACTIVE.value)
    session.add(user)
    session.flush()

    row, plaintext = create_key(session, user=user, label="bootstrap", created_by=user.id)
    record_audit(
        session,
        channel=Channel.BOOTSTRAP,
        action="admin.bootstrap",
        summary=f"bootstrapped admin {cleaned} with key prefix {row.prefix}",
        actor_user_id=user.id,
        api_key_id=row.id,
        target_kind="user",
        target_id=str(user.id),
    )
    session.flush()
    return _admin_key(user, row, plaintext)


def reset_admin_key(session: Session, name: str) -> IssuedAdminKey:
    cleaned = _require_name(name)
    user = session.exec(select(User).where(User.name == cleaned)).first()
    if user is None:
        raise DomainError(
            ErrorCode.NOT_FOUND,
            f'no user named "{cleaned}"',
            hint='Example: vcl-admin reset-key --name "Admin"',
        )
    if user.role != UserRole.ADMIN.value:
        raise DomainError(
            ErrorCode.FORBIDDEN,
            f'user "{cleaned}" is not an admin',
            hint="reset-key only issues a key for an existing active admin.",
        )
    if user.status != UserStatus.ACTIVE.value:
        raise DomainError(
            ErrorCode.USER_DISABLED,
            f'admin "{cleaned}" is disabled',
        )

    row, plaintext = create_key(session, user=user, label="reset", created_by=user.id)
    record_audit(
        session,
        channel=Channel.RESET,
        action="admin.reset_key",
        summary=f"reset key for admin {cleaned} with prefix {row.prefix}",
        actor_user_id=user.id,
        api_key_id=row.id,
        target_kind="api_key",
        target_id=str(row.id),
    )
    session.flush()
    return _admin_key(user, row, plaintext)


def _require_name(name: str) -> str:
    cleaned = name.strip()
    if not cleaned:
        raise DomainError(
            ErrorCode.VALIDATION_ERROR,
            "admin name is required",
            hint='Example: vcl-admin bootstrap --name "Admin"',
        )
    return cleaned


def _admin_key(user: User, row: ApiKey, plaintext: str) -> IssuedAdminKey:
    return IssuedAdminKey(
        user_id=str(user.id),
        user_name=user.name,
        role=user.role,
        key_id=str(row.id),
        key_prefix=row.prefix,
        plaintext=plaintext,
        label=row.label,
    )


def count_users(session: Session) -> int:
    value = session.exec(select(func.count()).select_from(User)).one()
    return int(value)


def list_admin_keys(session: Session, user_id: UUID) -> list[ApiKey]:
    return list(session.exec(select(ApiKey).where(ApiKey.user_id == user_id)).all())
