# -*- coding: utf-8 -*-
"""Сборка upload_images.zip: карточки → имена gaid_<номер>.png по товару.
Сопоставление из /products (скрины 27.11): 17 товаров в продаже, 3 брака пропущены."""
import os, shutil, zipfile
from PIL import Image

SRC = '/home/z/my-project/download/фото_новые'
STG = '/tmp/photo_pack'

MAP = {  # номер товара: (карточка, тема)
    75: ('card_16', 'Уборка без слёз: чек-листы для идеальной чистоты (290 ₽)'),
    76: ('card_17', 'Семейный бюджет без стресса (390 ₽)'),
    77: ('card_04', 'Гид по Новому году: от идеи до стола (990 ₽)'),
    78: ('card_03', 'Бюджет на месяц: пошаговый план для семьи (590 ₽)'),
    79: ('card_02', 'Планер для семейного бюджета (390 ₽)'),
    80: ('card_01', 'Планер для школьника: от прокрастинации к пятеркам (390 ₽)'),
    81: ('card_15', 'Налоговый вычет без стресса (290 ₽)'),
    82: ('card_14', 'Планер на месяц: режим и привычки школьника (390 ₽)'),
    83: ('card_13', '5 маршрутов: автопутешествия по России (1290 ₽)'),
    84: ('card_12', 'Первые продажи в Telegram: 10 скриптов (490 ₽)'),
    85: ('card_11', 'Фотопрогулка: 20 промптов для стильных фото (290 ₽)'),
    86: ('card_10', 'Питомец на карантине: уход и занятия дома (190 ₽)'),
    88: ('card_09', 'Проверенный уход за кошкой: чек-лист (290 ₽)'),
    90: ('card_08', 'Английский для поездки: 50 фраз-шпаргалок (290 ₽)'),
    92: ('card_07', 'Меню на неделю: бюджетно, без отходов (290 ₽)'),
    93: ('card_06', 'Календарь подготовки к ЕГЭ: 90 дней (390 ₽)'),
    94: ('card_05', 'Меню на неделю без стресса (190 ₽)'),
}
SKIP = {87: 'брак (иероглифы 丰收)', 89: 'брак (промты для кота)', 91: 'брак (ИИ-помощник)'}

shutil.rmtree(STG, ignore_errors=True)
os.makedirs(STG)

lines, n_ok = [], 0
for num, (card, theme) in sorted(MAP.items()):
    src = os.path.join(SRC, card + '.png')
    im = Image.open(src).convert('L')
    h = im.histogram()
    ratio = 1 - h[255] / sum(h)
    assert im.size == (1344, 768) and ratio > 0.05, f'{card}: битая карточка!'
    dst = os.path.join(STG, f'gaid_{num}.png')
    shutil.copy(src, dst)
    lines.append(f'gaid_{num}.png ← {card}.png — {theme}')
    n_ok += 1
for num, why in sorted(SKIP.items()):
    lines.append(f'№{num} — ПРОПУЩЕН ({why}), фото не нужно')

zp = '/home/z/my-project/download/upload_images.zip'
with zipfile.ZipFile(zp, 'w', zipfile.ZIP_DEFLATED) as z:
    for num in sorted(MAP):
        z.write(os.path.join(STG, f'gaid_{num}.png'), f'gaid_{num}.png')
    z.writestr('СОПОСТАВЛЕНИЕ.txt', '\n'.join(lines))

print('\n'.join(lines))
print(f'\nИтог: {n_ok} фото в пакете, {len(SKIP)} браков пропущено')
print('zip:', zp, os.path.getsize(zp), 'байт')
print('внутри:', sorted(zipfile.ZipFile(zp).namelist()))
