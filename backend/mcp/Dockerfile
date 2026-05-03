FROM python:3.10-slim

WORKDIR /app

COPY requirements.txt .

RUN pip install --no-cache-dir -r requirements.txt uvicorn starlette

COPY . .


ENV HOST="0.0.0.0"
ENV PORT="8001"

CMD ["python", "main.py"]
