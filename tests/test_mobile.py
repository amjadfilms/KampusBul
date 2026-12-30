import json
import re
from unittest.mock import patch

from app import app
from tests.support import WebTest
from tests.test_app import blue_photo


class Mobile(WebTest):
    def setUp(self):
        super().setUp()
        self.owner = self.register("123456")
        self.guest = app.test_client()
        self.attrs = {
            "title": "Özel başlık",
            "category": "Saat",
            "place": "Masa 75",
            "color": "Siyah",
            "stamp": "20.12.2025 12:00",
            "detail": "Gizli ayrıntı",
        }
        self.post(self.owner, "/yeni/kayip", **self.attrs)

    def publish(self):
        self.post(self.owner, "/duyuru/1", mode="on", zone="Kantin")
        return re.search("/d/[A-Za-z0-9_-]+", self.guest.get("/pano").text).group()

    def test_public(self):
        self.assertNotIn("/d/", self.guest.get("/pano").text)
        other = self.register("234567")
        self.post(other, "/duyuru/1", 403, mode="on", zone="Kantin")
        url = self.publish()
        html = self.guest.get(url).text
        self.assertIn("Kantin", html)
        for private in (
            "Gizli ayrıntı",
            "Özel başlık",
            "123456",
            "Masa 75",
            "Özel İsim",
            "/resim/",
        ):
            self.assertNotIn(private, html)
        self.post(self.owner, "/duyuru/1", mode="off")
        self.assertEqual(self.guest.get(url).status_code, 404)
        new = self.publish()
        self.assertNotEqual(url, new)
        self.post(self.owner, "/kapat/1")
        self.assertEqual(self.guest.get(new).status_code, 404)

    def test_mobile_assets(self):
        self.assertEqual(
            self.guest.get("/uygulama.webmanifest").json["display"], "standalone"
        )
        for path in ("/mobil.js", "/simge/192.png", "/simge/512.png"):
            with self.guest.get(path) as response:
                self.assertEqual(response.status_code, 200)

    def test_links(self):
        url = self.publish()
        with patch("mobile.ORIGIN", "https://example.org"):
            body = self.guest.get(url).text
            for link in (
                "https://wa.me/",
                "facebook.com/sharer",
                "twitter.com/intent",
                "https://example.org" + url,
            ):
                self.assertIn(link, body)
            with self.guest.get(url.replace("/d/", "/karekod/")) as image:
                self.assertEqual(image.mimetype, "image/png")
            self.guest.get("/giris?duyuru=" + url[3:])
            with self.guest.session_transaction() as sess:
                csrf = sess["csrf"]
            response = self.guest.post(
                "/giris", data={"num": "123456", "pw": "deneme123", "csrf": csrf}
            )
            self.assertEqual(response.location, url)

    @patch("mobile.webpush")
    def test_notifications(self, push):
        finder = self.register("234567")
        third = self.register("345678")
        sub = {
            "endpoint": "https://fcm.googleapis.com/test",
            "keys": {"auth": "abc", "p256dh": "xyz"},
        }
        self.post(self.owner, "/cihaz", 204, subscription=json.dumps(sub))
        self.post(finder, "/yeni/buluntu", image=blue_photo(), **self.attrs)
        push.assert_called_once()
        self.assertNotIn("Gizli", push.call_args.kwargs["data"])
        self.assertIn("Bildirimler (1)", self.owner.get("/").text)
        self.assertIn("Bildirimler (1)", finder.get("/").text)
        self.assertNotIn("Bildirimler (1)", third.get("/").text)
        self.post(self.owner, "/okundu")
        self.assertNotIn("Bildirimler (1)", self.owner.get("/").text)
        self.post(self.owner, "/cihaz", 204, remove="1", subscription=json.dumps(sub))
        self.post(self.owner, "/talep/1/2", proof="İçinde yeşil defter var")
        self.assertIn("Yeni sahiplik", finder.get("/bildirimler").text)
        self.post(finder, "/mesajlar", room="1", action="Onaylandı")
        self.post(finder, "/mesajlar", room="1", action="send", body="Buluşalım")
        self.assertIn("Yeni mesajın var", self.owner.get("/bildirimler").text)
        push.assert_called_once()
        self.post(self.owner, "/mesajlar", room="1", action="done")
        self.assertIn("teslim edildi", finder.get("/bildirimler").text)

    def test_endpoint_validation(self):
        self.post(
            self.owner,
            "/cihaz",
            400,
            subscription='{"endpoint":"https://example.com/"}',
        )

    def test_instagram_story(self):
        from io import BytesIO
        from PIL import Image

        link = self.publish().replace("/d/", "/hikaye/") + ".png"
        with patch("mobile.ORIGIN", "https://example.org"):
            with self.guest.get(link) as img:
                self.assertEqual(img.status_code, 200)
                self.assertEqual(Image.open(BytesIO(img.data)).size, (1080, 1920))
            self.post(self.owner, "/duyuru/1", mode="off")
            self.assertEqual(self.guest.get(link).status_code, 404)

    def test_phone_entry(self):
        self.assertIn("Ana ekrana ekle", self.guest.get("/telefon").text)
        self.post(self.owner, "/bildirim-dene")
        self.assertIn("Önce bu cihazda", self.owner.get("/bildirimler").text)
