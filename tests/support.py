"""İstek ve hesap testleri için geçici veritabanı."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import app
from database import ready


class WebTest(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        db = Path(folder) / "test.db"
        self.enterContext(patch.dict(app.config, TESTING=True, DATABASE=db))
        self.addCleanup(ready.discard, db)

    def post(self, client, path, status=302, **data):
        with client.session_transaction() as sess:
            data["csrf"] = sess["csrf"]
        response = client.post(path, data=data)
        try:
            self.assertEqual(response.status_code, status)
        finally:
            response.request.environ["wsgi.input"].close()
            response.close()

    def register(self, num):
        client = app.test_client()
        client.get("/kayit")
        self.post(client, "/kayit", num=num, fullname="Özel İsim", pw="deneme123")
        client.get("/")
        return client
