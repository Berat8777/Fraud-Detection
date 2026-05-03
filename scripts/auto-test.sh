#!/bin/bash

# Varsayılan değerler
DURATION=60
RATE=1
ANOMALY_CHANCE=10

# Komut satırı argümanlarını ayrıştır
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
      # Bilinmeyen opsiyon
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
    USER=${USERS[$RANDOM % ${#USERS[@]}]}
    CITY=${CITIES[$RANDOM % ${#CITIES[@]}]}
    TIMESTAMP=$(date -u +"%Y-%m-%dT%H:%M:%SZ")
    
    # Anomali ihtimalini hesapla
    ROLL=$(( RANDOM % 100 ))
    if [ $ROLL -lt $ANOMALY_CHANCE ]; then
        # Anomali: Çok yüksek tutar
        AMOUNT=$(( ( RANDOM % 10000 ) + 5000 ))
        USER="hacker_99"
    else
        # Normal işlem
        AMOUNT=$(( ( RANDOM % 500 ) + 10 ))
    fi

    curl -s -X 'POST' \
      'http://localhost:8000/api/transaction' \
      -H 'Content-Type: application/json' \
      -d "{
      \"user_id\": \"$USER\",
      \"amount\": $AMOUNT,
      \"location\": \"$CITY\",
      \"timestamp\": \"$TIMESTAMP\"
    }" > /dev/null

    echo "Veri Gönderildi: $USER | $AMOUNT ₺ | $CITY"
  done
  
  sleep 1
done

echo "✅ Test tamamlandı."
