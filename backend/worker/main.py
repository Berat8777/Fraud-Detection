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
RABBITMQ_PASSWORD = os.environ["RABBITMQ_PASSWORD"]

r = redis.Redis(host=REDIS_HOST, port=6379, db=0, decode_responses=True)

# CITIES sozluk yapisi yeni lokasyonlarla genisletildi
CITIES = {
    "Istanbul": (41.0082, 28.9784),
    "Ankara": (39.9334, 32.8597),
    "Izmir": (38.4192, 27.1287),
    "Antalya": (36.8969, 30.7133),
    "Bursa": (40.1824, 29.0669),
    "Kutahya": (39.4200, 29.9833),
    "Eskisehir": (39.7767, 30.5206),
    "Duzce": (40.8438, 31.1565),
    "Sakarya": (40.7731, 29.9945),
    "Kocaeli": (40.7654, 29.9408),
    "Bolu": (40.7392, 31.6111),
    "Bilecik": (40.1451, 29.9799)
}

# DB Baglanti Bilgisi
DB_PARAMS = {
    "dbname": "fraud_db",
    "user": "admin",
    "password": os.environ["POSTGRES_PASSWORD"],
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
    
    # Gelen sehir ismini standartlastirmak icin capitalize eklendi
    location = transaction['location'].capitalize()
    
    try:
        tx_time = datetime.fromisoformat(transaction['timestamp'].replace('Z', '+00:00')).timestamp()
    except:
        tx_time = time.time() # Eger format hataliysa 

    anomaly_count = 0
    reasons = []

    # 1. Hiz (Velocity) Kontrolu
    velocity_key = f"user:{user_id}:velocity"
    r.lpush(velocity_key, tx_time) 
    r.expire(velocity_key, 60) 
    
    recent_tx_count = r.llen(velocity_key)
    if recent_tx_count > 5:
        anomaly_count += 1
        reasons.append("Velocity: Son 1 dakikada 5'ten fazla islem.")

    # 2. Tutar (Amount) Kontrolu
    amount_key = f"user:{user_id}:amount_stats"
    stats = r.hgetall(amount_key)
    
    if stats:
        total_amount = float(stats.get('total', 0))
        count = int(stats.get('count', 0))
        avg_amount = total_amount / count if count > 0 else 0
        
        if avg_amount > 0 and amount > (avg_amount * 3):
            anomaly_count += 1
            reasons.append(f"Amount: Islem tutari ({amount}), ortalamanin ({avg_amount:.2f}) 3 katindan fazla.")
    
    r.hincrbyfloat(amount_key, 'total', amount)
    r.hincrby(amount_key, 'count', 1)
    r.expire(amount_key, 86400) # 24 saat (86400 saniye) tut

    # 3. Konum (Location) Kontrolu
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
            if required_speed > 800: # Ucak hizindan (800km/h) daha hizli hareket ediyorsa suphelidir!
                anomaly_count += 1
                reasons.append(f"Location: {last_city} ile {location} arasi imkansiz seyahat hizi ({required_speed:.0f} km/h).")

    r.hset(loc_key, mapping={'city': location, 'time': tx_time})

    # Final Karari
    is_fraud = anomaly_count >= 2
    return is_fraud, reasons

def callback(ch, method, properties, body):
    transaction = json.loads(body)
    print(f"\n[!] Yeni Islem: User: {transaction['user_id']} | Tutar: {transaction['amount']} | Konum: {transaction['location']}")
    
    is_fraud, reasons = check_fraud(transaction)
    
    if is_fraud:
        print(f"🚨 FRAUD TESPIT EDILDI! Nedenler: {reasons}")
    else:
        print("✅ Islem Temiz Onaylandi.")

    save_to_db(transaction, is_fraud, reasons)

    live_data = {
        "user_id": transaction['user_id'], "amount": transaction['amount'], 
        "location": transaction['location'], "is_fraud": is_fraud, "reasons": reasons
    }
    r.publish('live_transactions', json.dumps(live_data))
    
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
        print(f"DB Kayit Hatasi: {e}")
        
def start_worker():
    while True:
        try:
            credentials = pika.PlainCredentials('admin', RABBITMQ_PASSWORD)
            parameters = pika.ConnectionParameters(RABBITMQ_HOST, 5672, '/', credentials)
            connection = pika.BlockingConnection(parameters)
            channel = connection.channel()
            channel.queue_declare(queue='transactions', durable=True)
            
            channel.basic_qos(prefetch_count=1)
            channel.basic_consume(queue='transactions', on_message_callback=callback)
            
            print(" [*] Worker calisiyor. Kuyruk dinleniyor...")
            channel.start_consuming()
        except pika.exceptions.AMQPConnectionError:
            print("RabbitMQ bekleniyor... 5 saniye sonra tekrar denenecek.")
            time.sleep(5)

if __name__ == '__main__':
    start_worker()
