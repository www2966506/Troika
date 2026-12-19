# -*- coding: utf-8 -*-
"""Генератор 3 вариантов дизайна продукта «Тройка» (сон и режим, 7 дней)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import sleep_content as C

BASE = '/home/z/my-project/download/ТРОЙКА-дизайн-варианты'

FONTS = ('<link href="https://fonts.googleapis.com/css2?family=Montserrat:wght@500;600;700;800;900'
         '&family=Inter:wght@400;500;600;700;800&family=Playfair+Display:wght@600;700;800&display=swap" '
         'rel="stylesheet">')
FONT_HEAD = "'Montserrat','Liberation Sans','DejaVu Sans',sans-serif"
FONT_BODY = "'Inter','Liberation Sans','DejaVu Sans',sans-serif"
FONT_SERIF = "'Playfair Display','Liberation Serif','DejaVu Serif',serif"

def esc(s):
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')

def cover_v1():
    return f'''
<div class="cover">
  <div class="c-photo"><img src="assets/cover-photo.png" alt=""><div class="c-grad"></div></div>
  <div class="c-body">
    <div class="c-badge">{C.BADGE}</div>
    <h1 class="c-title">{'<br>'.join(C.TITLE.split('\n'))}</h1>
    <p class="c-sub">{C.SUBTITLE}</p>
    <div class="c-feats">
      <div class="c-feat"><img src="assets/n1.png" alt="">7 дней — 7 шагов</div>
      <div class="c-feat"><img src="assets/n5.png" alt="">Без таблеток</div>
      <div class="c-feat"><img src="assets/n7.png" alt="">Трекер результата</div>
    </div>
  </div>
  <div class="c-foot"><span>{C.SHOP}</span><span>{C.SITE}</span></div>
</div>'''

def cover_v2():
    return f'''
<div class="cover">
  <div class="c-frame">
    <div class="c-badge">{C.BADGE}</div>
    <h1 class="c-title">{'<br>'.join(C.TITLE.split('\n'))}</h1>
    <p class="c-sub">{C.SUBTITLE}</p>
    <div class="c-photo"><img src="assets/cover-photo.png" alt=""></div>
    <div class="c-feats">
      <div class="c-feat"><img src="assets/nb1.png" alt="">7 дней — 7 шагов</div>
      <div class="c-feat"><img src="assets/nb5.png" alt="">Без таблеток</div>
      <div class="c-feat"><img src="assets/nb7.png" alt="">Трекер результата</div>
    </div>
  </div>
  <div class="c-foot"><span>{C.SHOP}</span><span>{C.SITE}</span></div>
</div>'''

def cover_v3():
    return f'''
<div class="cover">
  <div class="c-shape c-shape1"></div>
  <div class="c-shape c-shape2"></div>
  <div class="c-badge">{C.BADGE}</div>
  <h1 class="c-title">{'<br>'.join(C.TITLE.split('\n'))}</h1>
  <p class="c-sub">{C.SUBTITLE}</p>
  <div class="c-photo"><img src="assets/cover-photo.png" alt=""></div>
  <div class="c-feats">
    <div class="c-feat"><img src="assets/nb1.png" alt="">7 дней — 7 шагов</div>
    <div class="c-feat"><img src="assets/nb5.png" alt="">Без таблеток</div>
    <div class="c-feat"><img src="assets/nb7.png" alt="">Трекер результата</div>
  </div>
  <div class="c-foot"><span>{C.SHOP}</span><span>{C.SITE}</span></div>
</div>'''

def main_content(icon_prefix, dark):
    out = ['<div class="main-content">']
    # Вступление
    out.append('<div class="chapter-header"><div class="section-tag">Введение</div>'
               '<div class="section-title">Почему сон — это фундамент</div><div class="divider"></div></div>')
    for t, p in C.INTRO[1:]:
        out.append(f'<div class="body-text"><b>{esc(t)}.</b> {esc(p)}</div>')
    # Как пользоваться
    out.append('<div class="chapter-header"><div class="section-tag">Инструкция</div>'
               '<div class="section-title">Как пользоваться гайдом</div><div class="divider"></div></div>')
    out.append('<div class="how-grid">')
    for n, t, d in C.HOW:
        out.append(f'<div class="how-card"><img src="assets/{icon_prefix}{n}.png" alt="">'
                   f'<div class="how-t">{esc(t)}</div><div class="how-d">{esc(d)}</div></div>')
    out.append('</div>')
    # Содержание
    out.append('<div class="chapter-header"><div class="section-tag">Содержание</div>'
               '<div class="section-title">Ваш маршрут на 7 дней</div><div class="divider"></div></div>')
    out.append('<div class="toc">')
    for d in C.DAYS:
        out.append(f'<div class="toc-row"><img src="assets/{icon_prefix}{d["n"]}.png" alt="">'
                   f'<span class="toc-t">День {d["n"]}. {esc(d["title"])}</span></div>')
    out.append(f'<div class="toc-row"><img src="assets/{icon_prefix}8.png" alt="">'
               f'<span class="toc-t">Заключение. {esc(C.FINALE_TITLE)}</span></div>')
    out.append('</div>')
    # Дни
    for d in C.DAYS:
        out.append(f'<div class="chapter-header"><div class="day-head"><img src="assets/{icon_prefix}{d["n"]}.png" alt="">'
                   f'<div><div class="section-tag">День {d["n"]}</div>'
                   f'<div class="section-title">{esc(d["title"])}</div></div></div><div class="divider"></div></div>')
        out.append(f'<div class="lead">{esc(d["lead"])}</div>')
        for bt, items in d["blocks"]:
            cls = 'block-card' + (' accent' if bt == 'Пример' else '')
            out.append(f'<div class="{cls}"><div class="block-title">{esc(bt)}</div><ul>')
            for it in items:
                out.append(f'<li>{esc(it)}</li>')
            out.append('</ul></div>')
    # Заключение + трекер
    out.append(f'<div class="chapter-header"><div class="day-head"><img src="assets/{icon_prefix}8.png" alt="">'
               f'<div><div class="section-tag">Заключение</div>'
               f'<div class="section-title">{esc(C.FINALE_TITLE)}</div></div></div><div class="divider"></div></div>')
    for p in C.FINALE:
        out.append(f'<div class="body-text">{esc(p)}</div>')
    out.append(f'<div class="block-card"><div class="block-title">Трекер сна</div>'
               f'<div class="body-text small">{esc(C.TRACKER_NOTE)}</div>'
               '<table class="tracker"><thead><tr><th>День</th><th>Лёг спать</th><th>Проснулся</th>'
               '<th>Оценка 1–5</th></tr></thead><tbody>')
    for i, dn in enumerate(['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб', 'Вс'], 1):
        out.append(f'<tr><td>День {i} · {dn}</td><td></td><td></td><td></td></tr>')
    out.append('</tbody></table></div>')
    out.append(f'<div class="endline">{C.SHOP} · {C.SITE} · {C.BOT}</div>')
    out.append('</div>')
    return '\n'.join(out)

def ending(icon_prefix):
    items = '\n'.join(f'<div class="ns-card"><div class="ns-t">{esc(t)}</div><div class="ns-d">{esc(d)}</div></div>'
                      for t, d in C.NEXT_STEPS)
    return f'''
<div class="ending">
  <img class="e-icon" src="assets/{icon_prefix}7.png" alt="">
  <div class="e-big">{C.ENDING_TEXT}</div>
  <div class="e-sub">Что делать дальше</div>
  <div class="ns-wrap">{items}</div>
  <div class="e-foot"><span>{C.SHOP}</span><span>{C.SITE} · {C.BOT}</span></div>
</div>'''

CSS_V1 = '''
@page { size: 720px 1020px; margin: 0; }
:root { --bg:#0d1926; --card:#15273a; --acc:#f28c1e; --tx:#e9eef5; --mut:#9fb0c3; --ln:#274058; }
html, body { margin:0; padding:0; width:720px; background:#0d1926; color:#e9eef5;
  font-family:'Inter','Liberation Sans','DejaVu Sans',sans-serif; font-size:17px; line-height:1.66; }
@media screen { html { display:flex; justify-content:center; background:#000; } body { margin:20px auto; } }
.cover { width:720px; height:1020px; box-sizing:border-box; break-after:page; overflow:hidden;
  background:#0d1926; position:relative; display:flex; flex-direction:column; }
.c-photo { position:relative; height:430px; }
.c-photo img { width:100%; height:430px; object-fit:cover; display:block; }
.c-grad { position:absolute; left:0; right:0; bottom:0; height:200px;
  background:linear-gradient(180deg, rgba(13,25,38,0) 0%, rgba(13,25,38,0.92) 78%); }
.c-body { padding:36px 56px 0 56px; }
.c-badge { display:inline-block; background:#f28c1e; color:#0d1926; font-family:'Montserrat',sans-serif;
  font-weight:800; font-size:13px; letter-spacing:2.5px; padding:8px 16px; border-radius:4px; }
.c-title { font-family:'Montserrat',sans-serif; font-weight:900; font-size:46px; line-height:1.12;
  color:#ffffff; margin:22px 0 16px 0; }
.c-sub { color:#9fb0c3; font-size:17px; line-height:1.6; margin:0 0 26px 0; }
.c-feats { display:flex; flex-direction:column; gap:12px; }
.c-feat { display:flex; align-items:center; gap:14px; color:#e9eef5; font-weight:600; font-size:16px; }
.c-feat img { width:46px; height:46px; }
.c-foot { position:absolute; bottom:34px; left:56px; right:56px; display:flex; justify-content:space-between;
  color:#9fb0c3; font-size:14px; letter-spacing:1px; border-top:1px solid #274058; padding-top:16px;
  font-family:'Montserrat',sans-serif; }
.main-content { padding:52px 56px 40px 56px; }
.chapter-header { break-after:avoid; break-inside:avoid; margin-top:26px; }
.section-tag { color:#f28c1e; font-family:'Montserrat',sans-serif; font-weight:800; font-size:13px;
  letter-spacing:2.5px; text-transform:uppercase; }
.section-title { font-family:'Montserrat',sans-serif; font-weight:800; font-size:27px; line-height:1.2;
  color:#ffffff; margin-top:6px; }
.divider { width:64px; height:4px; background:#f28c1e; border-radius:2px; margin:14px 0 18px 0; }
.day-head { display:flex; align-items:center; gap:18px; }
.day-head img { width:62px; height:62px; flex:none; }
.body-text { margin:0 0 14px 0; }
.body-text.small { font-size:15px; color:#9fb0c3; }
.lead { color:#9fb0c3; font-size:17px; margin:0 0 16px 0; }
.how-grid { display:grid; grid-template-columns:1fr 1fr; gap:12px; margin-bottom:6px; }
.how-card { background:#15273a; border:1px solid #274058; border-radius:12px; padding:16px;
  break-inside:avoid; }
.how-card img { width:44px; height:44px; margin-bottom:10px; }
.how-t { font-weight:700; font-size:15.5px; color:#ffffff; margin-bottom:6px; }
.how-d { font-size:13.5px; color:#9fb0c3; line-height:1.5; }
.toc { background:#15273a; border:1px solid #274058; border-radius:12px; padding:20px 22px;
  break-inside:avoid; margin-bottom:6px; }
.toc-row { display:flex; align-items:center; gap:14px; padding:7px 0; }
.toc-row img { width:40px; height:40px; flex:none; }
.toc-t { font-size:15.5px; font-weight:600; color:#e9eef5; }
.block-card { background:#15273a; border:1px solid #274058; border-radius:12px; padding:18px 20px;
  margin-bottom:13px; break-inside:avoid; }
.block-card.accent { border-left:4px solid #f28c1e; }
.block-title { font-family:'Montserrat',sans-serif; font-weight:800; font-size:17.5px; color:#f28c1e;
  margin-bottom:10px; }
.block-card ul { margin:0; padding-left:20px; }
.block-card li { margin-bottom:8px; }
.tracker { width:100%; border-collapse:collapse; margin-top:12px; break-inside:avoid; }
.tracker th { background:#1d3550; color:#f28c1e; font-family:'Montserrat',sans-serif; font-size:13.5px;
  padding:9px 10px; text-align:left; }
.tracker td { border:1px solid #274058; padding:12px 10px; font-size:14px; color:#9fb0c3; height:20px; }
.tracker td:first-child { color:#e9eef5; font-weight:600; }
.endline { margin-top:24px; padding-top:14px; border-top:1px solid #274058; color:#9fb0c3; font-size:13.5px;
  letter-spacing:0.5px; }
.ending { width:720px; height:1020px; box-sizing:border-box; break-before:page; overflow:hidden;
  background:#0d1926; display:flex; flex-direction:column; justify-content:center; padding:60px;
  position:relative; }
.e-icon { width:88px; height:88px; margin-bottom:24px; }
.e-big { font-family:'Montserrat',sans-serif; font-weight:900; font-size:40px; line-height:1.15;
  color:#ffffff; max-width:520px; }
.e-sub { color:#f28c1e; font-family:'Montserrat',sans-serif; font-weight:800; font-size:15px;
  letter-spacing:2.5px; margin:28px 0 18px 0; text-transform:uppercase; }
.ns-card { background:#15273a; border:1px solid #274058; border-radius:12px; padding:18px 20px;
  margin-bottom:12px; }
.ns-t { font-weight:700; font-size:16px; color:#ffffff; margin-bottom:5px; }
.ns-d { font-size:14.5px; color:#9fb0c3; }
.e-foot { position:absolute; bottom:36px; left:60px; right:60px; display:flex; justify-content:space-between;
  color:#9fb0c3; font-size:13.5px; border-top:1px solid #274058; padding-top:14px; }'''

CSS_V2 = '''
@page { size: 720px 1020px; margin: 0; }
:root { --bg:#faf6ef; --card:#ffffff; --acc:#b4552d; --tx:#3a332b; --mut:#8a7f70; --ln:#e7dcc9; }
html, body { margin:0; padding:0; width:720px; background:#faf6ef; color:#3a332b;
  font-family:'Inter','Liberation Sans','DejaVu Sans',sans-serif; font-size:17px; line-height:1.66; }
@media screen { html { display:flex; justify-content:center; background:#efe8db; } body { margin:20px auto; } }
.cover { width:720px; height:1020px; box-sizing:border-box; break-after:page; overflow:hidden;
  background:#faf6ef; padding:30px; }
.c-frame { border:1.5px solid #d9cbb4; border-radius:16px; height:100%; box-sizing:border-box;
  padding:44px 48px 40px 48px; position:relative; display:flex; flex-direction:column; }
.c-badge { font-family:'Playfair Display','Liberation Serif',serif; color:#b4552d; font-weight:700;
  font-size:14px; letter-spacing:3px; text-transform:uppercase; }
.c-title { font-family:'Playfair Display','Liberation Serif',serif; font-weight:700; font-size:48px;
  line-height:1.14; color:#3a332b; margin:18px 0 16px 0; }
.c-sub { color:#8a7f70; font-size:16.5px; line-height:1.6; margin:0 0 26px 0; }
.c-photo { border-radius:14px; overflow:hidden; box-shadow:0 14px 34px rgba(58,51,43,0.16); }
.c-photo img { width:100%; height:300px; object-fit:cover; display:block; }
.c-feats { display:flex; gap:18px; margin-top:26px; }
.c-feat { flex:1; display:flex; flex-direction:column; align-items:center; text-align:center; gap:8px;
  background:#ffffff; border:1px solid #e7dcc9; border-radius:12px; padding:14px 10px;
  font-weight:600; font-size:13.5px; color:#3a332b; }
.c-feat img { width:44px; height:44px; }
.c-foot { position:absolute; bottom:26px; left:48px; right:48px; display:flex; justify-content:space-between;
  color:#8a7f70; font-size:13.5px; letter-spacing:1px; font-family:'Montserrat','Liberation Sans',sans-serif; }
.main-content { padding:52px 60px 40px 60px; }
.chapter-header { break-after:avoid; break-inside:avoid; margin-top:26px; }
.section-tag { color:#b4552d; font-family:'Montserrat','Liberation Sans',sans-serif; font-weight:800;
  font-size:12.5px; letter-spacing:2.5px; text-transform:uppercase; }
.section-title { font-family:'Playfair Display','Liberation Serif',serif; font-weight:700; font-size:29px;
  line-height:1.2; color:#3a332b; margin-top:6px; }
.divider { width:64px; height:3px; background:#b4552d; margin:14px 0 18px 0; }
.day-head { display:flex; align-items:center; gap:18px; }
.day-head img { width:62px; height:62px; flex:none; }
.body-text { margin:0 0 14px 0; }
.body-text.small { font-size:15px; color:#8a7f70; }
.lead { color:#8a7f70; font-size:17px; margin:0 0 16px 0; font-style:italic; }
.how-grid { display:grid; grid-template-columns:1fr 1fr; gap:12px; margin-bottom:6px; }
.how-card { background:#ffffff; border:1px solid #e7dcc9; border-radius:12px; padding:16px;
  break-inside:avoid; }
.how-card img { width:44px; height:44px; margin-bottom:10px; }
.how-t { font-weight:700; font-size:15.5px; color:#3a332b; margin-bottom:6px; }
.how-d { font-size:13.5px; color:#8a7f70; line-height:1.5; }
.toc { background:#ffffff; border:1px solid #e7dcc9; border-radius:12px; padding:20px 22px;
  break-inside:avoid; margin-bottom:6px; }
.toc-row { display:flex; align-items:center; gap:14px; padding:7px 0; }
.toc-row img { width:40px; height:40px; flex:none; }
.toc-t { font-size:15.5px; font-weight:600; color:#3a332b; }
.block-card { background:#ffffff; border:1px solid #e7dcc9; border-radius:12px; padding:18px 20px;
  margin-bottom:13px; break-inside:avoid; }
.block-card.accent { border-left:4px solid #b4552d; }
.block-title { font-family:'Montserrat','Liberation Sans',sans-serif; font-weight:800; font-size:17px;
  color:#b4552d; margin-bottom:10px; }
.block-card ul { margin:0; padding-left:20px; }
.block-card li { margin-bottom:8px; }
.tracker { width:100%; border-collapse:collapse; margin-top:12px; break-inside:avoid; }
.tracker th { background:#f3e9d8; color:#7a4a2b; font-family:'Montserrat','Liberation Sans',sans-serif;
  font-size:13px; padding:9px 10px; text-align:left; }
.tracker td { border:1px solid #e7dcc9; padding:12px 10px; font-size:14px; height:20px; }
.tracker td:first-child { color:#3a332b; font-weight:600; }
.endline { margin-top:24px; padding-top:14px; border-top:1px solid #e7dcc9; color:#8a7f70;
  font-size:13.5px; letter-spacing:0.5px; }
.ending { width:720px; height:1020px; box-sizing:border-box; break-before:page; overflow:hidden;
  background:#faf6ef; display:flex; flex-direction:column; justify-content:center; padding:60px;
  position:relative; }
.ending:before { content:''; position:absolute; top:34px; left:34px; right:34px; bottom:34px;
  border:1.5px solid #d9cbb4; border-radius:16px; }
.e-icon { width:88px; height:88px; margin-bottom:24px; }
.e-big { font-family:'Playfair Display','Liberation Serif',serif; font-weight:700; font-size:42px;
  line-height:1.15; color:#3a332b; max-width:520px; }
.e-sub { color:#b4552d; font-family:'Montserrat','Liberation Sans',sans-serif; font-weight:800; font-size:14px;
  letter-spacing:2.5px; margin:28px 0 18px 0; text-transform:uppercase; }
.ns-card { background:#ffffff; border:1px solid #e7dcc9; border-radius:12px; padding:18px 20px;
  margin-bottom:12px; }
.ns-t { font-weight:700; font-size:16px; color:#3a332b; margin-bottom:5px; }
.ns-d { font-size:14.5px; color:#8a7f70; }
.e-foot { position:absolute; bottom:52px; left:76px; right:76px; display:flex; justify-content:space-between;
  color:#8a7f70; font-size:13.5px; }'''

CSS_V3 = '''
@page { size: 720px 1020px; margin: 0; }
:root { --bg:#f4f7fd; --card:#ffffff; --acc:#1d4ed8; --hl:#fbbf24; --tx:#1e293b; --mut:#5b6b82; --ln:#dbe4f3; }
html, body { margin:0; padding:0; width:720px; background:#f4f7fd; color:#1e293b;
  font-family:'Inter','Liberation Sans','DejaVu Sans',sans-serif; font-size:17px; line-height:1.66; }
@media screen { html { display:flex; justify-content:center; background:#dde5f2; } body { margin:20px auto; } }
.cover { width:720px; height:1020px; box-sizing:border-box; break-after:page; overflow:hidden;
  background:#f4f7fd; position:relative; padding:0; }
.c-shape { position:absolute; border-radius:50%; }
.c-shape1 { width:340px; height:340px; background:#1d4ed8; opacity:0.08; top:-90px; right:-90px; }
.c-shape2 { width:220px; height:220px; background:#fbbf24; opacity:0.16; bottom:60px; left:-70px; }
.c-badge { position:absolute; top:56px; left:56px; background:#1d4ed8; color:#ffffff;
  font-family:'Montserrat','Liberation Sans',sans-serif; font-weight:800; font-size:13px;
  letter-spacing:2.5px; padding:8px 16px; border-radius:6px; }
.c-title { position:absolute; top:110px; left:56px; right:56px; font-family:'Montserrat','Liberation Sans',sans-serif;
  font-weight:900; font-size:46px; line-height:1.12; color:#1e293b; margin:0; }
.c-title b { color:#1d4ed8; }
.c-sub { position:absolute; top:280px; left:56px; right:120px; color:#5b6b82; font-size:16.5px; line-height:1.6; margin:0; }
.c-photo { position:absolute; top:368px; left:56px; right:56px; border-radius:14px; overflow:hidden;
  border:4px solid #1d4ed8; box-shadow:0 14px 30px rgba(29,78,216,0.18); }
.c-photo img { width:100%; height:280px; object-fit:cover; display:block; }
.c-feats { position:absolute; top:682px; left:56px; right:56px; display:flex; flex-direction:column; gap:12px; }
.c-feat { display:flex; align-items:center; gap:14px; background:#ffffff; border:1px solid #dbe4f3;
  border-radius:10px; padding:10px 16px; font-weight:700; font-size:15.5px; color:#1e293b;
  box-shadow:0 3px 10px rgba(30,41,59,0.06); }
.c-feat img { width:44px; height:44px; }
.c-foot { position:absolute; bottom:34px; left:56px; right:56px; display:flex; justify-content:space-between;
  color:#5b6b82; font-size:14px; letter-spacing:1px; font-family:'Montserrat','Liberation Sans',sans-serif;
  border-top:2px solid #1d4ed8; padding-top:14px; }
.main-content { padding:52px 56px 40px 56px; }
.chapter-header { break-after:avoid; break-inside:avoid; margin-top:26px; }
.section-tag { display:inline-block; background:#fbbf24; color:#1e293b; font-weight:800;
  font-family:'Montserrat','Liberation Sans',sans-serif; font-size:12.5px; letter-spacing:2px;
  padding:4px 12px; border-radius:4px; text-transform:uppercase; }
.section-title { font-family:'Montserrat','Liberation Sans',sans-serif; font-weight:900; font-size:26px;
  line-height:1.22; color:#1e293b; margin-top:8px; }
.divider { width:64px; height:4px; background:#1d4ed8; border-radius:2px; margin:14px 0 18px 0; }
.day-head { display:flex; align-items:center; gap:18px; }
.day-head img { width:62px; height:62px; flex:none; }
.body-text { margin:0 0 14px 0; }
.body-text.small { font-size:15px; color:#5b6b82; }
.lead { color:#5b6b82; font-size:17px; margin:0 0 16px 0; background:#eef3fb; border-radius:10px;
  padding:12px 16px; border-left:4px solid #fbbf24; }
.how-grid { display:grid; grid-template-columns:1fr 1fr; gap:12px; margin-bottom:6px; }
.how-card { background:#ffffff; border:1px solid #dbe4f3; border-radius:12px; padding:16px;
  break-inside:avoid; box-shadow:0 3px 10px rgba(30,41,59,0.05); }
.how-card img { width:44px; height:44px; margin-bottom:10px; }
.how-t { font-weight:700; font-size:15.5px; color:#1e293b; margin-bottom:6px; }
.how-d { font-size:13.5px; color:#5b6b82; line-height:1.5; }
.toc { background:#ffffff; border:1px solid #dbe4f3; border-radius:12px; padding:20px 22px;
  break-inside:avoid; margin-bottom:6px; box-shadow:0 3px 10px rgba(30,41,59,0.05); }
.toc-row { display:flex; align-items:center; gap:14px; padding:7px 0; }
.toc-row img { width:40px; height:40px; flex:none; }
.toc-t { font-size:15.5px; font-weight:600; color:#1e293b; }
.block-card { background:#ffffff; border:1px solid #dbe4f3; border-radius:12px; padding:18px 20px;
  margin-bottom:13px; break-inside:avoid; box-shadow:0 3px 10px rgba(30,41,59,0.05); }
.block-card.accent { border-left:4px solid #fbbf24; }
.block-title { font-family:'Montserrat','Liberation Sans',sans-serif; font-weight:800; font-size:17px;
  color:#1d4ed8; margin-bottom:10px; }
.block-card ul { margin:0; padding-left:20px; }
.block-card li { margin-bottom:8px; }
.tracker { width:100%; border-collapse:collapse; margin-top:12px; break-inside:avoid; }
.tracker th { background:#1d4ed8; color:#ffffff; font-family:'Montserrat','Liberation Sans',sans-serif;
  font-size:13px; padding:9px 10px; text-align:left; }
.tracker td { border:1px solid #dbe4f3; padding:12px 10px; font-size:14px; color:#94a3b8; height:20px; }
.tracker td:first-child { color:#1e293b; font-weight:600; }
.endline { margin-top:24px; padding-top:14px; border-top:2px solid #1d4ed8; color:#5b6b82;
  font-size:13.5px; letter-spacing:0.5px; }
.ending { width:720px; height:1020px; box-sizing:border-box; break-before:page; overflow:hidden;
  background:#1d4ed8; display:flex; flex-direction:column; justify-content:center; padding:60px;
  position:relative; }
.e-icon { width:88px; height:88px; margin-bottom:24px; background:#ffffff; border-radius:50%; padding:6px;
  box-sizing:border-box; }
.e-big { font-family:'Montserrat','Liberation Sans',sans-serif; font-weight:900; font-size:40px;
  line-height:1.15; color:#ffffff; max-width:520px; }
.e-sub { color:#fbbf24; font-family:'Montserrat','Liberation Sans',sans-serif; font-weight:800; font-size:14px;
  letter-spacing:2.5px; margin:28px 0 18px 0; text-transform:uppercase; }
.ns-card { background:rgba(255,255,255,0.12); border:1px solid rgba(255,255,255,0.35); border-radius:12px;
  padding:18px 20px; margin-bottom:12px; }
.ns-t { font-weight:700; font-size:16px; color:#ffffff; margin-bottom:5px; }
.ns-d { font-size:14.5px; color:#dbeafe; }
.e-foot { position:absolute; bottom:36px; left:60px; right:60px; display:flex; justify-content:space-between;
  color:#dbeafe; font-size:13.5px; border-top:1px solid rgba(255,255,255,0.35); padding-top:14px; }'''

VARIANTS = [
    ('вариант-1', CSS_V1, cover_v1, 'n', 'dark'),
    ('вариант-2', CSS_V2, cover_v2, 'nb', 'light'),
    ('вариант-3', CSS_V3, cover_v3, 'nb', 'light'),
]

for name, css, cover_fn, ipfx, tone in VARIANTS:
    day_prefix = ipfx
    html = f'''<!DOCTYPE html>
<html lang="ru"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(C.TITLE.replace(chr(10), ' '))} — магазин «Тройка»</title>
{FONTS}
<style>{css}</style></head><body>
{cover_fn()}
{main_content(day_prefix, tone == 'dark')}
{ending(ipfx)}
</body></html>'''
    d = os.path.join(BASE, name)
    os.makedirs(d, exist_ok=True)
    open(os.path.join(d, 'гайд.html'), 'w', encoding='utf-8').write(html)
    print('OK', name, len(html), 'chars')
