import re
import unittest
from io import BytesIO
from itertools import combinations

from PIL import Image, ImageDraw

import vision as v
from tests.photos import ROOT, compare, examples
from tests.support import WebTest


def sample(kind):
    im = Image.new("RGB", (300, 300), "white")
    d = ImageDraw.Draw(im)
    if kind == "phone":
        d.rounded_rectangle((90, 30, 210, 270), 16, "black")
        d.rectangle((96, 50, 204, 245), "#87cdf3")
        d.ellipse((144, 250, 156, 262), "white")
        d.line((135, 40, 165, 40), "white", 3)
    else:
        for x in [82, 218]:
            d.ellipse((x - 59, 93, x + 59, 210), "#87cdf3", "black", 10)
        d.arc((128, 132, 172, 176), 180, 360, "black", 9)
        d.line((25, 135, 77, 64), "black", 9)
        d.line((275, 135, 223, 64), "black", 9)
    buf = BytesIO()
    im.save(buf, "PNG")
    return buf.getvalue()


class VisualTests(unittest.TestCase):
    def test_objects(self):
        phone = v.encode(sample("phone"))
        glasses = v.encode(sample("glasses"))
        self.assertIn("Telefon", v.predict(phone))
        self.assertEqual(v.predict(glasses), "Gözlük")
        self.assertLess(v.similarity(phone, glasses), v.similarity(phone, phone) - 0.1)


class CampusPhotos(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.items = examples()

    def test_same_input(self):
        for x in self.items.values():
            self.assertAlmostEqual(compare(x, x)[0], 1, places=5)

    def test_other_angles(self):
        for a, b in combinations(self.items.values(), 2):
            if a["group"] == b["group"]:
                with self.subTest(a=a["name"], b=b["name"]):
                    self.assertGreaterEqual(compare(a, b)[1], 42)
                    self.assertEqual(compare(a, b)[1], compare(b, a)[1])

    def test_watch_ranking(self):
        digital = self.items["Dijital-01"]
        watches = [x for x in self.items.values() if x["group"] == "Saat"]
        for a, b in combinations(watches, 2):
            for x, y in ((a, b), (b, a)):
                with self.subTest(a=x["name"], b=y["name"]):
                    self.assertGreater(
                        compare(x, y)[0],
                        compare(x, digital)[0],
                        "Farklı dijital saat daha yakın göründü.",
                    )
                    self.assertGreater(compare(x, y)[1], compare(x, digital)[1])

    def test_different_categories(self):
        for a, b in combinations(self.items.values(), 2):
            if a["category"] != b["category"]:
                self.assertLess(compare(a, b)[0], 0.75)


class WebPhotos(WebTest):
    def test_two_accounts(self):
        items = examples()
        owner, finder = self.register("111111"), self.register("222222")
        for name in ["Saat-01", "Canta-01", "Saat-03", "Dijital-01", "Saat-02"]:
            lost = name == "Saat-01"
            record = items[name]
            data = {
                k: record[k] for k in ("category", "title", "detail", "color", "place")
            }
            with (ROOT / "Fotograflar" / (name + ".png")).open("rb") as f:
                self.post(
                    owner if lost else finder,
                    "/yeni/kayip" if lost else "/yeni/buluntu",
                    stamp="10.10.2025 12:00",
                    image=(f, name + ".png"),
                    **data,
                )
        html = owner.get("/").text
        scores = [int(n) for n in re.findall(r"Benzerlik (\d+)/100", html)]
        expected = sorted(
            [
                compare(items["Saat-01"], items[n])[1]
                for n in ["Saat-02", "Saat-03", "Dijital-01"]
            ],
            reverse=True,
        )
        self.assertEqual(scores, expected)
        self.assertNotIn("Sırt çantası", html)
        self.assertEqual(finder.get("/").text.count("Benzerlik "), 3)
