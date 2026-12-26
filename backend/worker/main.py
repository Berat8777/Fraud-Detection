import json
import logging
import math
import os
import time
import uuid
from datetime import datetime, timezone

import pika
import pika.exceptions
import psycopg2
import redis

import rules

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logging.getLogger("pika").setLevel(logging.WARNING)
log = logging.getLogger("worker")

QUEUE = "transactions"
DEAD_QUEUE = "transactions.dead"
RETRY_SECONDS = 5

RABBITMQ_PARAMS = pika.ConnectionParameters(
    host=os.getenv("RABBITMQ_HOST", "rabbitmq"),
    credentials=pika.PlainCredentials("admin", os.environ["RABBITMQ_PASSWORD"]),
)
DB_PARAMS = {
    "dbname": "fraud_db",
    "user": "admin",
    "password": os.environ["POSTGRES_PASSWORD"],
    "host": os.getenv("DB_HOST", "postgres"),
    "port": os.getenv("DB_PORT", "5432"),
    "connect_timeout": 5,
}

r = redis.Redis(
    host=os.getenv("REDIS_HOST", "redis"),
    port=int(os.getenv("REDIS_PORT", "6379")),
    password=os.environ["REDIS_PASSWORD"],
    decode_responses=True,
)

# Bunlar geçicidir: mesaj onaylanmaz, bağlantı yeniden kurulunca tekrar işlenir.
TEMPORARY_ERRORS = (psycopg2.OperationalError, psycopg2.InterfaceError, redis.ConnectionError, redis.TimeoutError)


def parse(body: bytes) -> dict:
    """Mesajı okur. Bozuk mesajda ValueError, KeyError veya TypeError verir."""
    data = json.loads(body)
    amount = float(data["amount"])
    if not math.isfinite(amount) or amount <= 0:
        raise ValueError(f"geçersiz tutar: {amount}")
    moment = datetime.fromisoformat(data["timestamp"])
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return {
        "id": str(uuid.UUID(data["id"])),
        "user_id": str(data["user_id"]),
        "amount": amount,
        "location": str(data["location"]),
        "timestamp": moment,
        "time": moment.timestamp(),
    }


def save_to_db(tx, is_fraud, reasons):
    connection = psycopg2.connect(**DB_PARAMS)
    try:
        with connection, connection.cursor() as cursor:
            cursor.execute(
                "INSERT INTO transactions (id, user_id, amount, location, timestamp, is_fraud, reasons)"
                " VALUES (%s, %s, %s, %s, %s, %s, %s) ON CONFLICT (id) DO NOTHING",
                (tx["id"], tx["user_id"], tx["amount"], tx["location"], tx["timestamp"], is_fraud, " ".join(reasons)),
            )
    finally:
        connection.close()


def process(tx):
    reasons = rules.evaluate(r, tx)
    fraud = rules.is_fraud(reasons)
    # Önce veritabanı: yazılamazsa Redis'teki sayaçlar değişmez ve mesaj baştan işlenir.
    save_to_db(tx, fraud, reasons)
    rules.remember(r, tx, reasons)
    live = {key: tx[key] for key in ("user_id", "amount", "location")}
    r.publish("live_transactions", json.dumps(live | {"is_fraud": fraud, "reasons": reasons}))
    log.info("%s %s: %s", "FRAUD" if fraud else "temiz", tx["id"], reasons)


def callback(channel, method, properties, body):
    try:
        process(parse(body))
    except TEMPORARY_ERRORS:
        raise
    except Exception:
        # Bu mesaj hiçbir zaman işlenemez. Kuyruğu tıkamasın diye ayrı kuyruğa alınır.
        log.exception("Mesaj işlenemedi, %s kuyruğuna alındı", DEAD_QUEUE)
        channel.basic_publish(
            exchange="", routing_key=DEAD_QUEUE, body=body, properties=pika.BasicProperties(delivery_mode=2)
        )
    # Yalnızca kayıt tamamlandıktan sonra onaylanır.
    channel.basic_ack(delivery_tag=method.delivery_tag)


def consume():
    connection = pika.BlockingConnection(RABBITMQ_PARAMS)
    try:
        channel = connection.channel()
        channel.queue_declare(queue=QUEUE, durable=True)
        channel.queue_declare(queue=DEAD_QUEUE, durable=True)
        channel.confirm_delivery()
        channel.basic_qos(prefetch_count=1)
        channel.basic_consume(queue=QUEUE, on_message_callback=callback)
        log.info("Worker çalışıyor, kuyruk dinleniyor")
        channel.start_consuming()
    finally:
        # Bağlantı kapanınca onaylanmamış mesaj kuyruğa geri döner.
        if connection.is_open:
            connection.close()


def main():
    while True:
        try:
            consume()
        except (*TEMPORARY_ERRORS, pika.exceptions.AMQPError, OSError) as exc:
            log.warning("Bağlantı sorunu (%r), %s saniye sonra tekrar denenecek", exc, RETRY_SECONDS)
            time.sleep(RETRY_SECONDS)


if __name__ == "__main__":
    main()
