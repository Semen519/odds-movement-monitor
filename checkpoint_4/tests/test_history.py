import json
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
from sqlalchemy import inspect
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.db.session import get_engine
from app.main import app

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE = json.loads((ROOT / "example.json").read_text())


@pytest.fixture
def client(users: None) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


def auth(user: int = 1, ttl: int = 300, key: str | None = None) -> dict[str, str]:
    token = jwt.encode(
        {"sub": str(user), "exp": int(time()) + ttl},
        key or os.environ["JWT_SECRET_KEY"],
        algorithm="HS256",
    )
    return {"Authorization": f"Bearer {token}"}


def test_migration_round_trip(database: Config) -> None:
    command.check(database)
    command.downgrade(database, "base")
    assert not inspect(get_engine()).has_table("predictions")
    assert not inspect(get_engine()).has_table("users")
    command.upgrade(database, "head")
    command.check(database)


def test_record_and_read_prediction(client: TestClient) -> None:
    response = client.post("/forward", headers=auth(), json=EXAMPLE)
    assert response.status_code == 200
    assert response.json()["anomaly_probability"] == pytest.approx(0.017214, abs=1e-5)
    page = client.get("/history", headers=auth()).json()
    assert page["total"] == 1
    item = page["items"][0]
    assert item["request"] == EXAMPLE
    assert item["result"] == response.json()
    assert item["created_at"].endswith("Z")
    assert "user_id" not in item
    assert "password_hash" not in item


def test_filters_and_pagination(client: TestClient) -> None:
    second = EXAMPLE | {
        "fixture_id": "another",
        "minutes_to_kickoff": 15,
        "p_previous_5m": 0.41,
        "p_previous_10m": 0.41,
    }
    for data in (EXAMPLE, second):
        assert client.post("/forward", headers=auth(), json=data).status_code == 200

    page = client.get("/history?limit=1", headers=auth()).json()
    assert page["total"] == 2
    assert len(page["items"]) == 1
    latest = page["items"][0]
    assert latest["request"]["fixture_id"] == "another"
    assert latest["result"]["is_anomaly"] is True
    earlier = client.get("/history?limit=1&offset=1", headers=auth()).json()
    assert earlier["items"][0]["request"] == EXAMPLE
    assert client.get("/history?offset=2", headers=auth()).json()["items"] == []

    for param in ("bookmaker=pinnacle", "outcome=draw", "fixture_id=unknown"):
        assert client.get(f"/history?{param}", headers=auth()).json()["total"] == 0
    query = "/history?bookmaker=bet365&outcome=home&is_anomaly=false"
    assert client.get(query, headers=auth()).json()["items"] == earlier["items"]
    query = f"/history?fixture_id=another&created_from={latest['created_at']}"
    assert client.get(query, headers=auth()).json()["items"] == [latest]
    query = f"/history?fixture_id=another&created_to={latest['created_at']}"
    assert client.get(query, headers=auth()).json()["total"] == 0


def test_history_is_private(client: TestClient) -> None:
    for user in (1, 2):
        data = EXAMPLE | {"fixture_id": f"private-{user}"}
        assert client.post("/forward", headers=auth(user), json=data).status_code == 200
    assert client.get("/history?user_id=2", headers=auth()).status_code == 422
    assert client.delete("/history?user_id=2", headers=auth()).status_code == 400
    assert client.get("/history", headers=auth()).json()["total"] == 1
    assert client.delete("/history", headers=auth()).json() == {"deleted": 1}
    assert client.delete("/history", headers=auth()).json() == {"deleted": 0}
    assert client.get("/history", headers=auth()).json()["total"] == 0
    remaining = client.get("/history", headers=auth(2)).json()
    assert remaining["items"][0]["request"]["fixture_id"] == "private-2"


def test_missing_token_before_database(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("DATABASE_URL", raising=False)
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    with TestClient(app) as public_client:
        assert public_client.post("/forward", json=EXAMPLE).status_code == 401
        assert public_client.get("/history").status_code == 401
        assert public_client.delete("/history").status_code == 401


def test_invalid_token_cannot_access_history(client: TestClient) -> None:
    for headers in (
        {},
        {"Authorization": "Bearer invalid"},
        auth(ttl=-60),
        auth(key=secrets.token_hex(32)),
        auth(user=999),
    ):
        for response in (
            client.get("/history", headers=headers),
            client.delete("/history", headers=headers),
            client.post("/forward", headers=headers, json=EXAMPLE),
        ):
            assert response.status_code == 401
            assert response.headers["WWW-Authenticate"] == "Bearer"


def test_validation_before_writing(client: TestClient) -> None:
    invalid = EXAMPLE | {"price": 1}
    assert client.post("/forward", headers=auth(), json=invalid).status_code == 422
    assert client.get("/history", headers=auth()).json()["total"] == 0
    for param in (
        "limit=0",
        "limit=101",
        "offset=-1",
        "bookmaker=unknown",
        "outcome=bad",
    ):
        assert client.get(f"/history?{param}", headers=auth()).status_code == 422
    period = "created_from=2026-12-02T00:00:00Z&created_to=2026-12-01T00:00:00Z"
    assert client.get(f"/history?{period}", headers=auth()).status_code == 400


def test_failed_commit_rolls_back(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fail_commit(session: Session) -> None:
        session.flush()
        raise OperationalError("COMMIT", None, RuntimeError("connection lost"))

    monkeypatch.setattr(Session, "commit", fail_commit)
    response = client.post("/forward", headers=auth(), json=EXAMPLE)
    assert response.status_code == 503
    assert "connection lost" not in response.text
    assert client.get("/history", headers=auth()).json()["total"] == 0
