#!/bin/bash
# Одинарный вход и серия запросов панели с паузами
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0"
J=/tmp/j3.txt
rm -f $J
echo "[$(date +%T)] login..."
curl -s -c $J --max-time 25 -X POST "https://x99999.ru/panel/sub/" -H "User-Agent: $UA" \
  -H "Referer: https://x99999.ru/admin" \
  --data-urlencode "user=z6857392" --data-urlencode "password=UcQ18KHn6a" \
  --data-urlencode "a=dologin" --data-urlencode "ss=1" -o /dev/null -w "  login: %{http_code}\n"
SID=$(grep -oE 'sid%3D[0-9]{10,}' $J | head -1 | sed 's/sid%3D//')
echo "  sid=$SID"
sleep 2
echo "[$(date +%T)] cp #1"
curl -s -b $J -c $J --max-time 25 "https://x99999.ru/panel/?a=cp" -H "User-Agent: $UA" -o /tmp/p1.html -w "  cp1: %{http_code} %{size_download}\n"
sleep 2
echo "[$(date +%T)] cp #2"
curl -s -b $J -c $J --max-time 25 "https://x99999.ru/panel/?a=cp" -H "User-Agent: $UA" -o /tmp/p2.html -w "  cp2: %{http_code} %{size_download}\n"
sleep 2
echo "[$(date +%T)] entries (s=SID)"
curl -s -b $J -c $J --max-time 25 "https://x99999.ru/panel/?a=entries&m=nw&s=$SID" -H "User-Agent: $UA" -H "Referer: https://x99999.ru/panel/?a=cp" -o /tmp/p3.html -D /tmp/p3.hdr -w "  entries+sid: %{http_code} %{size_download}\n"
grep -oE '<title>[^<]*</title>' /tmp/p1.html /tmp/p2.html /tmp/p3.html 2>/dev/null
SID2=$(grep -oE 'sid%3D[0-9]{10,}' $J | head -1 | sed 's/sid%3D//')
echo "  sid в банке после: $SID2"
