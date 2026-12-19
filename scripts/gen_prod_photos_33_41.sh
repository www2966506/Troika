#!/bin/bash
# ТРОЙКА: генерация фото-превью товаров №33-41 (рекламная эстетика, без текста в кадре)
set -u
OUT="/home/z/my-project/download/ТРОЙКА-фото-товаров"
mkdir -p "$OUT"
declare -A P
P[33]="Warm cozy home study room, mother helping young child with homework at desk, evening soft light, calm atmosphere, professional advertising photography, high quality, detailed, no text"
P[34]="Happy family with two children traveling in Russia, beautiful Russian architecture landmark in background, sunny day, travel advertising photography, vibrant colors, high quality, no text"
P[35]="Red SUV on scenic Russian countryside road, weekend road trip, golden hour light, highway and fields, travel advertising photography, high quality, detailed, no text"
P[36]="Family budget planning flat lay: notebook, calculator, coins and banknotes, coffee cup on wooden table, clean minimal composition, professional advertising photography, high quality, no text"
P[37]="Car interior with printed checklist on passenger seat, map and thermos, road trip preparation, morning light, professional advertising photography, high quality, no text"
P[38]="Monthly family finance planner with calendar grid on desk, pens and stickers, cozy home office, bright clean composition, professional advertising photography, high quality, no text"
P[39]="Home kitchen table with seven simple healthy meal bowls, weekly meal prep, warm inviting light, food advertising photography, appetizing, high quality, no text"
P[40]="Futuristic glowing neural network interface on laptop screen, AI assistant concept, modern desk, blue purple glow, tech advertising style, high quality, no text"
P[41]="Multilingual translation concept: documents in different languages transforming on glowing screen, professional workspace, cinematic light, tech advertising style, high quality, no text"
for n in 33 34 35 36 37 38 39 40 41; do
  if [ -s "$OUT/prod_$n.png" ]; then echo "SKIP $n"; continue; fi
  echo "GEN $n ..."
  z-ai image -p "${P[$n]}" -o "$OUT/prod_$n.png" -s 1344x768 >/dev/null 2>&1 && echo "OK $n" || echo "FAIL $n"
done
echo "DONE"
ls -la "$OUT"
