#!/bin/bash

CITIES=("Istanbul" "Ankara" "Izmir" "Antalya" "Bursa")
USERS=("ali_berat" "ahmet_y" "ayse_k" "hacker_99" "mehmet_b")

echo "🚀 Otomatik Veri Simülatörü Başlıyor... (Durdurmak için CTRL+C)"
echo "---------------------------------------------------------"

while true; do
  # Rastgele kullanıcı, şehir ve 10 ile 5000 arasında tutar seçimi
  USER=${USERS[$RANDOM % ${#USERS[@]}]}
  CITY=${CITIES[$RANDOM % ${#CITIES[@]}]}
  AMOUNT=$(( ( RANDOM % 5000 ) + 10 ))
  TIMESTAMP=$(date -u +"%Y-%m-%dT%H:%M:%SZ")

  # Hız kuralını test etmek için hacker_99 hep aynı anda çok işlem yapsın
  if [ "$USER" == "hacker_99" ]; then
      AMOUNT=$(( ( RANDOM % 10000 ) + 5000 ))
  fi

  curl -s -X 'POST'     'http://localhost:8000/api/transaction'     -H 'Content-Type: application/json'     -d "{
    \"user_id\": \"$USER\",
    \"amount\": $AMOUNT,
    \"location\": \"$CITY\",
    \"timestamp\": \"$TIMESTAMP\"
  }" > /dev/null

  echo "Veri Gönderildi: $USER | $AMOUNT ₺ | $CITY"
  
  # Her işlem arası 0.5 ile 2 saniye arası bekle (Gerçekçilik için)
  sleep $(( ( RANDOM % 2 ) + 1 ))
done
