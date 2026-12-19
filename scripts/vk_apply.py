# -*- coding: utf-8 -*-
"""Загрузка новой обложки VK + новый пост + обновление описания."""
import io, json, sys, time, requests

TOK = open('/tmp/vk_token.txt').read().strip().split('access_token=')[-1].strip()
API = 'https://api.vk.ru/method/'
V = '5.199'
G = 243065024
DIR = '/home/z/my-project/download/ТРОЙКА-обложка-v3/'

def call(m, **kw):
    kw.setdefault('v', V); kw.setdefault('access_token', TOK)
    r = requests.post(API + m, data=kw, timeout=60).json()
    if 'error' in r:
        raise RuntimeError(f"{m}: {r['error'].get('error_msg','?')[:160]}")
    return r['response']

# ---------- 1. Обложка (VK требует квадрат-обрезку >=911 => пад до 1920x1010) ----------
from PIL import Image
cv = Image.open(DIR + 'cover_vk_desktop_1920x768.png')
big = Image.new('RGB', (1920, 1010), (13, 25, 48))
big.paste(cv, (0, 121))
big.save(DIR + 'cover_upload.jpg', 'JPEG', quality=88)
url = call('photos.getOwnerCoverPhotoUploadServer', group_id=G,
           crop_x=400, crop_y=0, crop_x2=1410, crop_y2=1010)['upload_url']
COVER_ALREADY = '--cover-done--' in open(__file__, encoding='utf-8').read()
with open(DIR + 'cover_upload.jpg', 'rb') as f:
    up = requests.post(url, files={'photo': ('cover.jpg', f, 'image/jpeg')}, timeout=120).json()
print('upload:', json.dumps(up, ensure_ascii=False)[:160])
sv = call('photos.saveOwnerCoverPhoto', photo=up['photo'], hash=up['hash'])
print('обложка сохранена:', json.dumps(sv, ensure_ascii=False)[:200])

# ---------- 2. Новый пост (текстовый — wall-фото недоступно с групповым ключом) ----------

msg = (
    "🆕 ОБНОВЛЕНИЕ МАГАЗИНА «ТРОЙКА»\n\n"
    "С Тройкой у вас всё получится — у магазина теперь премиальный облик "
    "и живая витрина-бот вместо списка ссылок.\n\n"
    "✅ Витрина с разделами: промты и нейросети · семья и дети · автопутешествия · деньги · кухня\n"
    "✅ Нажми раздел в боте — получи товары со ссылками «Купить»\n"
    "✅ Оплата картой/СБП, файл приходит сразу после оплаты\n"
    "✅ Полный каталог: x99999.ru/load/\n\n"
    "🤖 Витрина-бот: t.me/x99999_mk_bot\n\n"
    "#Тройка #гайды #промты #чеклисты #нейросети"
)
p = call('wall.post', owner_id=-G, from_group=1, message=msg)
pid = p['post_id']
print('пост создан: wall-%d_%d' % (G, pid))

# ---------- 3. Описание сообщества ----------
info = call('groups.getById', group_id=str(G), fields='description')
desc = info['groups'][0]['description']
add = ("\n\n🤖 Витрина-бот «Тройки» с кнопками разделов: t.me/x99999_mk_bot\n"
       "🔥 С Тройкой у вас всё получится!")
if 'x99999_mk_bot' not in desc:
    call('groups.edit', group_id=G, description=desc + add)
    print('описание обновлено (+витрина-бот)')
else:
    print('описание уже содержит нового бота, пропускаю')
print('ГОТОВО')
