# -*- coding: utf-8 -*-
"""Проверка пакета публикации 3 карточек Тройки перед отдачей пользователю."""
import re

PATH = '/home/z/my-project/download/каталог_тройка_3_карточки_публикация.txt'
text = open(PATH, encoding='utf-8').read()

# проверяем только секцию самих карточек (после заголовка КАРТОЧКА 1),
# чтобы инструкции в начале не попадали в подсчёт блоков
text = text[text.index('КАРТОЧКА 1 ИЗ 3'):]

ok = True

# 1. Длины описаний сайта (блок [Описание сайта] ... до следующей строки-блока)
briefs = re.findall(r'\[Описание сайта\].*?\n(.+)', text)
print('Найдено описаний:', len(briefs))
for i, b in enumerate(briefs, 1):
    b = b.strip()
    print(f'  Описание {i}: {len(b)} знаков', 'OK' if 200 <= len(b) <= 495 else '!!! ВНЕ ДИАПАЗОНА')
    if not (200 <= len(b) <= 495):
        ok = False

# 2. Недопустимые символы в описаниях и названиях: прямые двойные кавычки, HTML
for i, b in enumerate(briefs, 1):
    if '"' in b:
        print(f'  !!! двойные кавычки в описании {i}')
        ok = False
    if '<' in b or '>' in b:
        print(f'  !!! HTML-символы в описании {i}')
        ok = False

# 3. Все обязательные блоки на месте
blocks = ['[Название сайта]', '[Ссылка на сайт]', '[Описание сайта]', '[Полный текст материала]', '[Теги]']
for bl in blocks:
    n = text.count(bl)
    print(f'Блок {bl}: {n} шт.', 'OK' if n == 3 else '!!!')
    if n != 3:
        ok = False

# 4. Ссылки и цены
for token in ['start=buy_5', 'start=buy_6', 'start=buy_7', '490 ₽', '290 ₽', '@poleznye_gaidy',
              'https://x99999.ru', 'Константин Мешков']:
    n = text.count(token)
    print(f'«{token}»: {n}', 'OK' if n >= 1 else '!!! ОТСУТСТВУЕТ')
    if n < 1:
        ok = False

# 5. Длины названий (лимит поля каталога ~100)
titles = re.findall(r'\[Название сайта\]\n(.+)', text)
for i, t in enumerate(titles, 1):
    print(f'  Название {i}: {len(t)} знаков', 'OK' if len(t) <= 100 else '!!! ДЛИННОЕ')
    if len(t) > 100:
        ok = False

# 6. Уникальность ядер: теги карточек не должны пересекаться
tags = re.findall(r'\[Теги\].*?\n(.+)', text)
if len(tags) == 3:
    sets = []
    for i, t in enumerate(tags, 1):
        tl = [x.strip().lower() for x in t.split(',')]
        sets.append(set(tl))
        print(f'  Теги {i}: {len(tl)} шт.')
    for a in range(3):
        for b in range(a + 1, 3):
            inter = sets[a] & sets[b]
            if inter:
                print(f'  Пересечение тегов {a+1} и {b+1}: {inter}')
                ok = False
            else:
                print(f'  Теги {a+1} и {b+1} не пересекаются: OK')

# 7. Полные тексты: объём и остатки-заглушки
fulls = re.split(r'\[Полный текст материала\]', text)[1:]
fulls = [f.split('[Теги]')[0] for f in fulls]
for i, f in enumerate(fulls, 1):
    clean = f.replace('\n', '').strip()
    print(f'  Полный текст {i}: {len(clean)} знаков')
    for bad in ['XXX', 'TODO', '【', '____', 'undefined']:
        if bad in clean:
            print(f'    !!! заглушка {bad}')
            ok = False

print()
print('ИТОГ:', 'ВСЁ ЧИСТО' if ok else 'ЕСТЬ ПРОБЛЕМЫ — ИСПРАВИТЬ')
