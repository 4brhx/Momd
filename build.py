#!/usr/bin/env python3
"""
يبني ملف index.html النهائي من ملفات المصدر في مجلد src/.

  python3 build.py

- src/shell.html      الهيكل الخارجي (React + محرّك القوالب) — لا تعدّله عادةً
- src/config.js       إعدادات الموقع: بوت تيليجرام، روابط التواصل (هذا الملف الذي تعدّله)
- src/logic.js        منطق الصفحات المشترك (الحركة، القائمة، نموذج الطلب)
- src/props.json      خصائص المحرّك (الحركة، الملمس...)
- src/pages/*.html    قالب كل صفحة
- src/partials/*.html أجزاء مشتركة تُدرج داخل الصفحات بـ <!--@include اسم-->
- src/assets/*.webp   الصور (تُضمَّن داخل الملف بصيغة base64)

العلامات الخاصة داخل قوالب الصفحات:
  <!--@helmet عنوان الصفحة-->   رأس الصفحة (العنوان والخطوط والأنماط)
  <!--@header-->                 الشريط العلوي مع تمييز الصفحة الحالية
  <!--@menu-->                   قائمة الهاتف
  <!--@footer-->                 التذييل
  <!--@chrome-->                 طبقة الملمس والمؤشر
  <!--@include name-->           محتوى src/partials/name.html
"""
import base64
import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(ROOT, 'src')
OUT = os.path.join(ROOT, 'index.html')

# ترتيب الصفحات في القائمة والتذييل. المفتاح = الرابط (#/key)
NAV = [
    ('home', 'الرئيسية'),
    ('services', 'الخدمات'),
    ('solutions', 'الحلول'),
    ('process', 'المنهجية والأسعار'),
    ('about', 'من نحن'),
    ('faq', 'الأسئلة الشائعة'),
]
CTA = ('booking', 'اطلب موعدًا')

IMAGES = {
    '@@kadash-wordmark-white@@': 'kadash-wordmark-white.webp',
    '@@kadash-lockup@@': 'kadash-lockup.webp',
    '@@kadash-symbol@@': 'kadash-symbol.webp',
}


def read(*p):
    with open(os.path.join(SRC, *p), encoding='utf-8') as f:
        return f.read()


def data_uri(name):
    with open(os.path.join(SRC, 'assets', name), 'rb') as f:
        return 'data:image/webp;base64,' + base64.b64encode(f.read()).decode()


def href(key):
    return '#/' if key == 'home' else '#/' + key


# ---------------------------------------------------------------- partials
def helmet(title):
    return read('partials', 'helmet.html').replace('%%TITLE%%', html.escape(title))


def header(active):
    links = []
    for key, label in NAV:
        if key == active:
            links.append(
                f'<a href="{href(key)}" aria-current="page" style="position:relative; color:#D91D26; font-weight:600; text-decoration:none; white-space:nowrap">{label}'
                '<span style="position:absolute; left:50%; bottom:-11px; width:6px; height:6px; margin-left:-3px; background:#D91D26; transform:rotate(45deg)"></span></a>')
        else:
            links.append(
                f'<a href="{href(key)}" style="color:#0B0707; text-decoration:none; white-space:nowrap; transition:color .2s" style-hover="color:#D91D26">{label}</a>')
    cta_key, cta_label = CTA
    on = cta_key == active
    cta_style = ('background:#0B0707; color:#fff' if on else 'background:#D91D26; color:#fff')
    cta = (f'<a href="{href(cta_key)}" data-magnet{" aria-current=\"page\"" if on else ""} style="display:inline-flex; align-items:center; gap:8px; padding:11px 22px; border-radius:999px; {cta_style}; '
           f'font-weight:600; text-decoration:none; white-space:nowrap; transition:background .2s, transform .3s cubic-bezier(.2,.7,.1,1)" style-hover="background:#0B0707; color:#fff">{cta_label}<span aria-hidden="true">←</span></a>')
    return read('partials', 'header.html').replace('%%LINKS%%', '\n        '.join(links)).replace('%%CTA%%', cta)


def menu(active):
    rows = []
    for key, label in NAV + [CTA]:
        color = '#0B0707' if key == active else '#fff'
        cur = ' aria-current="page"' if key == active else ''
        rows.append(
            '<div style="overflow:hidden; padding:0.2em 0 0.35em; margin-top:-0.2em; margin-bottom:-0.3em">'
            f'<a data-menu-link href="{href(key)}" onClick="{{{{ closeMenu }}}}"{cur} style="display:block; color:{color}; text-decoration:none; font-size:clamp(28px,7.4vw,50px); font-weight:700; line-height:1.25">{label}</a></div>')
    return read('partials', 'menu.html').replace('%%LINKS%%', '\n      '.join(rows))


def footer(active):
    links = []
    for key, label in NAV + [CTA]:
        links.append(
            f'<a href="{href(key)}" style="color:#fff; text-decoration:none; transition:color .2s" style-hover="color:#F5D3CF">{label}</a>')
    return read('partials', 'footer.html').replace('%%LINKS%%', '\n          '.join(links))


def expand(tpl, key):
    tpl = re.sub(r'<!--@helmet (.*?)-->', lambda m: helmet(m.group(1).strip()), tpl)
    tpl = tpl.replace('<!--@header-->', header(key))
    tpl = tpl.replace('<!--@menu-->', menu(key))
    tpl = tpl.replace('<!--@footer-->', footer(key))
    tpl = tpl.replace('<!--@chrome-->', read('partials', 'chrome.html'))
    for _ in range(3):  # partials may include partials
        tpl = re.sub(r'<!--@include ([\w-]+)-->', lambda m: read('partials', m.group(1) + '.html'), tpl)
    left = re.findall(r'<!--@[^>]*-->', tpl)
    if left:
        sys.exit(f'{key}: unknown marker(s) {left}')
    return tpl


def js_literal(obj):
    s = json.dumps(obj, ensure_ascii=False)
    # keep the inline <script> intact
    return s.replace('</', '<\\/').replace('<!--', '\\u003c!--')


def build():
    logic = read('logic.js')
    props = json.dumps(json.loads(read('props.json')), ensure_ascii=False)
    pages = {}
    order = [k for k, _ in NAV] + [CTA[0]]
    for key in order:
        if not os.path.exists(os.path.join(SRC, 'pages', key + '.html')):
            sys.exit(f'missing src/pages/{key}.html')
        tpl = expand(read('pages', key + '.html'), key)
        pages[key] = {'tpl': tpl}
    img = {k: data_uri(v) for k, v in IMAGES.items()}
    shell = read('shell.html')
    out = (shell
           .replace('__FAVICON__', data_uri('favicon.webp'))
           .replace('__CONFIG__', read('config.js').strip())
           .replace('__PAGES__', js_literal(pages))
           .replace('__SHARED__', js_literal({'logic': logic, 'props': props}))
           .replace('__IMG__', js_literal(img)))
    with open(OUT, 'w', encoding='utf-8') as f:
        f.write(out)
    print(f'index.html  {len(out.encode()) / 1024:.0f} KB  ·  {len(pages)} pages: {", ".join(order)}')


if __name__ == '__main__':
    build()
