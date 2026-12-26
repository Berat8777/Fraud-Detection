import uuid

import pytest
import rules

START = 1_800_000_000


def send(redis, amount=100, location="Ankara", at=0, user="ali"):
    tx = {"id": str(uuid.uuid4()), "user_id": user, "amount": amount, "location": location, "time": START + at}
    reasons = rules.evaluate(redis, tx)
    rules.remember(redis, tx, reasons)
    return [reason.split(":")[0] for reason in reasons]


def test_sixth_transaction_in_a_minute_is_too_many(redis):
    results = [send(redis, at=i * 10) for i in range(6)]
    assert results == [[], [], [], [], [], ["Velocity"]]


def test_window_slides(redis):
    assert all(send(redis, at=i * 50) == [] for i in range(20))


def test_repeated_message_is_counted_once(redis):
    tx = {"id": "same", "user_id": "ali", "amount": 100, "location": "Ankara", "time": START}
    for _ in range(10):
        reasons = rules.evaluate(redis, tx)
        rules.remember(redis, tx, reasons)
    assert reasons == []


def test_amount_is_compared_with_the_average(redis):
    assert send(redis, amount=100) == []
    assert send(redis, amount=300, at=100) == []
    assert send(redis, amount=601, at=200) == ["Amount"]


def test_fraud_does_not_raise_the_average(redis):
    send(redis, amount=100, location="Istanbul")
    assert send(redis, amount=100_000, location="Antalya", at=60) == ["Amount", "Location"]
    assert "Amount" in send(redis, amount=1000, location="Antalya", at=90_000 - 10_000)


@pytest.mark.parametrize("name", ["İstanbul", "istanbul", "ISTANBUL", "Istanbul", " İSTANBUL "])
def test_turkish_letters_in_city_names(redis, name):
    send(redis, location=name)
    assert send(redis, location="Antalya", at=60) == ["Location"]


def test_same_moment_in_two_cities(redis):
    send(redis, location="İzmir")
    assert send(redis, location="Ankara", at=0) == ["Location"]


def test_possible_trip_and_neighbouring_cities(redis):
    send(redis, location="İstanbul")
    assert send(redis, location="Ankara", at=3600) == []
    send(redis, location="Kocaeli", user="veli")
    assert send(redis, location="Sakarya", at=600, user="veli") == []


def test_unknown_city_does_not_hide_the_last_one(redis):
    send(redis, location="İstanbul")
    assert send(redis, location="Atlantis", at=30) == []
    assert send(redis, location="Antalya", at=60) == ["Location"]


def test_one_reason_is_not_fraud():
    assert not rules.is_fraud(["Amount"])
    assert rules.is_fraud(["Amount", "Location"])
