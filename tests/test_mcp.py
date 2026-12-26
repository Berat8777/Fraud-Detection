from datetime import datetime, timezone

import pytest
from conftest import load
from starlette.testclient import TestClient

mcp = load("mcp")
HEADERS = {"Accept": "application/json, text/event-stream", "Host": "localhost:8001"}
TOKEN = {"Authorization": "Bearer test-only"}
NOW = datetime(2026, 12, 26, 10, 0, tzinfo=timezone.utc)


@pytest.fixture
def client():
    with TestClient(mcp.create_app()) as client:
        yield client


def list_tools(client, headers):
    return client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"}, headers=HEADERS | headers)


def test_needs_the_token(client):
    assert list_tools(client, {}).status_code == 401
    assert list_tools(client, {"Authorization": "Bearer wrong"}).status_code == 401


def test_lists_the_tools(client):
    response = list_tools(client, TOKEN)
    assert response.status_code == 200
    assert {tool["name"] for tool in response.json()["result"]["tools"]} == {"get_recent_frauds", "check_user_status"}


def test_other_host_names_are_refused(client):
    assert list_tools(client, TOKEN | {"Host": "evil.example"}).status_code == 421


def test_user_report_shows_the_time(monkeypatch):
    monkeypatch.setattr(mcp, "query", lambda *_: [(100, "Ankara", NOW, False), (900, "İzmir", NOW, True)])
    report = mcp.check_user_status("ali")
    assert "Son 2 işlemin 1 tanesi" in report
    assert "2026-12-26 10:00:00 UTC | Ankara | 100 TRY | TEMİZ" in report
