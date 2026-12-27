from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import app
from app.services.stats import RequestStats, StatsMiddleware


def test_window_and_percentiles() -> None:
    metrics = RequestStats(window=3)
    assert metrics.snapshot().response_time_ms.model_dump() == {
        "samples": 0,
        "p50": None,
        "p95": None,
        "p99": None,
    }
    metrics.record(200, 500)
    assert metrics.snapshot().response_time_ms.p99 == 500
    for status, ms in [(200, 30), (401, 10), (503, 20)]:
        metrics.record(status, ms)
    result = metrics.snapshot()
    assert result.total_requests == 4
    assert result.client_errors == result.server_errors == 1
    assert result.response_time_ms.model_dump() == {
        "samples": 3,
        "p50": 20,
        "p95": 29,
        "p99": 29.8,
    }


def test_stats_api(database: object) -> None:
    with TestClient(app) as client:
        before = client.get("/stats").json()
        assert client.get("/health").status_code == 200
        assert client.get("/docs").status_code == 200
        assert "/stats" in client.get("/openapi.json").json()["paths"]
        assert client.get("/stats").json() == before

        assert client.get("/info").status_code == 200
        assert client.delete("/history").status_code == 401
        assert client.post("/auth/login", json={}).status_code == 422
        response = client.get("/stats")
        assert response.status_code == 200
        after = response.json()
        assert after["total_requests"] == before["total_requests"] + 3
        assert after["client_errors"] == before["client_errors"] + 2
        assert after["server_errors"] == before["server_errors"]
        latency = after["response_time_ms"]
        assert 0 <= latency["p50"] <= latency["p95"] <= latency["p99"]


def test_unhandled_error_is_counted_once() -> None:
    api = FastAPI()
    metrics = RequestStats()
    api.add_middleware(StatsMiddleware, stats=metrics)

    @api.get("/failure")
    def failure() -> None:
        raise RuntimeError("test error")

    with TestClient(api, raise_server_exceptions=False) as client:
        assert client.get("/failure").status_code == 500
    result = metrics.snapshot()
    assert result.total_requests == result.server_errors == 1
