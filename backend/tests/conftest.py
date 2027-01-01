"""Shared fixtures: real PostgreSQL, migrated schema, isolated tables."""

from __future__ import annotations

import os
import socket
import subprocess
import time
from collections.abc import Iterator
from pathlib import Path

import httpx
import pytest
from sqlalchemy import text
from sqlmodel import Session
from tests.qa_team import QaTeam

from vcl.db.session import get_engine, reset_engine
from vcl.db.settings import get_settings

BACKEND = Path(__file__).resolve().parents[1]

TABLES = (
    "impact_flag_tasks",
    "impact_flags",
    "evidences",
    "test_feedback_targets",
    "test_feedbacks",
    "test_run_results",
    "test_runs",
    "trace_links",
    "revisions",
    "ui_spec_images",
    "ui_specs",
    "prd_items",
    "raw_requirements",
    "system_designs",
    "dev_tasks",
    "test_cases",
    "builds",
    "code_counters",
    "audit_events",
    "web_sessions",
    "personal_key_files",
    "api_keys",
    "project_members",
    "users",
    "projects",
)


def pytest_configure() -> None:
    os.environ.setdefault(
        "DATABASE_URL",
        "postgresql+psycopg://vcl:vcl@127.0.0.1:5432/vcl",
    )
    os.environ.setdefault("VCL_DATA_DIR", str(BACKEND / ".tmp-data"))
    get_settings.cache_clear()
    reset_engine()


@pytest.fixture(scope="session", autouse=True)
def migrated_database() -> Iterator[None]:
    from alembic import command
    from alembic.config import Config

    cfg = Config("alembic.ini")
    command.upgrade(cfg, "head")
    yield


@pytest.fixture(autouse=True)
def clean_tables(migrated_database: None) -> Iterator[None]:
    engine = get_engine()
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {', '.join(TABLES)} RESTART IDENTITY CASCADE"))
    yield
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {', '.join(TABLES)} RESTART IDENTITY CASCADE"))


@pytest.fixture(autouse=True)
def data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Path]:
    """Uploads go to a directory of their own, here and in the live_server process."""
    monkeypatch.setenv("VCL_DATA_DIR", str(tmp_path / "data"))
    get_settings.cache_clear()
    yield tmp_path / "data"
    get_settings.cache_clear()


@pytest.fixture
def qa_team(session: Session) -> QaTeam:
    return QaTeam(session)


@pytest.fixture
def session() -> Iterator[Session]:
    db = Session(get_engine())
    try:
        yield db
        db.commit()
    finally:
        db.close()


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


@pytest.fixture
def live_server() -> Iterator[str]:
    port = _free_port()
    env = os.environ.copy()
    env.setdefault("DATABASE_URL", "postgresql+psycopg://vcl:vcl@127.0.0.1:5432/vcl")
    process = subprocess.Popen(
        [
            "uv",
            "run",
            "uvicorn",
            "vcl.adapters.api.app:app",
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
            "--workers",
            "1",
        ],
        cwd=BACKEND,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )
    base = f"http://127.0.0.1:{port}"
    deadline = time.time() + 20
    last_error = "server did not start"
    while time.time() < deadline:
        if process.poll() is not None:
            output = process.stdout.read() if process.stdout else ""
            raise RuntimeError(f"uvicorn exited early: {output}")
        try:
            response = httpx.get(f"{base}/health", timeout=0.5)
            if response.status_code == 200:
                break
        except httpx.HTTPError as exc:
            last_error = str(exc)
        time.sleep(0.1)
    else:
        process.terminate()
        raise RuntimeError(last_error)
    try:
        yield base
    finally:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)
