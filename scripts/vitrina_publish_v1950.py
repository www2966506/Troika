# -*- coding: utf-8 -*-
"""v19.5.0 fix (агент 18.12): публикация витрины «ГОТОВЫЙ СТАРТ».
Фаза 1 (uiapi): 41 бизнес-план на сайт x99999.ru (board → load → dir, фото).
Фаза 2 (vitrina): витрина-пост в VK-сообщество и TG-канал.
Лог: relay_work/uiapi_fix.log, маркер: relay_work/uiapi_<фаза>.done
"""
import sys, time, os

sys.path.insert(0, '/home/container/app')
WORK = '/home/container/relay_work'
LOG = WORK + '/uiapi_fix.log'


def log(m):
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(time.strftime('%H:%M:%S') + ' ' + str(m)[:400] + '\n')


def send(m):
    log('[send] ' + str(m))


def phase_uiapi():
    import shop_ai
    log('=== UIAPI старт (41 план на сайт) ===')
    r = shop_ai.uapi_publish_all(WORK, send_fn=send)
    log('результат: ' + repr(r)[:600])
    open(WORK + '/uiapi_uiapi.done', 'w').write(repr(r)[:2000])


def phase_vitrina():
    import shop_ai
    tok = open(WORK + '/vk_token').read().strip()
    log('=== VITRINA старт (VK + TG-канал) ===')
    r = shop_ai.post_vitrina(tok, send_fn=send, include_channel=True)
    log('результат: ' + repr(r)[:600])
    open(WORK + '/uiapi_vitrina.done', 'w').write(repr(r)[:2000])


if __name__ == '__main__':
    ph = sys.argv[1] if len(sys.argv) > 1 else 'uiapi'
    try:
        (phase_uiapi if ph == 'uiapi' else phase_vitrina)()
    except Exception as e:  # noqa: BLE001
        log(f'ОШИБКА фазы {ph}: ' + repr(e)[:400])
