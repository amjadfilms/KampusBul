"""Mobil uygulama, izinli bildirimler ve geri alınabilir kampüs duyuruları."""

import base64
import json
import os
import secrets
from io import BytesIO
from pathlib import Path
from urllib.parse import urlencode, urlsplit

import qrcode
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from flask import (
    Blueprint,
    abort,
    current_app,
    g,
    redirect,
    request,
    send_file,
)
from py_vapid import Vapid
from pywebpush import webpush

from database import one, sql
from social import story
from ui import form, page, t

mobile = Blueprint("mobile", __name__)
ROOT = Path(__file__).parent
ZONES = ("Kampüs", "Kütüphane", "Kantin", "Bahçe", "Derslikler", "Spor alanı", "Durak")
OPEN = {
    "mobile.phone",
    "mobile.instagram_card",
    "mobile.board",
    "mobile.detail",
    "mobile.manifest",
    "mobile.script",
    "mobile.icon",
    "mobile.qr",
}
KEY = Vapid.from_file(str(ROOT / ".vapid.pem"))
PUBLIC = (
    base64.urlsafe_b64encode(
        KEY.public_key.public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
    )
    .decode()
    .rstrip("=")
)
ORIGIN = os.getenv("KAMPUS_URL", "").rstrip("/")
if ORIGIN and (
    not ORIGIN.startswith("https://")
    or urlsplit(ORIGIN).path
    or not urlsplit(ORIGIN).hostname
):
    raise ValueError("KAMPUS_URL bir HTTPS adresi olmalı.")


@mobile.get("/uygulama.webmanifest")
def manifest():
    return (
        {
            "name": "KampüsBul • Kayıp Eşya",
            "short_name": "KampüsBul",
            "lang": "tr",
            "id": "/",
            "start_url": "/",
            "scope": "/",
            "display": "standalone",
            "background_color": "#f5f7f5",
            "theme_color": "#103e40",
            "icons": [
                {"src": f"/simge/{n}.png", "type": "image/png", "sizes": f"{n}x{n}"}
                for n in (192, 512)
            ],
        },
        200,
        {"Content-Type": "application/manifest+json"},
    )


@mobile.get("/simge/<int:n>.png")
def icon(n):
    if n not in (192, 512):
        abort(404)
    return send_file(ROOT / "mobil" / f"{n}.png")


@mobile.get("/mobil.js")
def script():
    return send_file(ROOT / "mobil" / "mobil.js", mimetype="text/javascript")


def settings():
    with t.section():
        t.small("MOBİL UYGULAMA")
        t.h2("KampüsBul cebinde")
        t.p(
            "Tarayıcı menüsünden “Ana ekrana ekle” seçeneğini kullan. iPhone’da önce Paylaş menüsünü aç, ardından uygulamayı ana ekrandan başlat."
        )
        t.button("Uygulamayı yükle", id="install", hidden=True)
        if g.uid:
            t.p(
                "Eşleşme, talep ve mesajlar için bu cihazda bildirim al. Kilit ekranında kişisel bilgi gösterilmez."
            )
            with t.div(cls="row"):
                t.button("Bildirimleri aç", id="push", data_key=PUBLIC)
                t.button("Bu cihazda kapat", id="disable", cls="muted")
            t.p("", id="status", role="status")
            with form("/bildirim-dene"):
                t.button("Deneme bildirimi gönder", cls="muted")
        if not ORIGIN:
            t.p(
                "Yerel önizleme • Telefondan erişim ve dış paylaşım için herkese açık HTTPS adresi gerekir."
            )


def notify(uid, body, destination="/mesajlar"):
    sql(
        "INSERT INTO alert(owner,body,destination) VALUES(?,?,?)",
        uid,
        body,
        destination,
    )
    g.setdefault("pending_push", set()).add(uid)


def send_notifications():
    g.db.commit()
    for uid in g.pop("pending_push", set()):
        for row in list(sql("SELECT * FROM device WHERE owner=?", uid)):
            try:
                webpush(
                    subscription_info=json.loads(row["data"]),
                    data="KampüsBul’da yeni bir bildirimin var.",
                    vapid_private_key=KEY,
                    vapid_claims={
                        "sub": os.getenv(
                            "KAMPUS_CONTACT", ORIGIN or "https://localhost"
                        )
                    },
                    timeout=3,
                    ttl=900,
                )
            except Exception as error:  # noqa: BLE001 - Bildirim hatası kaydedilmiş işlemi bozmamalı.
                if getattr(getattr(error, "response", None), "status_code", 0) in (
                    404,
                    410,
                ):
                    sql(
                        "DELETE FROM device WHERE endpoint=? AND owner=?",
                        row["endpoint"],
                        uid,
                    )
                else:
                    current_app.logger.warning(
                        "Anlık bildirim iletilemedi. Bildirim kutusunda saklandı."
                    )
    g.db.commit()


@mobile.post("/cihaz")
def device():
    raw = request.form.get("subscription", "")
    if len(raw) > 4096:
        abort(400)
    try:
        sub = json.loads(raw)
        endpoint = sub["endpoint"]
        url = urlsplit(endpoint)
        if (
            url.scheme != "https"
            or url.netloc
            not in {
                "fcm.googleapis.com",
                "updates.push.services.mozilla.com",
                "web.push.apple.com",
                "wns2-pn1p.notify.windows.com",
            }
            or not url.path
        ):
            abort(400)
        for key in ("p256dh", "auth"):
            if not isinstance(sub["keys"][key], str) or not sub["keys"][key]:
                abort(400)
    except (TypeError, KeyError, ValueError, AttributeError):
        abort(400)
    if request.form.get("remove"):
        sql("DELETE FROM device WHERE endpoint=? AND owner=?", endpoint, g.uid)
    else:
        sql(
            "INSERT OR REPLACE INTO device(endpoint,owner,data) VALUES(?,?,?)",
            endpoint,
            g.uid,
            raw,
        )
    g.db.commit()
    return "", 204


@mobile.get("/bildirimler")
def alerts():
    rows = list(
        sql("SELECT * FROM alert WHERE owner=? ORDER BY id DESC LIMIT 80", g.uid)
    )
    doc = page("Bildirimler")
    with doc.area:
        t.h2("Bildirimler")
        if not rows:
            t.p("Henüz bildirim yok.")
        for x in rows:
            with t.article():
                t.small(("Yeni • " if not x["seen"] else "") + x["stamp"])
                t.h3(x["body"])
                t.a("İncele →", href=x["destination"])
        if any(not x["seen"] for x in rows):
            with form("/okundu"):
                t.button("Tümünü okundu işaretle")
        settings()
    return str(doc)


@mobile.post("/okundu")
def read_all():
    sql("UPDATE alert SET seen=1 WHERE owner=?", g.uid)
    g.db.commit()
    return redirect("/bildirimler")


def sharing(x):
    linked = sql("SELECT token FROM announcement WHERE item=?", x["id"]).fetchone()
    with t.details():
        t.summary("Kampüs panosu ve paylaşım")
        with form(f"/duyuru/{x['id']}"):
            if linked:
                t.a("Duyuruyu görüntüle ve paylaş →", href="/d/" + linked["token"])
                t.p("Yayından kaldırınca eski bağlantı kapanır.")
                t.button("Yayından kaldır", name="mode", value="off", cls="muted")
            else:
                t.p(
                    "Herkes yalnızca ilan türünü, kategoriyi, günü ve seçtiğin bölgeyi görebilir. Fotoğrafın ve açıklaman paylaşılmaz."
                )
                with t.label("Genel bölge"), t.select(name="zone"):
                    for z in ZONES:
                        t.option(z)
                t.button("Herkese açık panoda yayımla", name="mode", value="on")


@mobile.post("/duyuru/<int:i>")
def publish(i):
    sql("BEGIN IMMEDIATE")
    if not sql(
        "SELECT 1 FROM item WHERE id=? AND owner=? AND closed=0", i, g.uid
    ).fetchone():
        abort(403)
    if request.form.get("mode") == "off":
        sql("DELETE FROM announcement WHERE item=?", i)
        g.db.commit()
        return redirect("/")
    zone = request.form.get("zone")
    if request.form.get("mode") != "on" or zone not in ZONES:
        abort(400)
    sql(
        "INSERT OR IGNORE INTO announcement(item,token,zone) VALUES(?,?,?)",
        i,
        secrets.token_urlsafe(20),
        zone,
    )
    token = one("SELECT token FROM announcement WHERE item=?", i)["token"]
    g.db.commit()
    return redirect("/d/" + token)


FEED = """SELECT a.token,a.zone,i.kind,i.category,substr(i.stamp,1,10) AS day
FROM announcement a JOIN item i ON i.id=a.item WHERE i.closed=0"""


def title(x):
    return ("Kayıp" if x["kind"] == "kayip" else "Bulundu") + " • " + x["category"]


def caption(x):
    return x["zone"] + " · " + ".".join(reversed(x["day"].split("-")))


@mobile.get("/pano")
def board():
    doc = page("Kampüs panosu")
    with doc.area:
        with t.section(cls="hero"):
            t.small("HERKESE AÇIK")
            t.h1("Kampüs panosu")
            t.p(
                "Bir eşya mı gördün? Duyuruyu paylaş veya öğrenci hesabınla bildirimde bulun."
            )
            if not g.uid:
                t.a("Öğrenci girişi", href="/giris", cls="btn")
        rows = list(sql(FEED + " ORDER BY a.rowid DESC LIMIT 100"))
        if not rows:
            t.p("Şu anda herkese açık duyuru yok.")
        with t.div(cls="grid"):
            for x in rows:
                with t.article():
                    t.h2(title(x))
                    t.p(caption(x))
                    t.a("Ayrıntılar ve paylaşım →", href="/d/" + x["token"])
        settings()
    return str(doc)


@mobile.get("/karekod/<token>")
def qr(token):
    one(FEED + " AND a.token=?", token)
    if not ORIGIN:
        abort(404)
    buf = BytesIO()
    qrcode.make(ORIGIN + "/d/" + token).save(buf, format="PNG")
    buf.seek(0)
    return send_file(buf, mimetype="image/png")


@mobile.get("/d/<token>")
def detail(token):
    x = one(FEED + " AND a.token=?", token)
    doc = page(title(x))
    url = ORIGIN + "/d/" + token
    text = title(x) + " • " + caption(x)
    with doc.head:
        t.meta(name="robots", content="noindex")
        t.meta(property="og:title", content=title(x) + " | KampüsBul")
        t.meta(property="og:description", content=caption(x))
        if ORIGIN:
            t.meta(property="og:url", content=url)
    with doc.area:
        with t.section(cls="hero"):
            t.small("KAMPÜS DUYURUSU")
            t.h1(title(x))
            t.p(caption(x))
            if g.uid:
                found = x["kind"] == "kayip"
                t.a(
                    "Bu eşyayı buldum" if found else "Eşyamı kaybettim",
                    href="/yeni/" + ("buluntu" if found else "kayip"),
                    cls="btn",
                )
            else:
                t.a("Giriş yap ve devam et", href="/giris?duyuru=" + token, cls="btn")
        with t.section():
            t.h2("Duyuruyu paylaş")
            t.p(
                "Sahiplik kanıtı ve mesajlar yalnızca ilgili öğrenciler arasında kalır."
            )
            if ORIGIN:
                t.a(
                    "Instagram hikâyesini indir",
                    href="/hikaye/" + token + ".png",
                    cls="btn",
                )
                t.p(
                    "Instagram’da görseli hikâyene ekle. Bağlantı etiketi için aşağıdaki adresi kopyala. Görsel kendi başına tıklanabilir değildir."
                )
                t.input_(
                    value=url,
                    readonly=True,
                    aria_label="Duyuru bağlantısı",
                    id="share-url",
                )
                t.button("Bağlantıyı kopyala", id="copy-link", cls="muted")
                with t.div(cls="row"):
                    t.button(
                        "Telefonda paylaş", id="share", data_url=url, data_text=text
                    )
                    for label, base, params in [
                        ("WhatsApp", "https://wa.me/", {"text": text + " " + url}),
                        (
                            "X",
                            "https://twitter.com/intent/tweet",
                            {"text": text, "url": url},
                        ),
                        (
                            "Facebook",
                            "https://www.facebook.com/sharer/sharer.php",
                            {"u": url},
                        ),
                    ]:
                        t.a(
                            label,
                            href=base + "?" + urlencode(params),
                            target="_blank",
                            rel="noopener noreferrer",
                        )
                t.img(
                    src="/karekod/" + token,
                    alt="Duyuru bağlantısının karekodu",
                    style="max-width:180px",
                )
            else:
                t.p(
                    "Yerel önizleme. Bu bağlantı yalnızca bu bilgisayarda açılır. HTTPS adresi bağlanınca sosyal paylaşım ve karekod açılır.",
                    cls="notice",
                )
                t.a("Yerel duyuru bağlantısı", href=url)
            t.a("Tüm duyurular →", href="/pano")
    return str(doc)


@mobile.get("/telefon")
def phone():
    doc = page("Telefona yükle")
    with doc.area:
        with t.section(cls="hero"):
            t.small("KAMPÜSBUL  /  iPHONE")
            t.h1("Kampüs cebinde.")
            t.p("Kayıp eşyan için ilan ver. Benzer ilan çıkınca haberin olsun.")
            with t.div(cls="row"):
                t.a("Hesap oluştur", href="/kayit", cls="btn")
                t.a("Giriş yap", href="/giris", cls="btn alt")
        with t.section():
            t.h2("Ana ekrana ekle")
            with t.ol():
                t.li("Bu sayfayı iPhone’da Safari ile aç.")
                t.li("Paylaş düğmesine dokun ve Ana Ekrana Ekle’yi seç.")
                t.li("Varsa Web Uygulaması Olarak Aç seçeneğini aç ve Ekle’ye dokun.")
                t.li(
                    "KampüsBul simgesini aç. Giriş yaptıktan sonra Bildirimler → Bildirimleri aç adımını izle."
                )
            t.a("Kampüs panosuna git →", href="/pano")
    return str(doc)


@mobile.get("/hikaye/<token>.png")
def instagram_card(token):
    x = one(FEED + " AND a.token=?", token)
    if not ORIGIN:
        abort(404)
    return send_file(
        story(
            ORIGIN + "/d/" + token,
            x["category"],
            x["zone"],
            ".".join(reversed(x["day"].split("-"))),
            x["kind"] == "kayip",
        ),
        mimetype="image/png",
        as_attachment=True,
        download_name="KampusBul-Hikaye.png",
    )


@mobile.post("/bildirim-dene")
def trial():
    if sql("SELECT 1 FROM device WHERE owner=?", g.uid).fetchone():
        notify(g.uid, "Deneme bildirimi oluşturuldu.", "/bildirimler")
        send_notifications()
    else:
        from flask import flash

        flash("Önce bu cihazda bildirimleri aç.")
    return redirect("/bildirimler")
