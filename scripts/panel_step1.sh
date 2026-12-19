#!/bin/bash
# Работа с панелью uCoz через SOCKS5 (VPS IP) — стабильная сессия
P="curl -s --socks5-hostname 127.0.0.1:1080 --max-time 40"
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0"
J=${J:-/tmp/pj.txt}
rm -f "$J"
t() { grep -oE '<title>[^<]*</title>' "$1" 2>/dev/null | head -1; }

echo "== 1. login =="
$P -c "$J" -X POST "https://x99999.ru/panel/sub/" -H "User-Agent: $UA" -H "Referer: https://x99999.ru/admin" \
  --data-urlencode "user=z6857392" --data-urlencode "password=UcQ18KHn6a" \
  --data-urlencode "a=dologin" --data-urlencode "ss=1" \
  -o /dev/null -D /tmp/lh.txt -w "  code=%{http_code} loc=%{redirect_url}\n"
SID=$(grep -oE 'sid%3D[0-9]{10,}' "$J" | head -1 | sed 's/sid%3D//')
echo "  sid=$SID"

echo "== 2. cp =="
$P -b "$J" -c "$J" "https://x99999.ru/panel/?a=cp" -H "User-Agent: $UA" -o /tmp/pcp.html -w "  code=%{http_code} size=%{size_download}\n"
t /tmp/pcp.html

echo "== 3. entries news =="
$P -b "$J" -c "$J" "https://x99999.ru/panel/?a=entries&m=nw" -H "User-Agent: $UA" -H "Referer: https://x99999.ru/panel/?a=cp" \
  -o /tmp/pentries.html -w "  code=%{http_code} size=%{size_download}\n"
t /tmp/pentries.html
grep -c "entry-row-id" /tmp/pentries.html 2>/dev/null | sed 's/^/  строк записей: /'
