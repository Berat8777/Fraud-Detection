#!/bin/bash

# API anahtarını proje klasöründeki .env dosyasından oku
ENV_FILE="$(dirname "$0")/../.env"
API_KEY="${API_KEY:-$(sed -n 's/^API_KEY=//p' "$ENV_FILE" 2>/dev/null)}"
if [ -z "$API_KEY" ]; then
    echo "API_KEY bulunamadı. Önce .env dosyasını oluşturun."
    exit 1
fi

USER_ID=$1
AMOUNT=$2
LOCATION=$3
TIMESTAMP=$(date -u +"%Y-%m-%dT%H:%M:%SZ")

if [ -z "$USER_ID" ] || [ -z "$AMOUNT" ] || [ -z "$LOCATION" ]; then
    echo "Kullanım: ./manual-input.sh <user_id> <amount> <location>"
    exit 1
fi

curl -X 'POST' \
  'http://localhost:8000/api/transaction' \
  -H "X-API-Key: $API_KEY" \
  -H 'accept: application/json' \
  -H 'Content-Type: application/json' \
  -d "{
  \"user_id\": \"$USER_ID\",
  \"amount\": $AMOUNT,
  \"location\": \"$LOCATION\",
  \"timestamp\": \"$TIMESTAMP\"
}"
