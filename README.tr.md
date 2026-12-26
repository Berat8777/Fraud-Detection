# Gerçek Zamanlı E-Ticaret Anomali (Fraud) Tespit Sistemi

🇬🇧 [Read in English](README.md)

[![CI](https://github.com/Berat8777/Fraud-Detection/actions/workflows/ci.yml/badge.svg)](https://github.com/Berat8777/Fraud-Detection/actions/workflows/ci.yml)

Bu proje, e-ticaret platformlarında gerçekleşen finansal işlemleri gerçek zamanlı olarak analiz eden, anomali (fraud) tespiti yapan ve sonuçları canlı bir dashboard üzerinden sunan bir mikroservis mimarisidir. Kartaca staj programı vaka çalışması kapsamında geliştirilmiştir.

<img width="800" alt="Canlı işlem grafiği, işlem listesi ve fraud uyarılarını gösteren panel" src="docs/dashboard.png" />

## 🚀 Kullanılan Teknolojiler

* **Backend:** Python, FastAPI
* **Message Broker:** RabbitMQ
* **Cache & Pub/Sub:** Redis
* **Database:** PostgreSQL
* **Frontend:** React, Vite, Tailwind CSS v4, Recharts
* **Yapay Zeka Entegrasyonu:** Model Context Protocol (MCP) Server
* **DevOps:** Docker & Docker Compose

## ⚙️ Sistem Mimarisi

1.  **API Servisi:** Dışarıdan gelen işlemleri karşılar ve RabbitMQ kuyruğuna iletir.
2.  **Worker Servisi:** Kuyruktaki işlemleri tüketir, Redis üzerinde hız (velocity), tutar (amount) ve konum (location) kurallarını işletir. Sonucu PostgreSQL'e kaydeder ve Redis Pub/Sub üzerinden yayınlar.
3.  **Frontend (React):** API üzerinden SSE (Server-Sent Events) ile canlı verileri dinler ve anlık olarak arayüzde (grafikler ve uyarı panelleri) render eder.
4.  **MCP Server:** Claude vb. yapay zeka ajanlarının sistemdeki fraud verilerini sorgulayabilmesi için standardize edilmiş uç noktalar sunar.

## 🔎 Fraud Kuralları

Bir işlem, şu üç kuraldan **en az ikisine** takılırsa fraud sayılır:

| Kural | Ne zaman takılır |
|---|---|
| Hız (velocity) | Kullanıcının 60 saniye içinde 5'ten fazla işlemi varsa |
| Tutar (amount) | Tutar, kullanıcının o ana kadarki ortalamasının 3 katından fazlaysa |
| Konum (location) | Son şehirden bu şehre gelmek için 800 km/h'den hızlı gitmek gerekiyorsa |

Konum kuralı 12 şehri tanır (`backend/worker/rules.py`), `İstanbul` ve `Istanbul` yazımlarının ikisini de kabul eder. Diğer yerler kaydedilir ama kontrol edilmez.

Veritabanı veya Redis kapalıysa işlemler kuyrukta bekler, geri geldiğinde işlenir. Okunamayan bir mesaj worker'ı durdurmaz, `transactions.dead` kuyruğuna alınır.

## 🛠️ Kurulum ve Çalıştırma

Docker ve Docker Compose gerekir.

```bash
git clone https://github.com/Berat8777/Fraud-Detection.git
cd Fraud-Detection

# Her satırında rastgele bir değer olan .env dosyasını oluşturun
while IFS= read -r line; do
  [[ $line == *= ]] && line+=$(openssl rand -hex 24)
  echo "$line"
done < .env.example > .env

docker compose up -d --build
```

İsterseniz `.env.example` dosyasını `.env` adıyla kopyalayıp elle de doldurabilirsiniz.

## 🧪 Servis Erişim Noktaları

| Servis | Adres | Erişim |
|---|---|---|
| Panel | `http://localhost:5173` | Yalnızca okuma |
| API ve Swagger UI | `http://localhost:8000/docs` | `X-API-Key` başlığında `API_KEY` |
| MCP Server | `http://localhost:8001/mcp` | `Authorization: Bearer` başlığında `MCP_TOKEN` |
| RabbitMQ paneli | `http://localhost:15672` | `admin` ve `RABBITMQ_PASSWORD` |

Hepsi yalnızca kendi bilgisayarınızdan bağlantı kabul eder. Panelin kendi girişi yoktur; başkalarının erişimine açmadan önce önüne bir giriş ekranı koyun.

Bir MCP istemcisini sunucuya bağlamak için istemcinin ayarlarına şunu ekleyin:

```json
{
  "mcpServers": {
    "fraud": {
      "type": "http",
      "url": "http://localhost:8001/mcp",
      "headers": { "Authorization": "Bearer <MCP_TOKEN>" }
    }
  }
}
```

## 📊 Örnek Veri

İki script de API anahtarını `.env` dosyasından okur:

```bash
# Tek işlem
./scripts/manual-input.sh user_1 500 Istanbul

# 60 saniye boyunca rastgele işlemler, yaklaşık %10'u şüpheli
./scripts/auto-test.sh --duration=60 --rate=1 --anomaly-chance=10
```

## ✅ Testler

```bash
pip install -r tests/requirements.txt
python -m pytest tests
```
