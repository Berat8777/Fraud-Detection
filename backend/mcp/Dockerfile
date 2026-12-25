FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt uvicorn starlette

COPY . .


ENV FASTMCP_HOST="0.0.0.0"
ENV FASTMCP_PORT="8001"

CMD ["python", "main.py"]
