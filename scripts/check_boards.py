#!/usr/bin/env python3
"""Проверка живости всех ресурсов из техзадания «Дезинсекция»."""
import concurrent.futures, urllib.request, ssl

URLS = [
 ('Авито', 'https://www.avito.ru/krasnoyarsk/uslugi'),
 ('Юла', 'https://youla.ru/krasnoyarsk/uslugi'),
 ('Яндекс Услуги', 'https://uslugi.yandex.ru/krasnoyarsk/category/dezinfeksiya'),
 ('Профи.ру', 'https://profi.ru/profile/create/'),
 ('YouDo', 'https://youdo.com/krasnoyarsk/'),
 ('СберУслуги', 'https://uslugi.sberbank.ru/'),
 ('2ГИС', 'https://2gis.ru/krasnoyarsk'),
 ('Фламп', 'https://krasnoyarsk.flamp.ru/'),
 ('Zoon', 'https://krasnoyarsk.zoon.ru/'),
 ('Yell.ru', 'https://krasnoyarsk.yell.ru/'),
 ('Orgpage', 'https://www.orgpage.ru/krasnoyarsk/'),
 ('Пульс цен', 'https://krasnoyarsk.pulscen.ru/'),
 ('KrasDos', 'https://krasdos.ru/'),
 ('Rusbic', 'https://rusbic.ru/?rgn=26'),
 ('Leboard Красноярск', 'https://m.leboard.ru/ru/krasnoyarsk'),
 ('Leboard Дивногорск', 'https://m.leboard.ru/ru/divnogorsk'),
 ('Rydo Дивногорск', 'https://rydo.ru/divnogorsk/'),
 ('Hiperinfo', 'https://www.hiperinfo.ru/forum/193-0-51-0-5'),
 ('krsk.su', 'https://krsk.su/ads/'),
 ('Newslab', 'https://newslab.ru/'),
 ('Spr.ru', 'https://krasnoyarsk.spr.ru/'),
 ('Blizko', 'https://krasnoyarsk.blizko.ru/'),
 ('ВК Красноярский край', 'https://vk.com/club83623420'),
 ('ВК Дивногорск24', 'https://m.vk.ru/divnogorsk24'),
 ('ОК Красноярск 1', 'https://ok.ru/group/54728078000131'),
 ('ОК Красноярск 2', 'https://ok.ru/group/53533501882467'),
 ('FB группа', 'https://www.facebook.com/groups/563476497139188/'),
 ('Отзовик', 'https://otzovik.com/'),
 ('Irecommend', 'https://irecommend.ru/'),
 ('Яндекс Карты', 'https://yandex.ru/maps/'),
 ('Google Maps', 'https://www.google.com/maps/'),
 ('Mastergrad', 'https://www.mastergrad.com/'),
 ('Forumhouse', 'https://www.forumhouse.ru/'),
 ('Propartner', 'https://propartner.ru/krasnoyarsk/'),
 ('Tiu.ru', 'https://krasnoyarsk.tiu.ru/'),
 ('Deal.by', 'https://deal.by/'),
 ('Дзен', 'https://dzen.ru/'),
 ('VC.ru', 'https://vc.ru/'),
 ('Pikabu', 'https://pikabu.ru/'),
]

ctx = ssl.create_default_context()
ctx.check_hostname = False
ctx.verify_mode = ssl.CERT_NONE
UA = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126 Safari/537.36'}


def check(name, url):
    try:
        req = urllib.request.Request(url, headers=UA)
        with urllib.request.urlopen(req, timeout=15, context=ctx) as r:
            return name, r.status, len(r.read())
    except urllib.error.HTTPError as e:
        return name, e.code, 0
    except Exception as e:
        return name, 'FAIL', str(type(e).__name__)


with concurrent.futures.ThreadPoolExecutor(12) as ex:
    for name, st, info in ex.map(lambda p: check(*p), URLS):
        print(f'{st}\t{name}\t{info}')
