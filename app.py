import re
import secrets
from datetime import datetime
from pathlib import Path

from flask import Flask, Response, abort, flash, g, redirect, request, session
from werkzeug.exceptions import HTTPException

import vision
from auth import accounts
from database import close, connect, one, sql
from matching import photo, rank
from mobile import OPEN, ORIGIN, mobile, notify, send_notifications, sharing
from ui import field, form, page, t, value

app = Flask(__name__, static_folder=None)
app.config.update(
    SECRET_KEY=secrets.token_bytes(32),
    SESSION_COOKIE_SECURE=bool(ORIGIN),
    MAX_CONTENT_LENGTH=6 * 1024**2,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_NAME="kampus_demo",
    DATABASE=Path(__file__).with_name("kampus.db"),
)
categories = [
    "Çanta",
    "Cüzdan",
    "Anahtar",
    "Telefon",
    "Kulaklık",
    "Bilgisayar",
    "Kart",
    "Kitap ve defter",
    "Giyim",
    "Gözlük",
    "Saat",
    "Şişe ve termos",
    "Diğer",
]
columns = "id,owner,kind,title,category,color,place,stamp,detail,hist,visual,closed"


def item(i):
    return one("SELECT " + columns + " FROM item WHERE id=?", i)


app.register_blueprint(accounts)
app.register_blueprint(mobile)
app.before_request(connect)
app.teardown_request(close)


@app.before_request
def setup():
    g.uid = session.get("uid")
    if request.method == "POST" and not secrets.compare_digest(
        request.form.get("csrf", "").encode(), session.get("csrf", "-").encode()
    ):
        abort(403)
    if request.endpoint in OPEN:
        return
    if not g.uid and request.path not in ("/giris", "/kayit"):
        return redirect("/giris")


@app.after_request
def secure(response):
    response.headers.update(
        {
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "X-Content-Type-Options": "nosniff",
            "Content-Security-Policy": "default-src 'self'; style-src 'unsafe-inline'; frame-ancestors 'none'; form-action 'self'",
        }
    )
    return response


@app.errorhandler(HTTPException)
def error(e):
    doc = page("Uyarı")
    with doc.area:
        t.h2(
            {
                413: "Dosya çok büyük. 5 MB altında bir fotoğraf seçin.",
                403: "Erişim reddedildi veya oturum süresi doldu.",
            }.get(e.code, "İşlem gerçekleştirilemedi.")
        )
        t.a("Ana sayfa", href="/")
    return str(doc), e.code


def public(name, maximum=80, minimum=1):
    v = value(name, maximum, minimum)
    if (
        "@" in v
        or re.search(r"(?:\d[\s.()+-]*){7}", v)
        or one("SELECT num FROM student WHERE id=?", g.uid)["num"] in v
    ):
        raise ValueError("Öğrenci numarası veya iletişim bilgisi paylaşmayın.")
    return v


@app.errorhandler(ValueError)
def invalid(e):
    flash(str(e))
    return redirect(
        request.path
        if request.path.startswith(("/yeni/", "/giris", "/kayit", "/mesajlar"))
        else "/"
    )


@app.route("/yeni/<kind>", methods=["GET", "POST"])
def new(kind):
    if kind not in ("kayip", "buluntu"):
        abort(404)
    found = kind == "buluntu"
    title = "Eşya buldum" if found else "Eşyamı kaybettim"
    if request.method == "POST":
        stamp = value("stamp")
        try:
            date = datetime.strptime(stamp, "%d.%m.%Y %H:%M")
        except ValueError:
            raise ValueError("Tarih ve saati GG.AA.YYYY SS:DD biçiminde girin.")
        if date > datetime.now():
            raise ValueError("Gelecekte bir tarih seçilemez.")
        category = value("category")
        if category not in categories:
            abort(400)
        image, hist = photo(request.files.get("image"))
        if found and not image:
            raise ValueError("Bulunan eşyanın fotoğrafını ekleyin.")
        created = sql(
            """INSERT INTO item(owner,kind,title,category,color,place,stamp,detail,image,hist,visual)
               VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
            g.uid,
            kind,
            public("title"),
            category,
            public("color"),
            public("place"),
            date.isoformat(),
            public("detail", 600, 5),
            image,
            hist,
            vision.encode(image),
        )
        added = item(created.lastrowid)
        candidates = sql(
            "SELECT "
            + columns
            + " FROM item WHERE closed=0 AND owner!=? AND category=? AND kind!=?",
            g.uid,
            category,
            kind,
        )
        matches = rank(added, list(candidates))
        if matches:
            notify(g.uid, "Yeni ilanına benzeyen bir eşya var.", "/")
            for uid in {x["owner"] for _, _, x in matches}:
                notify(uid, "İlanına benzer yeni bir eşya bildirildi.", "/")
        send_notifications()
        flash("İlanın yayımlandı. Benzer ilanlar aşağıda gösterilir.")
        return redirect("/")
    doc = page(title)
    with doc.area, t.section(), form(upload=True):
        t.h2(title)
        t.p(
            "İlanı tüm üyeler görebilir. Fotoğrafta kişisel bilgileri kapat. Sahiplik kanıtı için bir ayrıntıyı gizli tut."
        )
        field("Eşya adı", "title", maxlength=80, placeholder="Örn. Siyah sırt çantası")
        with t.label("Kategori"), t.select(name="category"):
            for c in categories:
                t.option(c)
        field("Renk", "color", maxlength=80)
        field(
            "Kampüste nerede?",
            "place",
            maxlength=80,
            placeholder="Örn. Merkez kütüphane",
        )
        field(
            "Bulunduğu tarih ve saat" if found else "Tahmini kayıp tarihi ve saati",
            "stamp",
            value=datetime.now().strftime("%d.%m.%Y %H:%M"),
        )
        field("Açıklama (5–600 karakter)", "detail", "area", maxlength=600)
        field(
            "＋ Fotoğraf ekle • "
            + ("Zorunlu" if found else "İsteğe bağlı, benzer bir görsel olabilir")
            + " • JPG, PNG, WebP • 5 MB",
            "image",
            "file",
            accept="image/jpeg,image/png,image/webp",
            required=True,
        )
        t.button("Yayımla ve eşleşmeleri bul")
    return str(doc)


@app.get("/resim/<int:i>")
def picture(i):
    return Response(
        one("SELECT image FROM item WHERE id=? AND closed=0", i)["image"],
        mimetype="image/jpeg",
    )


def card(x):
    t.span("Kayıp" if x["kind"] == "kayip" else "Buluntu", cls="tag")
    t.h3(x["title"])
    t.p(
        " · ".join(
            [
                x["category"],
                x["color"],
                x["place"],
                datetime.fromisoformat(x["stamp"]).strftime("%d.%m.%Y %H:%M"),
            ]
        )
    )
    if x["hist"]:
        t.img(src="/resim/" + str(x["id"]), alt="Eşya fotoğrafı")
        label = vision.predict(x["visual"])
        t.div(
            "CLIP • Tahmini eşya: " + label
            if label
            else "CLIP • Eşya türü belirsiz. Fotoğraf benzerliği yine de hesaplanır.",
            cls="notice",
        )
    t.p(x["detail"])


def propose(lost, found):
    existing = sql(
        "SELECT state FROM claim WHERE lost=? AND found=?", lost, found
    ).fetchone()
    if existing:
        t.a("Talep: " + existing["state"], href="/mesajlar")
    else:
        with t.details():
            t.summary("Bu benim eşyam • Sahiplik talebi gönder")
            with form(f"/talep/{lost}/{found}"):
                field(
                    "İlanda görünmeyen bir özelliği belirt (10–400 karakter). Kimlik veya parola paylaşma.",
                    "proof",
                    "area",
                    maxlength=400,
                )
                t.button("Kanıtı bulana gönder")


@app.get("/")
@app.get("/ilanlar")
def home():
    browse = request.path != "/"
    mine = list(
        sql(
            "SELECT "
            + columns
            + " FROM item WHERE owner=? AND closed=0 ORDER BY id DESC",
            g.uid,
        )
    )
    others = list(
        sql(
            "SELECT "
            + columns
            + " FROM item WHERE owner!=? AND closed=0 ORDER BY id DESC",
            g.uid,
        )
    )
    doc = page("Tüm ilanlar" if browse else "İlanlarım")
    with doc.area:
        with t.section(cls="hero"):
            t.small("KAMPÜSBUL  /  ÖĞRENCİ PANELİ")
            t.h1("Tüm ilanlar" if browse else "Kampüste ne arıyorsun?")
            with t.div(cls="row"):
                t.a("＋ Eşyamı kaybettim", href="/yeni/kayip", cls="btn")
                t.a("＋ Eşya buldum", href="/yeni/buluntu", cls="btn alt")
        if browse:
            with t.div(cls="grid"):
                for x in others:
                    with t.article():
                        card(x)
                        if x["kind"] == "buluntu":
                            eligible = [m for m in mine if m["kind"] == "kayip"]
                            if not eligible:
                                t.a(
                                    "Talep için kayıp ilanı oluştur", href="/yeni/kayip"
                                )
                            for m in eligible:
                                t.small("Kayıp ilanın: " + m["title"])
                                propose(m["id"], x["id"])
                if not others:
                    t.p("Diğer öğrencilerin henüz açık ilanı yok.")
        else:
            pending = sql(
                "SELECT COUNT(*) FROM claim JOIN item ON found=item.id WHERE owner=? AND state='Bekliyor'",
                g.uid,
            ).fetchone()[0]
            if pending:
                t.a(
                    f"İncelemen gereken {pending} talep var →",
                    href="/mesajlar",
                    cls="notice",
                )
            t.h2(f"Açık ilanlarım ({len(mine)})")
            if not mine:
                with t.section():
                    t.h3("Henüz bir ilanın yok.")
                    t.p(
                        "İlk ilanını eklediğinde sistem benzer kayıtları her iki taraf için de arar."
                    )
                    t.a("Diğer öğrencilerin ilanlarına bak →", href="/ilanlar")
            if any(m["kind"] == "kayip" for m in mine) and any(
                m["kind"] == "buluntu" for m in mine
            ):
                t.p(
                    "Aynı hesaptaki ilanlar birbiriyle eşleştirilmez. Denemek için ikinci bir öğrenci hesabı kullan.",
                    cls="notice",
                )
            for m in mine:
                with t.section(), t.div(cls="grid"):
                    with t.div():
                        card(m)
                        sharing(m)
                        with t.details():
                            t.summary("İlanı kapat")
                            with form("/kapat/" + str(m["id"])):
                                t.p("İlan kaldırılır ve ilişkili görüşmeler kapanır.")
                                t.button("Kapatmayı onayla", cls="muted")
                    with t.div():
                        t.h3("Akıllı eşleşmeler")
                        matches = rank(m, others)
                        if not matches:
                            t.p(
                                "Henüz benzer ilan yok. Yeni ilanlar geldikçe bu sayfayı yenile."
                            )
                        for score, why, x in matches:
                            with t.article():
                                t.small(f"Benzerlik {score}/100 • " + why)
                                card(x)
                                if m["kind"] == "kayip":
                                    propose(m["id"], x["id"])
                                else:
                                    t.p(
                                        "Kayıp ilanının sahibi de bu eşleşmeyi görebilir ve kanıt gönderebilir."
                                    )
    return str(doc)


@app.post("/talep/<int:lost>/<int:found>")
def claim(lost, found):
    sql("BEGIN IMMEDIATE")
    a, b = item(lost), item(found)
    if (
        a["owner"] != g.uid
        or b["owner"] == g.uid
        or a["kind"] != "kayip"
        or b["kind"] != "buluntu"
        or a["closed"]
        or b["closed"]
    ):
        abort(403)
    created = sql(
        "INSERT OR IGNORE INTO claim(lost,found,proof) VALUES(?,?,?)",
        lost,
        found,
        public("proof", 400, 10),
    )
    if created.rowcount:
        notify(b["owner"], "Yeni sahiplik talebi geldi.")
    send_notifications()
    return redirect("/mesajlar")


def finish(i):
    sql("DELETE FROM announcement WHERE item=?", i)
    sql("UPDATE item SET closed=1,image=NULL,hist=NULL,visual=NULL WHERE id=?", i)
    sql(
        "UPDATE claim SET state='Kapandı' WHERE (lost=? OR found=?) AND state IN ('Bekliyor','Onaylandı')",
        i,
        i,
    )


@app.post("/kapat/<int:i>")
def remove(i):
    sql("BEGIN IMMEDIATE")
    if item(i)["owner"] != g.uid:
        abort(403)
    finish(i)
    g.db.commit()
    return redirect("/")


@app.route("/mesajlar", methods=["GET", "POST"])
def inbox():
    if request.method == "POST":
        sql("BEGIN IMMEDIATE")
        c = one("SELECT * FROM claim WHERE id=?", value("room"))
        a, b = item(c["lost"]), item(c["found"])
        action = value("action")
        if g.uid not in (a["owner"], b["owner"]) or a["closed"] or b["closed"]:
            abort(403)
        if (
            action in ("Onaylandı", "Reddedildi")
            and g.uid == b["owner"]
            and c["state"] == "Bekliyor"
        ):
            sql("UPDATE claim SET state=? WHERE id=?", action, c["id"])
        elif action == "send" and c["state"] == "Onaylandı":
            sql(
                "INSERT INTO message(room,sender,body) VALUES(?,?,?)",
                c["id"],
                g.uid,
                public("body", 800),
            )
        elif action == "done" and c["state"] == "Onaylandı" and g.uid == a["owner"]:
            finish(a["id"])
            finish(b["id"])
            sql("UPDATE claim SET state='Teslim edildi' WHERE id=?", c["id"])
        else:
            abort(403)
        recipient = b["owner"] if g.uid == a["owner"] else a["owner"]
        notify(
            recipient,
            {"send": "Yeni mesajın var.", "done": "Eşya teslim edildi."}.get(
                action, "Sahiplik talebin yanıtlandı."
            ),
        )
        send_notifications()
        return redirect("/mesajlar")
    doc = page("Talepler ve mesajlar")
    rooms = list(
        sql(
            """SELECT c.* FROM claim c JOIN item a ON a.id=c.lost JOIN item b ON b.id=c.found
        WHERE a.owner=? OR b.owner=? ORDER BY c.id DESC""",
            g.uid,
            g.uid,
        )
    )
    with doc.area:
        t.h2("Talepler ve mesajlar")
        t.p(
            "Yeni mesajları görmek için sayfayı yenile. İletişim bilgilerini paylaşma. Teslim için kampüsteki güvenlik noktasını tercih et."
        )
        if not rooms:
            t.p("Henüz talep yok.")
        for c in rooms:
            a, b = item(c["lost"]), item(c["found"])
            finder = g.uid == b["owner"]
            with t.section():
                t.span(c["state"], cls="tag")
                t.h3(a["title"] + " ↔ " + b["title"])
                t.small("Gelen kanıt" if finder else "Gönderdiğin kanıt")
                t.p(c["proof"])
                for msg in sql(
                    "SELECT * FROM message WHERE room=? ORDER BY id", c["id"]
                ):
                    t.small(
                        ("Sen" if msg["sender"] == g.uid else "Diğer öğrenci")
                        + " · "
                        + msg["sent"]
                    )
                    t.p(msg["body"])
                with form():
                    t.input_(type="hidden", name="room", value=c["id"])
                    if finder and c["state"] == "Bekliyor":
                        with t.div(cls="row"):
                            t.button(
                                "Onayla ve sohbeti aç", name="action", value="Onaylandı"
                            )
                            t.button(
                                "Reddet", name="action", value="Reddedildi", cls="muted"
                            )
                    if c["state"] == "Onaylandı":
                        field("Mesajın", "body", "area", maxlength=800)
                        t.button("Gönder", name="action", value="send")
                        if not finder:
                            with t.details():
                                t.summary("Teslimi tamamla")
                                t.button(
                                    "Eşyamı aldım, iki ilanı kapat",
                                    name="action",
                                    value="done",
                                    cls="muted",
                                )
    return str(doc)


if __name__ == "__main__":
    from waitress import serve

    print("KampusBul - http://127.0.0.1:5051", flush=True)
    serve(app, host="127.0.0.1", port=5051)
