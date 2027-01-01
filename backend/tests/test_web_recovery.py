"""Web-only recovery and remembered sessions against the migrated PostgreSQL database."""

import base64
import secrets
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select
from tests.helpers import auth_header, bootstrap_team

from vcl.adapters.api.app import app
from vcl.db.models import ApiKey, AuditEvent, User, WebSession
from vcl.db.settings import get_settings
from vcl.domain.clock import utcnow
from vcl.domain.errors import DomainError
from vcl.domain.keys import hash_secret
from vcl.services.admin import bootstrap_admin, reset_admin_key

ORIGIN = "https://workbench.example.test"
HEADERS = {"Origin": ORIGIN}
WEB = "/api/v1/web"
LOGIN = "/api/v1/auth/login"
ME = "/api/v1/auth/whoami"


def secret() -> str:
    return base64.urlsafe_b64encode(secrets.token_bytes(32)).decode("ascii")


@pytest.fixture
def configured(monkeypatch: pytest.MonkeyPatch) -> str:
    key = secret()
    monkeypatch.setenv("VCL_TRUSTED_ORIGINS", ORIGIN)
    monkeypatch.setenv("VCL_KEY_ENCRYPTION_KEY", key)
    monkeypatch.delenv("VCL_KEY_ENCRYPTION_PREVIOUS_KEYS", raising=False)
    get_settings.cache_clear()
    return key


def login(http: TestClient, key: str) -> str:
    http.cookies.clear()
    assert http.post(LOGIN, json={"api_key": key}, headers=HEADERS).is_success
    return str(http.get(ME).json()["key_id"])


def test_remembered_session_lifetime_and_revocation(session: Session, configured: str) -> None:
    key = bootstrap_team(session)["keys"]["dev"]
    with TestClient(app, base_url=ORIGIN) as http:
        normal = http.post(LOGIN, json={"api_key": key})
        assert "expires=" not in normal.headers["set-cookie"].lower()
        assert "max-age" not in normal.headers["set-cookie"].lower()
        body = {"api_key": key, "remember_device": True}
        assert http.post(LOGIN, json=body).status_code == 403
        assert (
            http.post(LOGIN, json=body, headers={"Origin": ORIGIN + ".untrusted"}).status_code
            == 403
        )
        start = utcnow()
        reply = http.post(LOGIN, json=body, headers=HEADERS)
        expires = datetime.fromisoformat(reply.json()["expires_at"])
        assert start + timedelta(days=7) <= expires <= utcnow() + timedelta(days=7)
        cookie = reply.headers["set-cookie"].lower()
        assert all(flag in cookie for flag in ("httponly", "samesite=lax", "secure", "expires="))
        token = http.cookies["vcl_session"]
        row = session.get_one(WebSession, hash_secret(token))
        assert row.expires_at == expires
        assert http.get(ME).status_code == 200
        session.refresh(row)
        assert row.expires_at == expires

        assert http.post("/api/v1/auth/logout", headers=HEADERS).is_success
        assert http.get(ME, headers={"Cookie": f"vcl_session={token}"}).status_code == 401

        stored = session.get_one(ApiKey, row.api_key_id)
        bound = utcnow().replace(microsecond=0) + timedelta(hours=1)
        stored.expires_at = bound
        session.commit()
        reply = http.post(LOGIN, json=body, headers=HEADERS)
        assert datetime.fromisoformat(reply.json()["expires_at"]) == bound
        assert (
            parsedate_to_datetime(reply.headers["set-cookie"].split("expires=")[1].split(";")[0])
            == bound
        )
        stored.revoked_at = utcnow()
        session.commit()
        assert http.get(ME).status_code == 401


@pytest.mark.parametrize(
    ("origin", "client_host", "trusted"),
    [
        ("http://127.0.0.1:9191", "127.0.0.1", True),
        ("http://127.0.0.1:9191", "192.0.2.1", False),
        ("http://workbench.example.test", "127.0.0.1", False),
        ("https://workbench.example.test:8443", "127.0.0.1", False),
    ],
)
def test_trust_is_explicit_and_public_http_is_never_trusted(
    session: Session,
    configured: str,
    monkeypatch: pytest.MonkeyPatch,
    origin: str,
    client_host: str,
    trusted: bool,
) -> None:
    monkeypatch.setenv(
        "VCL_TRUSTED_ORIGINS",
        f"{ORIGIN}, http://127.0.0.1:9191, http://workbench.example.test",
    )
    get_settings.cache_clear()
    raw = bootstrap_admin(session, "Admin").plaintext
    session.commit()
    with TestClient(app, base_url=origin, client=(client_host, 43210)) as http:
        key_id = login(http, raw)
        headers = {"Origin": origin, "X-Forwarded-Proto": "https"}
        assert http.get(WEB + "/capabilities", headers=headers).json() == {
            "trusted": trusted,
            "recovery_enabled": True,
        }
        assert http.post(
            LOGIN, json={"api_key": raw, "remember_device": True}, headers=headers
        ).status_code == (200 if trusted else 403)
        response = http.post(f"{WEB}/keys/{key_id}/reveal", headers=headers)
        assert response.status_code == (200 if trusted else 403)
        assert (raw in response.text) == trusted


def test_recovery_is_scoped_to_cookie_owner_or_admin_and_audited(
    session: Session,
    configured: str,
) -> None:
    keys = bootstrap_team(session)["keys"]
    with TestClient(app, base_url=ORIGIN) as http:
        target_id = login(http, keys["dev"])
        identity = http.get(ME).json()
        route = f"{WEB}/keys/{target_id}/reveal"
        listing = http.get(WEB + "/keys?user=Admin")
        assert [row["key_id"] for row in listing.json()["keys"]] == [target_id]
        assert listing.json()["keys"][0]["recoverable"]
        assert keys["dev"] not in listing.text
        assert http.get(WEB + "/keys", headers=auth_header(keys["dev"])).status_code == 401

        for caller in ("dev", "admin"):
            login(http, keys[caller])
            download = http.post(f"{WEB}/keys/{target_id}/download", headers=HEADERS)
            assert download.status_code == (200 if caller == "dev" else 403)
            assert (keys["dev"] in download.text) == (caller == "dev")
            response = http.post(route, headers=HEADERS)
            assert response.status_code == 200
            assert response.json() == {"api_key": keys["dev"]}
            assert response.headers["cache-control"] == "no-store"

        admin_list = http.get("/api/v1/admin/keys")
        assert len(admin_list.json()["keys"]) == len(keys)
        assert all(key not in admin_list.text for key in keys.values())
        assert not any(k in str(http.get(ME).json()) for k in keys.values())
        assert http.post(route, headers={"Origin": ORIGIN + ".untrusted"}).status_code == 403
        assert http.post(route).status_code == 403
        assert (
            http.post(route, headers={**HEADERS, **auth_header(keys["admin"], "web")}).status_code
            == 401
        )
        login(http, keys["pm"])
        denied = http.post(route, headers=HEADERS)
        assert denied.status_code == 403
        assert denied.headers["cache-control"] == "no-store"
        assert keys["dev"] not in denied.text
        http.cookies.clear()
        assert http.post(route, headers=HEADERS).status_code == 401

    audits = session.exec(select(AuditEvent).where(AuditEvent.action == "web.key.reveal")).all()
    assert len(audits) == 7
    assert all(row.target_id == target_id for row in audits)
    assert all(identity["user"]["id"] in row.summary for row in audits)
    assert sum("result=ok" in row.summary for row in audits) == 2
    assert len({row.actor_user_id for row in audits if row.actor_user_id}) == 3
    assert not any(key in str(audits) for key in keys.values())


def test_disabling_ends_every_session_even_after_reactivation(
    session: Session, configured: str
) -> None:
    keys = bootstrap_team(session)["keys"]
    with TestClient(app, base_url=ORIGIN) as http:
        tokens = []
        for remember in (False, True):
            http.cookies.clear()
            body = {"api_key": keys["dev"], "remember_device": remember}
            assert http.post(LOGIN, json=body, headers=HEADERS).is_success
            tokens.append(http.cookies["vcl_session"])
        target_id = http.get(ME).json()["key_id"]
        http.cookies.clear()
        admin = auth_header(keys["admin"])
        issued = http.post("/api/v1/admin/keys", headers=admin, json={"user": "Dev Dan"})
        assert issued.json()["recoverable"] is True
        disabled = http.post("/api/v1/admin/users/disable", headers=admin, json={"user": "Dev Dan"})
        assert disabled.is_success
        owner = session.exec(select(User).where(User.name == "Dev Dan")).one()
        assert owner.status == "disabled"
        for status in ("disabled", "active"):
            owner.status = status
            session.commit()
            for token in tokens:
                http.cookies.set("vcl_session", token)
                assert http.get(ME).status_code == 401
                assert (
                    http.post(f"{WEB}/keys/{target_id}/reveal", headers=HEADERS).status_code == 401
                )


def test_recovery_rechecks_role_owner_and_session_on_every_request(
    session: Session, configured: str
) -> None:
    keys = bootstrap_team(session)["keys"]
    with TestClient(app, base_url=ORIGIN) as http:
        target_id = login(http, keys["dev"])
        route = f"{WEB}/keys/{target_id}/reveal"
        login(http, keys["pm"])
        row = session.get_one(WebSession, hash_secret(http.cookies["vcl_session"]))
        caller = session.get_one(User, row.user_id)
        caller.role = "admin"
        session.commit()
        assert http.post(route, headers=HEADERS).is_success
        caller.role = "pm"
        session.commit()
        assert http.post(route, headers=HEADERS).status_code == 403
        caller.status = "disabled"
        session.commit()
        assert http.post(route, headers=HEADERS).json()["error"]["code"] == "USER_DISABLED"
        caller.status = "active"
        row.expires_at = utcnow() - timedelta(seconds=1)
        session.commit()
        assert http.post(route, headers=HEADERS).status_code == 401

    audits = session.exec(select(AuditEvent).where(AuditEvent.action == "web.key.reveal")).all()
    assert len(audits) == 4
    assert all(
        event.actor_user_id == caller.id and event.target_id == target_id for event in audits
    )
    assert any("result=UNAUTHENTICATED" in event.summary for event in audits)


def test_swapped_ciphertext_and_inactive_target_are_refused(
    session: Session,
    configured: str,
) -> None:
    keys = bootstrap_team(session)["keys"]
    with TestClient(app, base_url=ORIGIN) as http:
        target = login(http, keys["dev"])
        login(http, keys["admin"])
        route = f"{WEB}/keys/{target}/reveal"
        rows = {item.prefix: item for item in session.exec(select(ApiKey)).all()}
        row = rows[keys["dev"][4:12]]
        other = rows[keys["pm"][4:12]]
        original = row.encrypted_key
        assert original is not None and keys["dev"].encode() not in original
        assert row.secret_hash == hash_secret(keys["dev"])
        row.encrypted_key = other.encrypted_key
        session.commit()
        refused = http.post(route, headers=HEADERS)
        assert refused.status_code == 503
        assert keys["dev"] not in refused.text and keys["pm"] not in refused.text
        row.encrypted_key = original
        row.expires_at = utcnow() - timedelta(hours=1)
        session.commit()
        assert http.post(route, headers=HEADERS).status_code == 409
        row.expires_at = None
        row.revoked_at = utcnow()
        session.commit()
        assert http.post(route, headers=HEADERS).status_code == 409
        owner = session.get_one(User, other.user_id)
        owner.status = "disabled"
        session.commit()
        assert http.post(f"{WEB}/keys/{other.id}/reveal", headers=HEADERS).status_code == 409
        assert http.get(ME).is_success


def test_rotation_failure_and_legacy_keys(
    session: Session,
    configured: str,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("VCL_KEY_ENCRYPTION_KEY")
    get_settings.cache_clear()
    legacy = bootstrap_admin(session, "Admin")
    session.commit()
    monkeypatch.setenv("VCL_KEY_ENCRYPTION_KEY", configured)
    get_settings.cache_clear()
    replacement = reset_admin_key(session, "Admin")
    session.commit()
    route = f"{WEB}/keys/{replacement.key_id}/reveal"

    with TestClient(app, base_url=ORIGIN) as http:
        login(http, legacy.plaintext)
        missing = http.post(f"{WEB}/keys/{legacy.key_id}/reveal", headers=HEADERS)
        assert missing.json()["error"]["code"] == "KEY_NOT_RECOVERABLE"
        assert http.post(route, headers=HEADERS).json()["api_key"] == replacement.plaintext

        monkeypatch.setenv("VCL_KEY_ENCRYPTION_KEY", secret())
        get_settings.cache_clear()
        assert http.post(route, headers=HEADERS).status_code == 503
        monkeypatch.setenv("VCL_KEY_ENCRYPTION_PREVIOUS_KEYS", configured)
        get_settings.cache_clear()
        assert http.post(route, headers=HEADERS).json()["api_key"] == replacement.plaintext

        for value in ("", "invalid-secret"):
            monkeypatch.setenv("VCL_KEY_ENCRYPTION_KEY", value)
            get_settings.cache_clear()
            login(http, replacement.plaintext)
            assert http.post(route, headers=HEADERS).status_code == 503
            failure = http.post("/api/v1/admin/keys", json={"user": "Admin"}, headers=HEADERS)
            assert failure.status_code == 503
            assert "invalid-secret" not in failure.text
            assert len(http.get(WEB + "/keys").json()["keys"]) == 2

    monkeypatch.delenv("VCL_KEY_ENCRYPTION_KEY")
    monkeypatch.delenv("VCL_KEY_ENCRYPTION_PREVIOUS_KEYS")
    get_settings.cache_clear()
    with pytest.raises(DomainError, match="Key recovery is unavailable"):
        reset_admin_key(session, "Admin")
