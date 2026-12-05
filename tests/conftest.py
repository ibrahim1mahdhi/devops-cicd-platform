"""
Tests run against a real PostgreSQL database (same engine as production).

Locally:  cp .env.example .env && docker compose up -d db   (exposed on localhost:5440)
In CI:    a postgres service container, see .github/workflows/ci.yml
Override with TEST_DATABASE_URL if needed.
"""

import os

from dotenv import dotenv_values


def _local_test_url() -> str:
    env = {**dotenv_values(".env"), **os.environ}
    user = env.get("POSTGRES_USER", "taskflow")
    password = env.get("POSTGRES_PASSWORD", "")
    port = env.get("POSTGRES_PORT", "5440")
    return f"postgresql+psycopg://{user}:{password}@localhost:{port}/taskflow_test"


TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL") or _local_test_url()
# The app reads DATABASE_URL at import time; point it at the test database.
os.environ.setdefault("DATABASE_URL", TEST_DATABASE_URL)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.db.session import Base, get_db  # noqa: E402
from app.main import app  # noqa: E402


def _ensure_database(url: str) -> None:
    """Create the test database if it does not exist yet."""
    base, name = url.rsplit("/", 1)
    admin = create_engine(f"{base}/postgres", isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        exists = conn.scalar(text("SELECT 1 FROM pg_database WHERE datname = :n"), {"n": name})
        if not exists:
            conn.execute(text(f'CREATE DATABASE "{name}"'))
    admin.dispose()


@pytest.fixture(scope="session")
def engine():
    _ensure_database(TEST_DATABASE_URL)
    engine = create_engine(TEST_DATABASE_URL)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def db_session(engine):
    TestingSession = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    session = TestingSession()
    yield session
    session.close()
    # Isolation between tests: wipe every table.
    with engine.begin() as conn:
        tables = ", ".join(t.name for t in Base.metadata.sorted_tables)
        conn.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))


@pytest.fixture
def client(db_session):
    app.dependency_overrides[get_db] = lambda: db_session
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture
def project(client):
    res = client.post("/api/v1/projects", json={"name": "Website redesign", "description": "Q1 initiative"})
    assert res.status_code == 201
    return res.json()
