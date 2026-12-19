#!/bin/bash
# Обложки товаров ТРОЙКИ prod_42–52 (фотореал, 1344×768, стиль 33–41)
OUT="/home/z/my-project/download/ТРОЙКА-фото-товаров"
mkdir -p "$OUT"
STYLE="photorealistic lifestyle photography, natural warm light, candid documentary style, modern interior, high quality, detailed, no text, no words, no letters"

gen() {  # gen <num> <prompt>
  local n="$1"; local p="$2"
  if [ -s "$OUT/prod_$n.png" ]; then echo "prod_$n есть, пропускаю"; return; fi
  echo "=== prod_$n ==="
  z-ai image -p "$p, $STYLE" -o "$OUT/prod_$n.png" -s 1344x768 && echo "prod_$n OK" || echo "prod_$n FAIL"
}

gen 42 "designer at desk with laptop showing AI-generated modern living room interior render on screen, home renovation moodboard"
gen 43 "smiling traveler couple talking with friendly hotel receptionist abroad, luggage and phrasebook, travel excitement"
gen 44 "confident young professional in job interview at bright modern office, notepad with checklist on desk, handshake moment"
gen 45 "happy children birthday party at home, balloons and garlands, kids playing fun games with parents cheering"
gen 46 "family couple at kitchen table reviewing household expenses on laptop, calculator and receipts, serious but calm"
gen 47 "calm mother helping schoolboy with homework at cozy evening table, warm lamp light, no stress atmosphere"
gen 48 "family planning household budget together, laptop with spreadsheet, piggy bank and coins, kids watching parents"
gen 49 "cheerful schoolkid morning routine in kitchen with backpack ready, breakfast, sunny morning light"
gen 50 "small seller packing cardboard boxes with goods for online marketplace at home office, parcels stacked, phone in hand"
gen 51 "family loading car trunk for road trip, map on hood, Russian highway scenery in background, summer"
gen 52 "content creator writing social media posts at cozy desk, smartphone with messenger app glowing, cup of coffee"
echo "=== готово ==="
