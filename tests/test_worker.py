import json
import uuid
from unittest.mock import Mock

import psycopg2
import pytest
from conftest import load

worker = load("worker")
METHOD = Mock(delivery_tag=7)


@pytest.fixture(autouse=True)
def services(monkeypatch, redis):
    monkeypatch.setattr(worker, "r", redis)
    monkeypatch.setattr(worker, "save_to_db", Mock())


def message(**changes):
    data = {"id": str(uuid.uuid4()), "user_id": "ali", "amount": 100, "location": "Ankara",
            "timestamp": "2026-12-26T10:00:00Z"}
    return json.dumps(data | changes).encode()


def test_acknowledges_after_saving():
    channel = Mock()
    channel.basic_ack.side_effect = lambda **_: worker.save_to_db.assert_called_once()
    worker.callback(channel, METHOD, None, message())
    channel.basic_ack.assert_called_once_with(delivery_tag=7)
    channel.basic_publish.assert_not_called()


@pytest.mark.parametrize("body", [
    b"not json", b"[]", b"{}", message(amount=float("nan")), message(amount=-5), message(timestamp="dun"), message(id="1"),
])
def test_broken_message_goes_to_the_dead_queue(body):
    channel = Mock()
    worker.callback(channel, METHOD, None, body)
    assert channel.basic_publish.call_args.kwargs["routing_key"] == "transactions.dead"
    assert channel.basic_publish.call_args.kwargs["body"] == body
    channel.basic_ack.assert_called_once()
    worker.save_to_db.assert_not_called()


def test_database_outage_keeps_the_message_and_the_counters(redis):
    channel = Mock()
    worker.save_to_db.side_effect = psycopg2.OperationalError("down")
    with pytest.raises(psycopg2.OperationalError):
        worker.callback(channel, METHOD, None, message())
    channel.basic_ack.assert_not_called()
    channel.basic_publish.assert_not_called()
    assert redis.keys() == []
