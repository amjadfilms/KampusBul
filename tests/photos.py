"""Fotoğraf testleri ve rapor için ortak girdiler."""

from pathlib import Path

from werkzeug.datastructures import FileStorage

import vision as v
from matching import photo, rank

ROOT = Path(__file__).resolve().parents[1]


def examples():
    records = {}
    for group, count in (("Canta", 3), ("Saat", 3), ("Dijital", 1)):
        for i in range(1, count + 1):
            name = f"{group}-{i:02}"
            path = ROOT / "Fotograflar" / (name + ".png")
            with path.open("rb") as stream:
                data, hist = photo(FileStorage(stream, filename=path.name))
            category = "Çanta" if group == "Canta" else "Saat"
            records[name] = {
                "name": name,
                "group": group,
                "category": category,
                "title": category,
                "detail": "Kütüphanedeki masada",
                "place": "Kütüphane",
                "color": "Bilinmiyor",
                "stamp": "2025-10-10T12:00:00",
                "hist": hist,
                "visual": v.encode(data),
            }
    return records


def compare(a, b):
    cosine = v.similarity(a["visual"], b["visual"])
    if a["category"] != b["category"]:
        return cosine, None
    results = rank(dict(a, kind="kayip"), [dict(b, kind="buluntu")])
    return cosine, results[0][0] if results else 0
