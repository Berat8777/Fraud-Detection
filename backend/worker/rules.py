"""Fraud kuralları. Bir işlem, üç kuraldan en az ikisine takılırsa fraud sayılır."""

import math
import unicodedata

VELOCITY_WINDOW = 60  # saniye
VELOCITY_LIMIT = 5
AMOUNT_FACTOR = 3
MAX_SPEED = 800  # km/h, yolcu uçağı hızı
DAY = 86400

CITIES = {
    "istanbul": ("İstanbul", 41.0082, 28.9784),
    "ankara": ("Ankara", 39.9334, 32.8597),
    "izmir": ("İzmir", 38.4192, 27.1287),
    "antalya": ("Antalya", 36.8969, 30.7133),
    "bursa": ("Bursa", 40.1824, 29.0669),
    "kutahya": ("Kütahya", 39.4200, 29.9833),
    "eskisehir": ("Eskişehir", 39.7767, 30.5206),
    "duzce": ("Düzce", 40.8438, 31.1565),
    "sakarya": ("Sakarya", 40.7569, 30.3781),
    "kocaeli": ("Kocaeli", 40.7654, 29.9408),
    "bolu": ("Bolu", 40.7392, 31.6111),
    "bilecik": ("Bilecik", 40.1451, 29.9799),
}


def city_key(name: str) -> str:
    """'İstanbul', 'ISTANBUL' ve 'istanbul' aynı anahtarı verir."""
    text = name.strip().replace("İ", "i").replace("ı", "i").casefold()
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c))


def calculate_distance(lat1, lon1, lat2, lon2):
    """İki nokta arasındaki kuş uçuşu mesafe (km)"""
    dlat = math.radians(lat2 - lat1)
    dlon = math.radians(lon2 - lon1)
    a = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    return 6371 * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _keys(user_id):
    return f"user:{user_id}:velocity", f"user:{user_id}:amount_stats", f"user:{user_id}:last_location"


def evaluate(r, tx) -> list[str]:
    """Kurallara takılan noktaları döndürür. Redis'e bir şey yazmaz, bu yüzden güvenle tekrarlanabilir."""
    velocity_key, amount_key, location_key = _keys(tx["user_id"])
    reasons = []

    # 1. Hız: bu işlem dahil son 60 saniyedeki işlemler
    recent = r.zrangebyscore(velocity_key, f"({tx['time'] - VELOCITY_WINDOW}", tx["time"])
    if len(set(recent) | {tx["id"]}) > VELOCITY_LIMIT:
        reasons.append("Velocity: Son 1 dakikada 5'ten fazla işlem.")

    # 2. Tutar: önceki işlemlerin ortalamasıyla karşılaştırılır
    stats = r.hgetall(amount_key)
    count = int(stats.get("count", 0))
    if count > 0:
        average = float(stats["total"]) / count
        if tx["amount"] > average * AMOUNT_FACTOR:
            reasons.append(f"Amount: İşlem tutarı ({tx['amount']:.2f}), ortalamanın ({average:.2f}) 3 katından fazla.")

    # 3. Konum: iki şehir arasındaki yol bu sürede gidilebilir mi?
    last = r.hgetall(location_key)
    current_city = CITIES.get(city_key(tx["location"]))
    last_city = CITIES.get(last.get("city"))
    if current_city and last_city and current_city != last_city:
        distance = calculate_distance(*last_city[1:], *current_city[1:])
        hours = abs(tx["time"] - float(last["time"])) / 3600
        if distance > hours * MAX_SPEED:
            speed = f"{distance / hours:.0f} km/h" if hours > 0 else "aynı anda"
            reasons.append(f"Location: {last_city[0]} ile {current_city[0]} arası imkansız seyahat hızı ({speed}).")

    return reasons


def is_fraud(reasons) -> bool:
    return len(reasons) >= 2


def remember(r, tx, reasons):
    """İşlemi sonraki kontroller için kaydeder."""
    velocity_key, amount_key, location_key = _keys(tx["user_id"])
    pipe = r.pipeline()

    pipe.zadd(velocity_key, {tx["id"]: tx["time"]})
    pipe.zremrangebyscore(velocity_key, "-inf", tx["time"] - DAY)
    pipe.expire(velocity_key, DAY)

    # Fraud tutarları ortalamayı yükseltip sonraki fraud işlemlerini gizlemesin.
    if not is_fraud(reasons):
        pipe.hincrbyfloat(amount_key, "total", tx["amount"])
        pipe.hincrby(amount_key, "count", 1)
        pipe.expire(amount_key, DAY)

    # Bilinmeyen bir şehir veya geç gelen eski bir işlem son konumu silmesin.
    city = city_key(tx["location"])
    last_time = r.hget(location_key, "time")
    if city in CITIES and (last_time is None or tx["time"] >= float(last_time)):
        pipe.hset(location_key, mapping={"city": city, "time": tx["time"]})
    pipe.execute()
