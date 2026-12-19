#!/bin/bash
# Генерация фото-карточек для новых гайдов Тройки (стиль gaid_33-52: 1344x768, без текста)
# Использование: gen_cards.sh <начало> <конец>  (индексы 1..15)
OUT="/home/z/my-project/download/фото_новые"
mkdir -p "$OUT"
STYLE="photorealistic lifestyle photography, warm cozy natural lighting, soft depth of field, candid moment, high quality, detailed, absolutely no text, no words, no letters, no typography, no captions"

declare -a PROMPTS=(
"mother and schoolboy son doing homework together at wooden table in bright kitchen, open planner notebook with checkboxes, colored pencils"
"young family couple at kitchen table planning family budget, open notebook, calculator, piggy bank, tea cups"
"close-up of hands writing expense list in clean workbook notebook at desk, coffee cup, glasses, morning light"
"cozy New Year holiday planning scene: festive notebook, tangerines, cinnamon, garland lights, gift boxes on wooden table"
"weekly dinner menu planning in home kitchen, meal prep containers with healthy food, open recipe notebook on counter"
"teenager studying for exams with big wall calendar marked with dates, desk with textbooks and alarm clock, focused"
"kitchen counter with fresh vegetables, handwritten grocery list next to recipe book, cooking ingredients laid out"
"traveler in airport cafe with passport, boarding pass and small pocket notebook, suitcase, window with planes"
"young woman hugging fluffy cat in cozy living room, pet food bowl and care accessories nearby, soft light"
"happy dog playing with owner indoors in living room, toys on floor, rope toy, warm home atmosphere"
"creative person at laptop turning photos into digital art on screen, graphics tablet, colorful workspace"
"freelancer at home office desk with laptop and notebook of dialogue scripts, smartphone, confident mood"
"white car on scenic countryside road in Russian hinterland, weekend roadtrip, fields and forest, golden hour"
"morning school routine: kid with backpack having breakfast in bright kitchen, lunchbox, cheerful morning light"
"organized desk with tax documents folder, calculator, coffee, person calmly filling papers, home office"
)

from=${1:-1}
to=${2:-15}
for i in $(seq "$from" "$to"); do
  idx=$((i-1))
  p="${PROMPTS[$idx]}"
  f="$OUT/card_$(printf '%02d' $i).png"
  if [ -s "$f" ]; then echo "[$i] уже есть, пропускаю"; continue; fi
  for attempt in 1 2; do
    echo "[$i] генерирую (попытка $attempt)..."
    z-ai image -p "$p, $STYLE" -o "$f" -s 1344x768 && break
    sleep 3
  done
  if [ -s "$f" ]; then echo "[$i] OK: $(stat -c%s "$f") байт"; else echo "[$i] ОШИБКА"; fi
done
echo "=== готово, файлы: ==="
ls -la "$OUT"
