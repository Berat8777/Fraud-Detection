#!/bin/bash

# API anahtarını proje klasöründeki .env dosyasından oku
ENV_FILE="$(dirname "$0")/../.env"
API_KEY="${API_KEY:-$(sed -n 's/^API_KEY=//p' "$ENV_FILE" 2>/dev/null)}"
if [ -z "$API_KEY" ]; then
    echo "API_KEY bulunamadı. Önce .env dosyasını oluşturun."
    exit 1
fi

DURATION=60
RATE=1
ANOMALY_CHANCE=10

for i in "$@"; do
  case $i in
    --duration=*)
      DURATION="${i#*=}"
      shift
      ;;
    --rate=*)
      RATE="${i#*=}"
      shift
      ;;
    --anomaly-chance=*)
      ANOMALY_CHANCE="${i#*=}"
      shift
      ;;
    *)
      ;;
  esac
done

echo "🚀 Otomatik Veri Simülatörü Başlıyor..."
echo "Süre: $DURATION saniye | Hız: Saniyede $RATE istek | Anomali İhtimali: %$ANOMALY_CHANCE"
echo "---------------------------------------------------------"

CITIES=("Istanbul" "Ankara" "Izmir" "Antalya" "Bursa")
USERS=("ali_berat" "ahmet_y" "ayse_k" "hacker_99" "mehmet_b")

END_TIME=$((SECONDS + DURATION))

while [ $SECONDS -lt $END_TIME ]; do
  for (( i=1; i<=RATE; i++ )); do
    # Normal işlemler kullanıcının kendi şehrinden gelir
    INDEX=$(( RANDOM % ${#USERS[@]} ))
    USER=${USERS[$INDEX]}
    CITY=${CITIES[$INDEX]}
    TIMESTAMP=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
    
    ROLL=$(( RANDOM % 100 ))
    if [ $ROLL -lt $ANOMALY_CHANCE ]; then
        AMOUNT=$(( ( RANDOM % 10000 ) + 5000 ))
        USER="hacker_99"
        CITY=${CITIES[$RANDOM % ${#CITIES[@]}]}
    else
        AMOUNT=$(( ( RANDOM % 500 ) + 10 ))
    fi

    if curl -sf -X 'POST' \
      'http://localhost:8000/api/transaction' \
      -H "X-API-Key: $API_KEY" \
      -H 'Content-Type: application/json' \
      -d "{
      \"user_id\": \"$USER\",
      \"amount\": $AMOUNT,
      \"location\": \"$CITY\",
      \"timestamp\": \"$TIMESTAMP\"
    }" > /dev/null; then
      echo "Veri Gönderildi: $USER | $AMOUNT ₺ | $CITY"
    else
      echo "Gönderilemedi: $USER | $AMOUNT ₺ | $CITY"
    fi
  done
  
  sleep 1
done

echo "✅ Test tamamlandı."
