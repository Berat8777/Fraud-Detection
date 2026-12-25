from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import pika
import redis.asyncio as aioredis 
import psycopg2
import json
import os
import asyncio

app = FastAPI(title="Fraud Detection API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"], 
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

RABBITMQ_HOST = os.getenv("RABBITMQ_HOST", "rabbitmq")
REDIS_HOST = os.getenv("REDIS_HOST", "redis")
DB_HOST = os.getenv("DB_HOST", "postgres")

POSTGRES_PASSWORD = os.environ["POSTGRES_PASSWORD"]
RABBITMQ_PASSWORD = os.environ["RABBITMQ_PASSWORD"]

DB_PARAMS = {"dbname": "fraud_db", "user": "admin", "password": POSTGRES_PASSWORD, "host": DB_HOST}

class Transaction(BaseModel):
    user_id: str
    amount: float
    location: str
    timestamp: str

def get_rabbitmq_channel():
    try:
        credentials = pika.PlainCredentials('admin', RABBITMQ_PASSWORD)
        parameters = pika.ConnectionParameters(RABBITMQ_HOST, 5672, '/', credentials)
        connection = pika.BlockingConnection(parameters)
        channel = connection.channel()
        channel.queue_declare(queue='transactions', durable=True)
        return connection, channel
    except:
        return None, None

def get_db_connection():
    return psycopg2.connect(**DB_PARAMS)

@app.post("/api/transaction")
async def process_transaction(transaction: Transaction):
    connection, channel = get_rabbitmq_channel()
    if not channel:
        raise HTTPException(status_code=500, detail="Kuyruk sistemine bağlanılamadı.")
    try:
        message = transaction.model_dump_json()
        channel.basic_publish(
            exchange='',
            routing_key='transactions',
            body=message,
            properties=pika.BasicProperties(delivery_mode=2)
        )
        connection.close()
        return {"status": "success", "message": "Kuyruğa alındı."}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


async def event_stream(request: Request):
    
    async_redis = aioredis.from_url(f"redis://{REDIS_HOST}:6379", decode_responses=True)
    pubsub = async_redis.pubsub()
    await pubsub.subscribe('live_transactions')
    
    try:
        while True:
            
            if await request.is_disconnected():
                break
            
            
            message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=1.0)
            
            if message:
                yield f"data: {message['data']}\n\n"
            else:
                
                yield ": ping\n\n"
    except Exception as e:
        print(f"Stream Hatası: {e}")
    finally:
        await pubsub.unsubscribe('live_transactions')
        await async_redis.close()

@app.get("/api/stream")
async def stream(request: Request):
    """React arayüzüne anlık verileri fırlatan SSE kanalı"""
    return StreamingResponse(event_stream(request), media_type="text/event-stream")

# -----------------------------------------

@app.get("/api/stats")
def get_stats():
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT is_fraud, COUNT(*) FROM transactions GROUP BY is_fraud")
        rows = cur.fetchall()
        conn.close()
        
        stats = {"approved": 0, "fraud": 0}
        for r in rows:
            if r[0]: stats["fraud"] = r[1]
            else: stats["approved"] = r[1]
        return stats
    except:
        return {"approved": 0, "fraud": 0}

@app.get("/api/user/{user_id}")
def get_user_history(user_id: str):
    try:
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("SELECT amount, location, timestamp, is_fraud, reasons FROM transactions WHERE user_id = %s ORDER BY timestamp DESC", (user_id,))
        rows = cur.fetchall()
        conn.close()
        
        history = []
        for r in rows:
            history.append({
                "amount": r[0], "location": r[1], "timestamp": r[2].isoformat() if r[2] else None, 
                "is_fraud": r[3], "reasons": r[4]
            })
        return {"user_id": user_id, "history": history}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
