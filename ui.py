from secrets import token_hex

import dominate
from dominate import svg as s
from dominate import tags as t
from flask import current_app, get_flashed_messages, request, session

from database import sql

CSS = """
*{box-sizing:border-box}body{margin:0;background:#f5f7f5;color:#122f33;font:16px/1.5 'Segoe UI',sans-serif}
main,nav{width:min(1060px,92%);margin:auto}main{padding:44px 0}
header{background:white;border-bottom:1px solid #dde6e3}nav,.row{display:flex;align-items:center;gap:16px;flex-wrap:wrap}
nav{padding:17px 0}nav a:first-child{margin-right:auto;font-size:23px;font-weight:800;letter-spacing:-1px;color:#113e40}
a{color:#00695e;text-decoration:none;font-weight:650}a:hover{text-decoration:underline}
section,article{padding:30px;background:white;border:1px solid #dfe7e3;border-radius:22px;margin-bottom:20px;overflow-wrap:anywhere}
.hero{background:#103e40;color:white;border:none;padding:38px;position:relative;overflow:hidden}
.hero p{color:#c5ddda;max-width:400px}.hero small{color:#baf087}.hero svg{display:block;margin:24px auto 0;width:100%;max-width:370px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,390px),1fr));gap:22px}
h1,h2,h3,p{margin:0 0 14px}h1{font-size:clamp(30px,4vw,46px);line-height:1.12;letter-spacing:-1.5px;margin-top:12px}
small,.tag{display:inline-block;font-weight:700;font-size:13px;letter-spacing:.5px;color:#067566}
p,time{color:#536969}.tag,.notice{background:#def4e8;padding:6px 12px;border-radius:12px}.notice{padding:16px;margin-bottom:18px}
label{display:block;font-size:14px;font-weight:650;margin:14px 0}
input,select,textarea{display:block;padding:12px;width:100%;margin-top:6px;border:1px solid #bbcfc9;border-radius:10px;font:inherit;font-weight:400;color:inherit;background:white}
button,.btn{display:inline-block;cursor:pointer;background:#007565;color:white;border:none;padding:12px 20px;border-radius:11px;font:inherit;font-weight:650}
button:hover,.btn:hover{filter:brightness(.93);text-decoration:none}.hero .btn{background:#c5f38e;color:#143e36}.hero .alt{background:white}
nav button,.muted{background:#ecf1ef;color:#375754}img{width:100%;max-height:310px;object-fit:contain;background:#eef3f1;border-radius:14px;margin:12px 0}
input[type=file]{font-size:0;padding:0;border:none}input[type=file]::file-selector-button{display:none}
label:has(input[type=file]){cursor:pointer;padding:14px;border:1px dashed teal;border-radius:10px}
label:has(input[type=file]:valid):after{content:"  ✓ Seçildi";color:teal}
article article{background:#f6faf7;padding:18px;margin-top:18px}.wide{width:100%;margin:12px 0}
@media(max-width:600px){main{padding:20px 0}section,article,.hero{padding:20px}nav{gap:10px;font-size:14px}.hero svg{max-height:170px}}
"""


CSS += """
summary{cursor:pointer;padding:10px 0;font-weight:600}
@media(display-mode:standalone){body{padding-bottom:env(safe-area-inset-bottom)}}
@media(max-width:700px){li{padding:6px 0}nav{display:grid;grid-template-columns:1fr 1fr;gap:5px 10px;padding:10px 0}
nav a{padding:6px 0}nav a:first-child{font-size:21px}nav form{grid-row:1;grid-column:2;justify-self:end}
nav button{padding:5px 12px}.hero svg{max-height:108px;margin:0 auto}.grid{gap:2px}
input,select,textarea{font-size:16px}.row>*{flex:1 1 auto;text-align:center}
section,article{min-width:0;margin-bottom:14px}.hero{padding:18px}
}
"""


def page(title):
    doc = dominate.document(title=title + " • KampüsBul", lang="tr")
    with doc.head:
        t.meta(charset="utf-8")
        t.meta(name="viewport", content="width=device-width, initial-scale=1")
        t.meta(name="theme-color", content="#103e40")
        t.link(rel="manifest", href="/uygulama.webmanifest")
        t.link(rel="apple-touch-icon", href="/simge/192.png")
        t.script(src="/mobil.js", defer=True)
        t.meta(name="apple-mobile-web-app-capable", content="yes")
        t.meta(name="apple-mobile-web-app-title", content="KampüsBul")
        t.style(CSS)
    with doc:
        with t.header(), t.nav():
            t.a("◎ KampüsBul", href="/")
            t.a("Kampüs panosu", href="/pano")
            if session.get("uid"):
                count = sql(
                    "SELECT COUNT(*) FROM alert WHERE owner=? AND seen=0",
                    session["uid"],
                ).fetchone()[0]
                t.a(
                    "Bildirimler" + (f" ({count})" if count else ""),
                    href="/bildirimler",
                )
                t.a("İlanlarım", href="/")
                t.a("Tüm ilanlar", href="/ilanlar")
                t.a("Talepler ve mesajlar", href="/mesajlar")
                with form("/cikis"):
                    t.button("Çıkış")
            else:
                t.a("Telefona yükle", href="/telefon")
        doc.area = t.main()
        with doc.area:
            if current_app.config.get("PHONE_DEMO"):
                t.div(
                    "Geçici demo • Yalnızca örnek ad, numara ve fotoğraf kullan.",
                    cls="notice",
                )
            for msg in get_flashed_messages():
                t.div(msg, cls="notice")
    return doc


def form(action="", upload=False):
    f = t.form(
        action=action or request.path,
        method="post",
        novalidate=True,
        enctype="multipart/form-data"
        if upload
        else "application/x-www-form-urlencoded",
    )
    with f:
        t.input_(
            type="hidden", name="csrf", value=session.setdefault("csrf", token_hex(24))
        )
    return f


def field(label, name, tip="text", **attrs):
    with t.label(label):
        if tip == "area":
            t.textarea(name=name, rows=3, **attrs)
        else:
            t.input_(name=name, type=tip, **attrs)


def art():
    with s.svg(viewBox="0 0 380 245", xmlns="http://www.w3.org/2000/svg"):
        s.circle(cx=190, cy=125, r=116, fill="#205758")
        s.path(
            d="M10 166 Q60 60 140 170 T365 65",
            fill="none",
            stroke="#95ceb7",
            stroke_dasharray="6 7",
            stroke_width=3,
        )
        with s.g(transform="rotate(-10 180 125)"):
            s.rect(
                x=145,
                y=20,
                width=58,
                height=60,
                rx=22,
                stroke="#ffbb65",
                stroke_width=12,
                fill="none",
            )
            s.rect(x=90, y=40, width=165, height=177, rx=52, fill="#ed9245")
            s.rect(x=101, y=40, width=155, height=169, rx=48, fill="#ffc273")
            s.rect(x=122, y=120, width=116, height=72, rx=20, fill="#fff2d8")
            s.path(d="M133 139 H226 M211 139 v13", stroke="#123e40", stroke_width=5)
            s.rect(x=159, y=68, width=38, height=27, rx=8, fill="#103e40")
        s.path(
            d="M281 175 l49 48",
            stroke="#b7ed88",
            stroke_width=21,
            stroke_linecap="round",
        )
        s.circle(
            cx=254,
            cy=144,
            r=49,
            stroke="#def8b9",
            stroke_width=10,
            fill="#7fd9c4",
            fill_opacity=".65",
        )
        s.path(
            d="M230 135 Q236 119 250 118 M54 40 v36 M36 58 h36 M316 20 v24 M304 32 h24",
            stroke="white",
            stroke_width=6,
            stroke_linecap="round",
        )


def value(name, maximum=80, minimum=1):
    v = request.form.get(name, "").strip()
    if not minimum <= len(v) <= maximum:
        raise ValueError("Alanları belirtilen uzunlukta doldurun.")
    return v
