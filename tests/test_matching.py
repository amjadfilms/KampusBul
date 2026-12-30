import sqlite3
import unittest
from unittest.mock import patch

from database import migrate
from matching import rank, same_known


class Matching(unittest.TestCase):
    def test_unknown(self):
        for word in ["Bilinmiyor", "Belirsiz", "?", ""]:
            self.assertFalse(same_known(word, word))
        self.assertTrue(same_known("SARI", "sarı"))

    def test_filter(self):
        lost = {"kind": "kayip", "category": "Saat"}
        self.assertEqual(
            rank(lost, [lost, {"kind": "buluntu", "category": "Çanta"}]), []
        )

    def test_old_photos_updated_once(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute(
            "CREATE TABLE item(id INTEGER PRIMARY KEY,image BLOB,visual BLOB,closed INTEGER)"
        )
        db.execute("INSERT INTO item VALUES(1,?,?,0)", (b"image", b"old"))
        db.commit()
        with patch("vision.encode", return_value=b"new") as encode:
            migrate(db)
            migrate(db)
            encode.assert_called_once_with(b"image")
        self.assertEqual(db.execute("SELECT visual FROM item").fetchone()[0], b"new")
