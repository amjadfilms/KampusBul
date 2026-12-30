"""Proje kökünde python -m tools.report ile çalıştırın."""

from itertools import combinations

from tests.photos import ROOT, compare, examples


def report():
    items = examples()
    rows = []
    for a, b in combinations(items.values(), 2):
        cosine, total = compare(a, b)
        label = (
            "Aynı tasarım"
            if a["group"] == b["group"]
            else "Farklı saatler"
            if total is not None
            else "Farklı kategori"
        )
        rows.append((label, a["name"], b["name"], cosine, total))
    order = sorted(
        ["Saat-02", "Dijital-01", "Saat-03"],
        key=lambda n: compare(items["Saat-01"], items[n])[1],
        reverse=True,
    )
    page = """<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>KampüsBul • Fotoğraf testi</title>
<style>body{margin:3% auto;width:92%;max-width:1050px;font:17px/1.5 'Segoe UI',sans-serif;color:#133e3c;background:#f5f8f6}header,article,details{padding:22px;border-radius:18px;background:white;margin:14px 0}header{background:#113e40;color:white}h1,h2,p{margin:6px 0}small{color:#b8ee99;font-weight:bold}article{border-left:5px solid #dc8236}section{display:grid;grid-template-columns:repeat(auto-fit,minmax(235px,1fr));gap:16px}figure{margin:12px 0}img{width:100%;border-radius:12px}summary{font-weight:bold;cursor:pointer}table{width:100%;font-size:16px;text-align:left;border-collapse:collapse}td,th{padding:9px;border-bottom:1px solid #dde6e4}details{overflow:auto}td img{width:54px;vertical-align:middle;margin-right:6px}a{color:inherit}strong{color:#a54a07}</style>
<header><small>KAMPÜSBUL &nbsp; / &nbsp; GÖRSEL TEST</small><h1>Model iki saati ayırt edebiliyor mu?</h1><p>7 yapay zekâ görseli · 21 farklı çift · CLIP ViT-B/32</p></header>
<article><h2>İlk fotoğrafla karşılaştırma</h2><p>Dijital saatin üç aday arasındaki sırası: {position}. <strong>Benzerlik, sahiplik kanıtı değildir.</strong></p></article><section>"""
    page = page.replace("{position}", str(order.index("Dijital-01") + 1))
    for name in ["Saat-01"] + order:
        caption = (
            "Kayıp saat"
            if name == "Saat-01"
            else "Farklı saat"
            if name == "Dijital-01"
            else "Aynı saat"
        )
        value, score = compare(items["Saat-01"], items[name])
        info = "Referans" if name == "Saat-01" else f"CLIP {value:.3f} · {score}/100"
        page += f'<figure><img src="Fotograflar/{name}.png" alt="{name}"><figcaption><b>{caption}</b><br>{info}</figcaption></figure>'
    page += """</section><p>İki ayrı öğrenci hesabı, aynı başlık ve açıklama, aynı yer ve zaman, renk alanında “Bilinmiyor” kullanıldı. Bilinmeyen renk puan kazandırmaz. Görsel değer tek başına bir olasılık değildir. İlan puanına metin, zaman, konum ve renk de katılır. Eşik 42 puandır.</p><p>Farklı kategorilerde CLIP değeri yalnızca deney için hesaplandı. Uygulama bu ilanları karşılaştırmaya almaz. Büyütmek için fotoğrafa tıklayın.</p>"""
    for group in ["Farklı saatler", "Aynı tasarım", "Farklı kategori"]:
        part = [r for r in rows if r[0] == group]
        page += f"<details {'open' if group == 'Farklı saatler' else ''}><summary>{group} · {len(part)} çift</summary><table><tr><th>Fotoğraf A</th><th>Fotoğraf B</th><th>CLIP</th><th>İlan puanı</th></tr>"
        for _, a, b, value, score in part:
            page += "<tr>"
            for key in (a, b):
                page += f'<td><a href="Fotograflar/{key}.png" target="_blank"><img alt="" src="Fotograflar/{key}.png">{key}</a></td>'
            page += f"<td>{value:.3f}</td><td>{str(score) + '/100' if score is not None else 'Filtrelendi'}</td></tr>"
        page += "</table></details>"
    (ROOT / "Fotograf-Testi.html").write_text(page + "</html>", encoding="utf8")


if __name__ == "__main__":
    report()
