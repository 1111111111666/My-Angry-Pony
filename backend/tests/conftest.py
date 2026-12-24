from __future__ import annotations

import os
import re

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

# The application reads DATABASE_URL when backend.app.db is imported. Point it
# to a disposable database before test modules import the FastAPI application.
BASE_DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg2://pony:pony@db:5432/my_angry_pony_test",
)
BASE_URL = make_url(BASE_DATABASE_URL)
TEST_DATABASE = f"{BASE_URL.database}_pytest"

if not re.fullmatch(r"[A-Za-z0-9_]+", TEST_DATABASE):
    raise RuntimeError("Unsafe pytest database name")

ADMIN_URL = BASE_URL.set(database="postgres")
TEST_URL = BASE_URL.set(database=TEST_DATABASE).render_as_string(hide_password=False)


def _with_admin_connection(action):
    engine = create_engine(ADMIN_URL, isolation_level="AUTOCOMMIT")
    try:
        with engine.connect() as connection:
            action(connection)
    finally:
        engine.dispose()


def _replace_test_database(connection) -> None:
    quoted = connection.dialect.identifier_preparer.quote(TEST_DATABASE)
    connection.exec_driver_sql(f"DROP DATABASE IF EXISTS {quoted} WITH (FORCE)")
    connection.exec_driver_sql(f"CREATE DATABASE {quoted}")


def _drop_test_database(connection) -> None:
    quoted = connection.dialect.identifier_preparer.quote(TEST_DATABASE)
    connection.exec_driver_sql(f"DROP DATABASE IF EXISTS {quoted} WITH (FORCE)")


_with_admin_connection(_replace_test_database)
os.environ["DATABASE_URL"] = TEST_URL


@pytest.fixture(autouse=True)
def clean_database():
    """Give every test empty tables without touching the manual test database."""

    from backend.app import models  # noqa: F401
    from backend.app.db import Base, engine

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    from backend.app.main import app

    with TestClient(app) as test_client:
        yield test_client


def pytest_sessionfinish(session, exitstatus):
    """Dispose the application pool and remove only the pytest database."""

    try:
        from backend.app.db import engine

        engine.dispose()
    except (ImportError, AttributeError):
        pass
    _with_admin_connection(_drop_test_database)
