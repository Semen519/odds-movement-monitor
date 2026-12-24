import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app


def test_info() -> None:
    assert TestClient(app).get("/info").status_code == 200


def test_auth_flow(database: object) -> None:
    client = TestClient(app)
    data = {"username": "diana", "password": "long-password"}
    response = client.post("/auth/register", json=data)
    assert response.status_code == 201
    assert set(response.json()) == {"id", "username"}
    assert client.post("/auth/register", json=data).status_code == 409
    assert client.post("/auth/register", json={}).status_code == 422
    assert client.post("/auth/login", json=data | {"password": "wrong-password"}).status_code == 401
    token = client.post("/auth/login", json=data).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    example = json.loads((Path(__file__).parents[1] / "example.json").read_text())
    assert client.post("/forward", headers=headers, json=example).status_code == 200
    assert client.get("/history", headers=headers).json()["total"] == 1
    assert client.delete("/history", headers=headers).json() == {"deleted": 1}


def test_health(database: object) -> None:
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"ready": True, "database": True, "model": True}


def test_health_model_failure(database: object) -> None:
    from unittest.mock import patch

    with patch("app.api.info.load_model", side_effect=OSError("missing model")):
        response = TestClient(app).get("/health")
    assert response.status_code == 503
    assert response.json() == {"ready": False, "database": True, "model": False}


def test_configuration_and_login_errors(database: object) -> None:
    import os
    from unittest.mock import patch

    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app.core.security import password_hash
    from app.db.models import User
    from app.db.session import get_engine

    client = TestClient(app)
    data = {"username": "checks", "password": "long-password"}
    assert client.post("/auth/register", json=data).status_code == 201
    with Session(get_engine()) as session:
        user = session.scalar(select(User).where(User.username == "checks"))
        assert user is not None
        assert user.password_hash.startswith("$argon2")
        assert password_hash.verify(data["password"], user.password_hash)
    wrong = client.post("/auth/login", json=data | {"password": "wrong-password"})
    missing = client.post("/auth/login", json=data | {"username": "unknown"})
    assert wrong.status_code == missing.status_code == 401
    assert wrong.json() == missing.json()
    for key, value in (("JWT_SECRET_KEY", ""), ("JWT_SECRET_KEY", "short"),
                       ("ACCESS_TOKEN_EXPIRE_MINUTES", "0"),
                       ("ACCESS_TOKEN_EXPIRE_MINUTES", "invalid")):
        with patch.dict(os.environ, {key: value}):
            assert client.post("/auth/login", json=data).status_code == 503
    for changes in ({"username": ""}, {"username": " leading"},
                    {"username": "x" * 65}, {"password": "short"},
                    {"password": "x" * 129}, {"extra": "forbidden"}):
        for path in ("/auth/register", "/auth/login"):
            assert client.post(path, json=data | changes).status_code == 422


def test_health_database_failure() -> None:
    from unittest.mock import patch

    from sqlalchemy.exc import OperationalError

    with patch("app.api.info.get_engine", side_effect=OperationalError("", None, OSError())):
        response = TestClient(app).get("/health")
    assert response.status_code == 503
    assert response.json() == {"ready": False, "database": False, "model": True}


def test_docs_contract() -> None:
    client = TestClient(app)
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    for path in ("/info", "/health", "/auth/register", "/auth/login"):
        assert path in paths
    assert "201" in paths["/auth/register"]["post"]["responses"]
    assert {"201", "409", "422", "503"} <= paths["/auth/register"]["post"]["responses"].keys()
    assert {"200", "401", "422", "503"} <= paths["/auth/login"]["post"]["responses"].keys()
    assert paths["/forward"]["post"]["security"]
