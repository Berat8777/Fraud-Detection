FROM python:3.13-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY *.py .

RUN useradd --no-create-home app
USER app

EXPOSE 8001
CMD ["python", "main.py"]
