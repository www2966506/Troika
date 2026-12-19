#!/bin/bash
# Генерация фотореалистичных фото для объявлений «Дезинсекция» (задание попутное)
OUT="/home/z/my-project/download/Дезинсекция/Фото"
mkdir -p "$OUT"
LOG=/home/z/my-project/scripts/gen_photos_dez_log.txt
: > "$LOG"

gen() {
  local prompt="$1" out="$2" size="$3"
  echo "=== $out ===" >> "$LOG"
  z-ai image -p "$prompt" -o "$out" -s "$size" >> "$LOG" 2>&1 \
    && echo "OK  $out" >> "$LOG" || echo "FAIL $out" >> "$LOG"
}

gen "Photorealistic photo: professional pest control worker in white protective suit with hood, blue gloves and respirator mask, spraying liquid insecticide with a pressure pump sprayer along the skirting boards in a typical Russian apartment kitchen, fine white mist visible, gas stove and refrigerator in background, bright daylight, realistic documentary photography, high quality, detailed, no text" \
  "$OUT/01_мастер_за_работой_кухня.png" 1344x768

gen "Photorealistic portrait of a satisfied middle-aged Russian man smiling and giving thumbs up, standing in his cozy living room, light apartment interior background, natural daylight, realistic documentary photography, high quality, no text" \
  "$OUT/02_довольный_клиент_мужчина.png" 1024x1024

gen "Photorealistic portrait of a satisfied middle-aged Russian woman smiling warmly, arms relaxed, standing in her clean bright kitchen, cozy apartment interior, natural daylight, realistic documentary photography, high quality, no text" \
  "$OUT/03_довольная_клиентка_женщина.png" 1024x1024

gen "Photorealistic photo: pest control worker in white protective suit and respirator explaining treatment plan to a middle-aged male client in an apartment kitchen, worker gesturing toward skirting board and lower kitchen cabinets, both people engaged in friendly conversation, bright daylight, realistic documentary photography, high quality, detailed, no text" \
  "$OUT/04_мастер_объясняет_кухня_тараканы.png" 1344x768

gen "Photorealistic photo: pest control worker in white protective suit and respirator showing a middle-aged female client the seam of a grey fabric sofa bed in a living room, pointing at the mattress seam where bedbugs hide, apartment interior with plants, natural daylight, realistic documentary photography, high quality, detailed, no text" \
  "$OUT/05_мастер_объясняет_диван_клопы.png" 1344x768

gen "Photorealistic photo: pest control worker in white protective suit standing together with a happy middle-aged male client who holds a paper service contract in one hand and gives thumbs up with the other, bright modern apartment hallway, both smiling, realistic documentary photography, high quality, detailed, no text" \
  "$OUT/06_мастер_с_клиентом_договор.png" 1344x768

echo "ВСЕ ГОТОВО" >> "$LOG"
ls -la "$OUT" >> "$LOG"
