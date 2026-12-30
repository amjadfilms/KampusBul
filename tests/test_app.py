from io import BytesIO

from PIL import Image

from tests.support import WebTest


def blue_photo():
    buf = BytesIO()
    Image.new("RGB", (50, 50), "blue").save(buf, "PNG")
    buf.seek(0)
    return buf, "test.png"


class Workflow(WebTest):
    def test_flow(self):
        owner, finder, third = map(self.register, ["111111", "222222", "333333"])
        attrs = {
            "title": "Sırt çantası",
            "category": "Çanta",
            "color": "Mavi",
            "place": "Kantin",
            "stamp": "20.12.2025 12:00",
            "detail": "İki cepli okul çantası",
        }
        self.post(owner, "/yeni/kayip", **attrs)
        self.post(finder, "/yeni/buluntu", **attrs)
        self.assertNotIn("Sırt", finder.get("/").text)
        self.post(finder, "/yeni/buluntu", image=blue_photo(), **attrs)
        self.post(owner, "/yeni/kayip", image=blue_photo(), **attrs)
        for client in (owner, finder):
            html = client.get("/").text
            self.assertIn("Benzerlik", html)
            self.assertIn("CLIP görsel benzerliği", html)
            self.assertNotIn("Özel İsim", html)
            self.assertIn("Sırt", client.get("/ilanlar").text)
        self.assertEqual(owner.get("/resim/2").mimetype, "image/jpeg")
        self.post(owner, "/talep/1/2", proof="İçinde yeşil defter var")

        def act(client, action, status=302):
            self.post(
                client,
                "/mesajlar",
                status,
                room="1",
                action=action,
                body="Kütüphanede buluşalım",
            )

        act(owner, "send", 403)
        act(third, "Onaylandı", 403)
        act(finder, "Onaylandı")
        act(owner, "send")
        act(third, "send", 403)
        self.assertIn("Kütüphanede", finder.get("/mesajlar").text)
        self.assertNotIn("Kütüphanede", third.get("/mesajlar").text)
        act(owner, "done")
        self.assertNotIn("Sırt", finder.get("/").text)
        self.assertEqual(owner.get("/resim/2").status_code, 404)
        act(finder, "send", 403)
