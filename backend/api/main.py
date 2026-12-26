import json
import logging
import os
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Annotated

import pika
import pika.exceptions
import psycopg2
import redis.asyncio as aioredis
from fastapi import Depends, FastAPI, HTTPException, Path, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field, StringConstraints, field_validator

log = logging.getLogger("uvicorn.error")

API_KEY = os.environ["API_KEY"]
POSTGRES_PASSWORD = os.environ["POSTGRES_PASSWORD"]
RABBITMQ_PASSWORD = os.environ["RABBITMQ_PASSWORD"]
REDIS_PASSWORD = os.environ["REDIS_PASSWORD"]

DB_PARAMS = {
    "dbname": "fraud_db",
    "user": "admin",
    "password": POSTGRES_PASSWORD,
    "host": os.getenv("DB_HOST", "postgres"),
    "port": os.getenv("DB_PORT", "5432"),
    "connect_timeout": 5,
}
RABBITMQ_PARAMS = pika.ConnectionParameters(
    host=os.getenv("RABBITMQ_HOST", "rabbitmq"),
    credentials=pika.PlainCredentials("admin", RABBITMQ_PASSWORD),
    blocked_connection_timeout=5,
    socket_timeout=5,
)
REDIS_HOST = os.getenv("REDIS_HOST", "redis")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))

HISTORY_LIMIT = 100

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


def require_api_key(key: Annotated[str | None, Depends(api_key_header)]):
    if key is None or not secrets.compare_digest(key.encode(), API_KEY.encode()):
        raise HTTPException(status_code=401, detail="Geçersiz API anahtarı.")


app = FastAPI(title="Fraud Detection API")
protected = [Depends(require_api_key)]

# Kontrol karakterleri (NUL dahil) kabul edilmez: PostgreSQL bunları saklayamaz.
UserId = Annotated[str, StringConstraints(min_length=1, max_length=50, pattern=r"^[^\x00-\x1f\x7f]+$")]
Location = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100, pattern=r"^[^\x00-\x1f\x7f]+$")
]


class Transaction(BaseModel):
    user_id: UserId
    amount: Annotated[float, Field(gt=0, le=1_000_000_000, allow_inf_nan=False)]
    location: Location
    timestamp: datetime

    @field_validator("timestamp")
    @classmethod
    def check_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        if value > datetime.now(timezone.utc) + timedelta(minutes=5):
            raise ValueError("İşlem zamanı gelecekte olamaz.")
        return value


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    # Gelen değer yanıta yazılmaz: NaN gibi değerler JSON'a çevrilemez ve 500 hatasına yol açar.
    errors = [{"field": ".".join(map(str, e["loc"][1:])), "message": e["msg"]} for e in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": errors})


@app.exception_handler(psycopg2.Error)
async def database_error(request: Request, exc: psycopg2.Error):
    log.error("Veritabanı hatası: %s", exc)
    return JSONResponse(status_code=503, content={"detail": "Veritabanına şu an ulaşılamıyor."})


def publish(message: str):
    connection = pika.BlockingConnection(RABBITMQ_PARAMS)
    try:
        channel = connection.channel()
        channel.queue_declare(queue="transactions", durable=True)
        # RabbitMQ mesajı aldığını onaylamazsa basic_publish hata verir.
        channel.confirm_delivery()
        channel.basic_publish(
            exchange="",
            routing_key="transactions",
            body=message,
            properties=pika.BasicProperties(delivery_mode=2),
            mandatory=True,
        )
    finally:
        if connection.is_open:
            connection.close()


def query(sql: str, params: tuple = ()):
    connection = psycopg2.connect(**DB_PARAMS)
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            return cursor.fetchall()
    finally:
        connection.close()


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/api/transaction", status_code=202, dependencies=protected)
def process_transaction(transaction: Transaction):
    # Worker aynı mesajı ikinci kez alırsa bu kimlik sayesinde işlemi iki kez saymaz.
    transaction_id = str(uuid.uuid4())
    message = transaction.model_dump(mode="json") | {"id": transaction_id}
    try:
        publish(json.dumps(message))
    except (pika.exceptions.AMQPError, OSError) as exc:
        log.error("Kuyruk hatası: %r", exc)
        raise HTTPException(status_code=503, detail="Kuyruk sistemine şu an ulaşılamıyor.")
    return {"status": "success", "id": transaction_id, "message": "Kuyruğa alındı."}


async def event_stream():
    client = aioredis.Redis(host=REDIS_HOST, port=REDIS_PORT, password=REDIS_PASSWORD, decode_responses=True)
    pubsub = client.pubsub()
    try:
        await pubsub.subscribe("live_transactions")
        while True:
            message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=15)
            yield f"data: {message['data']}\n\n" if message else ": ping\n\n"
    except aioredis.RedisError as exc:
        # Akış kapanır, tarayıcı kendiliğinden yeniden bağlanır.
        log.error("Canlı akış hatası: %s", exc)
    finally:
        await pubsub.aclose()
        await client.aclose()


@app.get("/api/stream", dependencies=protected)
async def stream():
    """Panele canlı işlemleri gönderen SSE kanalı"""
    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.get("/api/stats", dependencies=protected)
def get_stats():
    counts = dict(query("SELECT is_fraud, COUNT(*) FROM transactions GROUP BY is_fraud"))
    return {"approved": counts.get(False, 0), "fraud": counts.get(True, 0)}


@app.get("/api/user/{user_id}", dependencies=protected)
def get_user_history(user_id: Annotated[UserId, Path()]):
    """Kullanıcının en yeni işlemleri, en fazla 100 kayıt"""
    rows = query(
        "SELECT amount, location, timestamp, is_fraud, reasons FROM transactions"
        " WHERE user_id = %s ORDER BY timestamp DESC LIMIT %s",
        (user_id, HISTORY_LIMIT),
    )
    history = [
        {
            "amount": float(amount),
            "location": location,
            "timestamp": timestamp.isoformat(),
            "is_fraud": is_fraud,
            "reasons": reasons,
        }
        for amount, location, timestamp, is_fraud, reasons in rows
    ]
    return {"user_id": user_id, "history": history}
