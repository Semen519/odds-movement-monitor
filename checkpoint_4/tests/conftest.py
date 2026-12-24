import os
import secrets
from collections.abc import Iterator
from pathlib import Path
from time import time

import jwt
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateSchema, DropSchema

from app.db.models import User
from app.db.session import get_engine

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def db_url(tmp_path: Path) -> Iterator[str]:
    # PostgreSQL проверяем в отдельной схеме только по явному TEST_DATABASE_URL.
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        yield f"sqlite:///{tmp_path / 'history.sqlite'}"
        return

    schema = f"test_history_{secrets.token_hex(8)}"
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(CreateSchema(schema))
    try:
        isolated = make_url(url).update_query_dict(
            {"options": f"-csearch_path={schema}"}
        )
        yield isolated.render_as_string(hide_password=False)
    finally:
        with engine.begin() as conn:
            conn.execute(DropSchema(schema, cascade=True))
        engine.dispose()


@pytest.fixture
def database(db_url: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[Config]:
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("JWT_SECRET_KEY", secrets.token_hex(32))
    get_engine.cache_clear()
    cfg = Config(str(ROOT / "alembic.ini"))
    command.upgrade(cfg, "head")
    try:
        yield cfg
    finally:
        get_engine().dispose()
        get_engine.cache_clear()


@pytest.fixture
def users(database: Config) -> None:
    with Session(get_engine()) as session:
        session.add_all(
            User(id=i, username=f"user{i}", password_hash="!") for i in (1, 2)
        )
        session.commit()


@pytest.fixture(autouse=True)
def authorize_ml_client(
    request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Исходные тесты ML используют один TestClient, созданный на уровне модуля."""
    if request.path != ROOT / "tests" / "test_forward.py":
        return

    request.getfixturevalue("users")
    client: TestClient = request.module.client
    token = jwt.encode(
        {"sub": "1", "exp": int(time()) + 300},
        os.environ["JWT_SECRET_KEY"],
        algorithm="HS256",
    )
    monkeypatch.setitem(client.headers, "Authorization", f"Bearer {token}")
