"""Only a same-origin Web session may download an active file owned by that account."""

from datetime import timedelta
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlmodel import Session, select
from tests.helpers import auth_header, bootstrap_team

from vcl.adapters.api.app import app
from vcl.db.models import ApiKey, AuditEvent, PersonalKeyFile, User
from vcl.db.settings import get_settings
from vcl.domain.clock import utcnow
from vcl.domain.keys import hash_secret
from vcl.services.admin import bootstrap_admin, reset_admin_key

SITE = "http://workbench.example.test:18081"
HEADERS = {"Origin": SITE}
LOGIN = "/api/v1/auth/login"
WEB = "/api/v1/web"


def enable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("VCL_PLAINTEXT_KEY_FILE_ORIGIN", SITE)
    monkeypatch.setenv("VCL_TRUSTED_ORIGINS", "")
    monkeypatch.delenv("VCL_KEY_ENCRYPTION_KEY", raising=False)
    monkeypatch.delenv("VCL_KEY_ENCRYPTION_PREVIOUS_KEYS", raising=False)
    get_settings.cache_clear()


def login(client: TestClient, key: str) -> str:
    client.cookies.clear()
    assert client.post(LOGIN, headers=HEADERS, json={"api_key": key}).is_success
    return str(client.get("/api/v1/auth/whoami").json()["key_id"])


def test_only_valid_web_login_adds_legacy_file(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    admin = bootstrap_admin(session, "Admin")
    session.commit()
    with TestClient(app, base_url=SITE) as http:
        key_id = login(http, admin.plaintext)
        endpoint = f"{WEB}/keys/{key_id}/download"
        assert http.post(endpoint, headers=HEADERS).status_code == 403
        enable(monkeypatch)
        assert http.post(endpoint, headers=HEADERS).status_code == 409
        assert http.get(WEB + "/keys").json()["keys"][0]["personal_file"] is False
        assert http.post(LOGIN, json={"api_key": admin.plaintext + "x"}).status_code == 401
        assert http.get("/api/v1/auth/whoami", headers=auth_header(admin.plaintext)).is_success
        assert not session.exec(select(PersonalKeyFile)).all()
        for _ in range(2):
            assert login(http, admin.plaintext) == key_id
        row = session.exec(select(PersonalKeyFile)).one()
        assert row.key_id == UUID(key_id)
        assert hash_secret(row.value) == hash_secret(admin.plaintext)
        assert admin.plaintext not in repr(row) + str(row.model_dump())
        assert http.get(WEB + "/keys").json()["keys"][0]["personal_file"] is True
        assert http.post(endpoint, headers=HEADERS).is_success
        assert session.get_one(ApiKey, row.key_id).encrypted_key is None


def test_download_checks_owner_origin_and_channel_even_for_admin(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    enable(monkeypatch)
    keys = bootstrap_team(session)["keys"]
    assert len(session.exec(select(PersonalKeyFile.key_id)).all()) == len(keys)
    with TestClient(app, base_url=SITE) as http:
        key_id = login(http, keys["dev"])
        route = f"{WEB}/keys/{key_id}/download"
        assert http.get(WEB + "/capabilities").json()["trusted"] is False
        assert http.post(f"{WEB}/keys/{key_id}/reveal", headers=HEADERS).status_code == 403
        response = http.post(route, headers=HEADERS)
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["content-type"] == "application/octet-stream"
        assert response.headers["content-disposition"].endswith(f'{keys["dev"][4:12]}.key"')
        assert hash_secret(response.text) == hash_secret(keys["dev"])
        assert keys["dev"] not in http.get(WEB + "/keys").text
        assert http.post(route).status_code == 403
        assert http.post(route, headers={"Origin": SITE + ".invalid"}).status_code == 403
        assert http.post(route, headers=[("Origin", SITE)] * 2).status_code == 403
        other = "http://another.example.test"
        assert (
            http.post(
                other + route,
                headers={"Origin": other, "Cookie": f"vcl_session={http.cookies['vcl_session']}"},
            ).status_code
            == 403
        )
        for role in ("admin", "qa", "pm"):
            login(http, keys[role])
            refused = http.post(route, headers=HEADERS)
            assert refused.status_code == 403
            assert refused.headers["cache-control"] == "no-store"
            assert keys["dev"] not in refused.text
        assert http.post(route, headers={**HEADERS, **auth_header(keys["dev"])}).status_code == 401
        http.cookies.clear()
        assert http.post(route, headers=HEADERS).status_code == 401
        login(http, keys["admin"])
        revoked = http.post(
            "/api/v1/admin/keys/revoke",
            headers=HEADERS,
            json={"prefix": keys["dev"][4:12], "dry_run": False},
        )
        assert revoked.is_success
        assert session.get(PersonalKeyFile, UUID(key_id)) is None
    events = session.exec(select(AuditEvent).where(AuditEvent.action == "web.key.download")).all()
    assert sum("result=ok" in event.summary for event in events) == 1
    assert len(events) == 10
    assert not any(value in str(events) for value in keys.values())


def test_owner_can_select_another_own_key_but_not_an_inactive_or_mismatched_file(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    enable(monkeypatch)
    original = bootstrap_admin(session, "Admin")
    other = reset_admin_key(session, "Admin")
    session.commit()
    with TestClient(app, base_url=SITE) as http:
        login(http, original.plaintext)
        endpoint = f"{WEB}/keys/{other.key_id}/download"
        result = http.post(endpoint, headers=HEADERS)
        assert result.status_code == 200
        assert hash_secret(result.text) == hash_secret(other.plaintext)
        file = session.get_one(PersonalKeyFile, UUID(other.key_id))
        file.value = original.plaintext
        session.commit()
        assert http.post(endpoint, headers=HEADERS).status_code == 503
        row = session.get_one(ApiKey, UUID(other.key_id))
        row.expires_at = utcnow() - timedelta(minutes=1)
        session.commit()
        assert http.post(endpoint, headers=HEADERS).status_code == 409
        row.expires_at = None
        row.revoked_at = utcnow()
        session.commit()
        assert http.post(endpoint, headers=HEADERS).status_code == 409
        session.get_one(User, UUID(original.user_id)).status = "disabled"
        session.commit()
        assert http.post(endpoint, headers=HEADERS).status_code == 403
