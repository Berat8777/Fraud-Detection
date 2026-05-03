import pika
import redis
import json
import os
import time
from datetime import datetime
import math
import psycopg2

RABBITMQ_HOST = os.getenv("RABBITMQ_HOST", "localhost")
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")


r = redis.Redis(host=REDIS_HOST, port=6379, db=0, decode_responses=True)


CITIES = {
    "Istanbul": (41.0082, 28.9784),
    "Ankara": (39.9334, 32.8597),
    "Izmir": (38.4192, 27.1287),
    "Antalya": (36.8969, 30.7133),
    "Bursa": (40.1824, 29.0669)
}

# DB Bağlantı Bilgisi
DB_PARAMS = {
    "dbname": "fraud_db",
    "user": "admin",
    "password": "secretpassword",
    "host": "postgres"
}

def calculate_distance(lat1, lon1, lat2, lon2):
    
    R = 6371 
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat/2) * math.sin(dlat/2) + math.cos(math.radians(lat1)) \
        * math.cos(math.radians(lat2)) * math.sin(dlon/2) * math.sin(dlon/2)
    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))
    return R * c

def check_fraud(transaction):
    user_id = transaction['user_id']
    amount = float(transaction['amount'])
    location = transaction['location']
    
    
    try:
        tx_time = datetime.fromisoformat(transaction['timestamp'].replace('Z', '+00:00')).timestamp()
    except:
        tx_time = time.time() # Eğer format hatalıysa 

    anomaly_count = 0
    reasons = []

    
    velocity_key = f"user:{user_id}:velocity"
    r.lpush(velocity_key, tx_time) 
    r.expire(velocity_key, 60) 
    
    recent_tx_count = r.llen(velocity_key)
    if recent_tx_count > 5:
        anomaly_count += 1
        reasons.append("Velocity: Son 1 dakikada 5'ten fazla işlem.")

    
    
    amount_key = f"user:{user_id}:amount_stats"
    stats = r.hgetall(amount_key)
    
    if stats:
        total_amount = float(stats.get('total', 0))
        count = int(stats.get('count', 0))
        avg_amount = total_amount / count if count > 0 else 0
        
        if avg_amount > 0 and amount > (avg_amount * 3):
            anomaly_count += 1
            reasons.append(f"Amount: İşlem tutarı ({amount}), ortalamanın ({avg_amount:.2f}) 3 katından fazla.")
    
    
    r.hincrbyfloat(amount_key, 'total', amount)
    r.hincrby(amount_key, 'count', 1)
    r.expire(amount_key, 86400) # 24 saat (86400 saniye) tut

    
    loc_key = f"user:{user_id}:last_location"
    last_loc_data = r.hgetall(loc_key)
    
    if last_loc_data and location in CITIES and last_loc_data.get('city') in CITIES:
        last_city = last_loc_data['city']
        last_time = float(last_loc_data['time'])
        
        time_diff_hours = (tx_time - last_time) / 3600 # Saat cinsinden fark
        
        if time_diff_hours > 0 and location != last_city:
            lat1, lon1 = CITIES[last_city]
            lat2, lon2 = CITIES[location]
            distance = calculate_distance(lat1, lon1, lat2, lon2)
            
            
            required_speed = distance / time_diff_hours
            if required_speed > 800: # Uçak hızından (800km/h) daha hızlı hareket ediyorsa şüphelidir!
                anomaly_count += 1
                reasons.append(f"Location: {last_city} ile {location} arası imkansız seyahat hızı ({required_speed:.0f} km/h).")

    
    r.hset(loc_key, mapping={'city': location, 'time': tx_time})

    
    is_fraud = anomaly_count >= 2
    return is_fraud, reasons

def callback(ch, method, properties, body):
    transaction = json.loads(body)
    print(f"\n[!] Yeni İşlem: User: {transaction['user_id']} | Tutar: {transaction['amount']} | Konum: {transaction['location']}")
    
    is_fraud, reasons = check_fraud(transaction)
    
    if is_fraud:
        print(f"🚨 FRAUD TESPİT EDİLDİ! Nedenler: {reasons}")
    else:
        print("✅ İşlem Temiz Onaylandı.")

    
    save_to_db(transaction, is_fraud, reasons)

    
    live_data = {
        "user_id": transaction['user_id'], "amount": transaction['amount'], 
        "location": transaction['location'], "is_fraud": is_fraud, "reasons": reasons
    }
    r.publish('live_transactions', json.dumps(live_data))
    # -----------------------------------------------

    
    ch.basic_ack(delivery_tag=method.delivery_tag)

def save_to_db(transaction, is_fraud, reasons):
    try:
        conn = psycopg2.connect(**DB_PARAMS)
        cur = conn.cursor()
        
        
        cur.execute("""
            CREATE TABLE IF NOT EXISTS transactions (
                id SERIAL PRIMARY KEY,
                user_id VARCHAR(50),
                amount FLOAT,
                location VARCHAR(100),
                timestamp TIMESTAMP,
                is_fraud BOOLEAN,
                reasons TEXT
            )
        """)
        
        cur.execute("""
            INSERT INTO transactions (user_id, amount, location, timestamp, is_fraud, reasons)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, (
            transaction['user_id'], 
            transaction['amount'], 
            transaction['location'], 
            transaction['timestamp'], 
            is_fraud, 
            ", ".join(reasons)
        ))
        
        conn.commit()
        cur.close()
        conn.close()
    except Exception as e:
        print(f"DB Kayıt Hatası: {e}")
        
def start_worker():
    
    while True:
        try:
            credentials = pika.PlainCredentials('admin', 'secretpassword')
            parameters = pika.ConnectionParameters(RABBITMQ_HOST, 5672, '/', credentials)
            connection = pika.BlockingConnection(parameters)
            channel = connection.channel()
            channel.queue_declare(queue='transactions', durable=True)
            
            
            channel.basic_qos(prefetch_count=1)
            channel.basic_consume(queue='transactions', on_message_callback=callback)
            
            print(" [*] Worker çalışıyor. Kuyruk dinleniyor...")
            channel.start_consuming()
        except pika.exceptions.AMQPConnectionError:
            print("RabbitMQ bekleniyor... 5 saniye sonra tekrar denenecek.")
            time.sleep(5)


if __name__ == '__main__':
    start_worker()
