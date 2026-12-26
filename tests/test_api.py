import json
from datetime import datetime, timedelta, timezone

import pika.exceptions
import psycopg2
import pytest
from conftest import load
from fastapi.testclient import TestClient

api = load("api")
KEY = {"X-API-Key": "test-only"}
client = TestClient(api.app, headers=KEY)


@pytest.fixture
def sent(monkeypatch):
    messages = []
    monkeypatch.setattr(api, "publish", messages.append)
    return messages


def body(**changes):
    return {"user_id": "ali", "amount": 100, "location": "İstanbul", "timestamp": "2026-12-26T10:00:00Z"} | changes


def test_accepts_a_transaction(sent):
    response = client.post("/api/transaction", json=body())
    assert response.status_code == 202
    message = json.loads(sent[0])
    assert message["id"] == response.json()["id"]
    assert message["location"] == "İstanbul"


@pytest.mark.parametrize("changes", [
    {"amount": 0}, {"amount": -5}, {"amount": "nan"}, {"amount": "inf"}, {"amount": 1e12},
    {"user_id": ""}, {"user_id": "x" * 51}, {"user_id": "a\x00b"},
    {"location": "  "}, {"location": "x" * 101}, {"timestamp": "dun"},
    {"timestamp": (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()},
])
def test_rejects_bad_values(sent, changes):
    assert client.post("/api/transaction", json=body(**changes)).status_code == 422
    assert sent == []


@pytest.mark.parametrize("raw", ['{"amount": NaN}', '{"user_id": "\\ud800"}', "null", "{"])
def test_strange_json_is_a_client_error(sent, raw):
    response = client.post("/api/transaction", content=raw, headers={"content-type": "application/json"})
    assert response.status_code == 422


@pytest.mark.parametrize("path", ["/api/stats", "/api/user/ali", "/api/stream"])
@pytest.mark.parametrize("headers", [{}, {"X-API-Key": "wrong"}, {"X-API-Key": "ş".encode()}])
def test_needs_the_key(path, headers):
    assert TestClient(api.app).get(path, headers=headers).status_code == 401


def test_sending_needs_the_key(sent):
    assert TestClient(api.app).post("/api/transaction", json=body()).status_code == 401
    assert sent == []


def test_other_websites_get_no_cors_permission():
    response = client.get("/health", headers={"Origin": "https://evil.example"})
    assert "access-control-allow-origin" not in response.headers


def test_outages_do_not_leak_details(monkeypatch):
    def database_down(**_):
        raise psycopg2.OperationalError("password authentication failed for user admin")

    def queue_down(_):
        raise pika.exceptions.AMQPConnectionError("rabbitmq:5672")

    monkeypatch.setattr(api.psycopg2, "connect", database_down)
    monkeypatch.setattr(api, "publish", queue_down)
    for response in (client.get("/api/stats"), client.get("/api/user/ali"), client.post("/api/transaction", json=body())):
        assert response.status_code == 503
        assert "admin" not in response.text and "5672" not in response.text
