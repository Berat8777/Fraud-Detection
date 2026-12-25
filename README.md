# Real-Time E-Commerce Fraud Detection System

🇹🇷 [Türkçe oku](README.tr.md)

This project is a microservice-based architecture designed to analyze financial transactions on e-commerce platforms in real-time, detect anomalies (fraud), and present the results on a live dashboard. It was developed as part of the Kartaca internship program case study.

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

## 🛠️ Setup and Execution

To run the system, you must have Docker and Docker Compose installed on your machine.

```bash
# Clone the repository
git clone https://github.com/Berat8777/Fraud-Detection.git
cd Fraud-Detection

# Create your .env file and set your own passwords in it
cp .env.example .env

# Start all services with a single command
docker-compose up -d --build
```

## 🧪 Service Endpoints

* **Frontend Dashboard:** `http://localhost:5173`
* **API Swagger UI:** `http://localhost:8000/docs`
* **MCP Server (SSE):** `http://localhost:8001`

## 📊 Test Scripts

To test the real-time capabilities of the system, you can use the scripts in the `scripts` folder:

```bash
# To send a single manual transaction:
./scripts/manual-input.sh user_1 500 Istanbul

# For a continuous, random data flow simulation:
./scripts/auto-test.sh
```
