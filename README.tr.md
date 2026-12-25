# Gerçek Zamanlı E-Ticaret Anomali (Fraud) Tespit Sistemi

🇬🇧 [Read in English](README.md)

Bu proje, e-ticaret platformlarında gerçekleşen finansal işlemleri gerçek zamanlı olarak analiz eden, anomali (fraud) tespiti yapan ve sonuçları canlı bir dashboard üzerinden sunan bir mikroservis mimarisidir. Kartaca staj programı vaka çalışması kapsamında geliştirilmiştir.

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

## 🛠️ Kurulum ve Çalıştırma

Sistemi ayağa kaldırmak için bilgisayarınızda Docker ve Docker Compose kurulu olmalıdır.

```bash
# Projeyi klonlayın
git clone https://github.com/Berat8777/Fraud-Detection.git
cd Fraud-Detection

# .env dosyasını oluşturun ve içine kendi şifrelerinizi yazın
cp .env.example .env

# Tüm servisleri tek komutla başlatın
docker-compose up -d --build
```

## 🧪 Servis Erişim Noktaları

* **Frontend Dashboard:** `http://localhost:5173`
* **API Swagger UI:** `http://localhost:8000/docs`
* **MCP Server (SSE):** `http://localhost:8001`

## 📊 Test Scriptleri

Sistemin gerçek zamanlı yeteneklerini test etmek için `scripts` klasöründeki scriptleri kullanabilirsiniz:

```bash
# Tekil manuel işlem göndermek için:
./scripts/manual-input.sh user_1 500 Istanbul

# Kesintisiz, rastgele veri akışı simülasyonu için:
./scripts/auto-test.sh
```
