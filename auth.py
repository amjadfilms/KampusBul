"""Hesap oluşturma, giriş ve çıkış işlemleri."""

import re
import sqlite3

from flask import Blueprint, g, redirect, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from database import sql
from ui import art, field, form, page, t, value

accounts = Blueprint("accounts", __name__)


@accounts.route("/giris", methods=["GET", "POST"])
@accounts.route("/kayit", methods=["GET", "POST"])
def auth():
    token = request.args.get("duyuru", "")
    if re.fullmatch(r"[A-Za-z0-9_-]{27}", token):
        session["duyuru"] = token
    register = request.path == "/kayit"
    title = "Hesap oluştur" if register else "Giriş yap"
    if request.method == "POST":
        num = value("num", 16, 4)
        pw = request.form.get("pw", "")
        if not re.fullmatch("[0-9]{4,16}", num) or not 8 <= len(pw) <= 128:
            raise ValueError(
                "Öğrenci numarası 4–16 rakam, parola 8–128 karakter olmalı."
            )
        # Kayıt sırasında yalnızca parolanın tuzlu özeti saklanır.
        if register:
            try:
                sql(
                    "INSERT INTO student(num,fullname,pw) VALUES(?,?,?)",
                    num,
                    value("fullname", 80, 3),
                    generate_password_hash(pw),
                )
                g.db.commit()
            except sqlite3.IntegrityError:
                raise ValueError("Bu numarayla kayıt oluşturulamadı.")
        # Hem yeni kayıt hem de tekrar giriş için aynı doğrulama yapılır.
        user = sql("SELECT * FROM student WHERE num=?", num).fetchone()
        if not user or not check_password_hash(user["pw"], pw):
            raise ValueError("Öğrenci numarası veya parola hatalı.")
        # Önceki oturumu temizle ve hesap kimliğini sakla.
        token = session.get("duyuru")
        session.clear()
        session["uid"] = user["id"]
        return redirect("/d/" + token if token else "/")
    doc = page(title)
    with doc.area, t.div(cls="grid"):
        with t.section(cls="hero"):
            t.small("KAMPÜSBUL   /   ÖĞRENCİ PORTALI")
            t.h1("Kaybolan eşyalar sahiplerine dönsün.")
            t.p(
                "İlan ver, benzer eşyaları keşfet ve kişisel bilgilerini paylaşmadan mesajlaş."
            )
            art()
        with t.section():
            t.h2("Hesap oluştur" if register else "Tekrar hoş geldin")
            t.p("Öğrenci bilgilerini girerek devam et.")
            with form():
                if register:
                    field("Ad soyad", "fullname", maxlength=80)
                field(
                    "Öğrenci numarası",
                    "num",
                    inputmode="numeric",
                    placeholder="4–16 rakam",
                )
                field("Parola", "pw", "password", placeholder="En az 8 karakter")
                t.button(title, cls="wide")
            t.a(
                "Hesabın var mı? Giriş yap"
                if register
                else "İlk kez mi buradasın? Hesap oluştur",
                href="/giris" if register else "/kayit",
            )
            t.hr()
            t.p(
                "Adın ve öğrenci numaran diğer öğrencilere gösterilmez. Deneme sürümünde üniversite kaydı doğrulanmaz."
            )
    return str(doc)


@accounts.post("/cikis")
def logout():
    session.clear()
    return redirect("/")
