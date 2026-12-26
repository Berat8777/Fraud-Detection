# Real-Time E-Commerce Fraud Detection System

🇹🇷 [Türkçe oku](README.tr.md)

[![CI](https://github.com/Berat8777/Fraud-Detection/actions/workflows/ci.yml/badge.svg)](https://github.com/Berat8777/Fraud-Detection/actions/workflows/ci.yml)

This project is a microservice-based architecture designed to analyze financial transactions on e-commerce platforms in real-time, detect anomalies (fraud), and present the results on a live dashboard. It was developed as part of the Kartaca internship program case study.

<img width="800" alt="Live dashboard with a transaction chart, the transaction list and fraud alerts" src="docs/dashboard.png" />

## 🚀 Technologies Used

* **Backend:** Python, FastAPI
* **Message Broker:** RabbitMQ
* **Cache & Pub/Sub:** Redis
* **Database:** PostgreSQL
* **Frontend:** React, Vite, Tailwind CSS v4, Recharts
* **AI Integration:** Model Context Protocol (MCP) Server
* **DevOps:** Docker & Docker Compose

## ⚙️ System Architecture

1.  **API Service:** Receives incoming transactions and forwards them to the RabbitMQ queue.
2.  **Worker Service:** Consumes transactions from the queue, applies velocity, amount, and location rules using Redis. Saves the results to PostgreSQL and broadcasts them via Redis Pub/Sub.
3.  **Frontend (React):** Listens to live data from the API via SSE (Server-Sent Events) and renders it instantly on the dashboard (charts and alert panels).
4.  **MCP Server:** Provides standardized endpoints for AI agents (e.g., Claude) to query and analyze fraud data within the system.

## 🔎 Fraud Rules

A transaction is marked as fraud when **at least two** of these three rules match:

| Rule | Matches when |
|---|---|
| Velocity | The user has more than 5 transactions within 60 seconds |
| Amount | The amount is more than 3 times the user's average so far |
| Location | Getting from the last city to this one would need more than 800 km/h |

The location rule knows 12 Turkish cities (see `backend/worker/rules.py`) and accepts both `İstanbul` and `Istanbul`. Other places are stored but not checked.

If the database or Redis is down, transactions wait in the queue and are processed when it is back. A message that cannot be read goes to the `transactions.dead` queue instead of stopping the worker.

## 🛠️ Setup and Execution

You need Docker with Docker Compose.

```bash
git clone https://github.com/Berat8777/Fraud-Detection.git
cd Fraud-Detection

# Create .env with a random value on every line
while IFS= read -r line; do
  [[ $line == *= ]] && line+=$(openssl rand -hex 24)
  echo "$line"
done < .env.example > .env

docker compose up -d --build
```

You can also copy `.env.example` to `.env` and fill it in by hand.

## 🧪 Service Endpoints

| Service | Address | Access |
|---|---|---|
| Dashboard | `http://localhost:5173` | Read only |
| API and Swagger UI | `http://localhost:8000/docs` | `X-API-Key` header with `API_KEY` |
| MCP server | `http://localhost:8001/mcp` | `Authorization: Bearer` header with `MCP_TOKEN` |
| RabbitMQ panel | `http://localhost:15672` | `admin` and `RABBITMQ_PASSWORD` |

All of them only accept connections from your own machine. The dashboard has no login of its own, so put one in front of it before you let anyone else reach it.

To connect an MCP client to the server, add this to its configuration:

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

## 📊 Sample Data

Both scripts read the API key from `.env`:

```bash
# One transaction
./scripts/manual-input.sh user_1 500 Istanbul

# Random traffic for 60 seconds, about 10% of it suspicious
./scripts/auto-test.sh --duration=60 --rate=1 --anomaly-chance=10
```

## ✅ Tests

```bash
pip install -r tests/requirements.txt
python -m pytest tests
```
