import sqlite3

from app import app
from tests.support import WebTest


class Accounts(WebTest):
    def test_account(self):
        c = app.test_client()

        def post(path, **data):
            c.get("/giris")
            with c.session_transaction() as session:
                data["csrf"] = session["csrf"]
            return c.post(path, data=data, follow_redirects=True)

        data = {"num": "123456", "fullname": "Deneme Hesabı", "pw": "deneme1234"}
        self.assertIn("İlanlarım", post("/kayit", **data).text)
        db = sqlite3.connect(app.config["DATABASE"])
        try:
            stored = db.execute("SELECT pw FROM student").fetchone()[0]
            self.assertNotEqual(stored, data["pw"])
        finally:
            db.close()
        post("/cikis")
        self.assertEqual(c.get("/").location, "/giris")
        self.assertIn("kayıt oluşturulamadı", post("/kayit", **data).text)
        failed = post("/giris", num=data["num"], pw="yanlis1234")
        self.assertIn("parola hatalı", failed.text)
        self.assertEqual(c.get("/").location, "/giris")
        self.assertIn("İlanlarım", post("/giris", **data).text)
        self.assertEqual(c.post("/cikis").status_code, 403)
