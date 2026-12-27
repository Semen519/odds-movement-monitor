import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
example = json.loads((Path(__file__).parents[1] / "example.json").read_text())


def test_forward() -> None:
    response = client.post("/forward", json=example)
    assert response.status_code == 200
    result = response.json()
    assert result["anomaly_probability"] == pytest.approx(0.017214, abs=1e-5)
    assert result["threshold"] == pytest.approx(0.04322, abs=1e-5)
    assert result["is_anomaly"] is False
    assert result["horizon_minutes"] == 10


def test_anomaly() -> None:
    data = example | {
        "minutes_to_kickoff": 15,
        "p_previous_5m": 0.41,
        "p_previous_10m": 0.41,
    }
    result = client.post("/forward", json=data).json()
    assert result["anomaly_probability"] >= result["threshold"]
    assert result["is_anomaly"] is True


def test_missing_history() -> None:
    data = {
        k: v
        for k, v in example.items()
        if k != "others" and not k.startswith("p_previous")
    }
    assert client.post("/forward", json=data).status_code == 200


@pytest.mark.parametrize(
    "changes",
    [
        {"price": 1},
        {"p": 1.1},
        {"minutes_to_kickoff": 10},
        {"outcome": "under_2.5"},
        {"others": [{"bookmaker": "bet365", "p": 0.4}]},
        {"p_end": 0.5},
    ],
)
def test_invalid_input(changes: dict[str, object]) -> None:
    assert client.post("/forward", json=example | changes).status_code == 422
