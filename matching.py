import io
from datetime import datetime

from PIL import Image, ImageOps
from sklearn.feature_extraction.text import TfidfVectorizer

from vision import similarity


def photo(upload):
    if not upload or not upload.filename:
        return None, None
    try:
        with Image.open(upload.stream, formats=["JPEG", "PNG", "WEBP"]) as original:
            if original.width * original.height > 16000000:
                raise ValueError()
            im = ImageOps.exif_transpose(original).convert("RGB")
            im.thumbnail((900, 900))
            buf = io.BytesIO()
            im.save(buf, "JPEG", quality=86)
            hist = [0] * 64
            for r, g, b in im.resize((48, 48)).get_flattened_data():
                hist[(r // 64) * 16 + (g // 64) * 4 + b // 64] += 1
            return buf.getvalue(), ",".join(map(str, hist))
    except (ValueError, OSError, Image.DecompressionBombError, SyntaxError):
        raise ValueError(
            "Geçerli bir JPG, PNG veya WebP seçin (en fazla 16 megapiksel)."
        )


def norm(s):
    return (
        s.replace("I", "ı")
        .replace("İ", "i")
        .lower()
        .translate(str.maketrans("ıöüçşğ", "ioucsg"))
    )


def same_known(a, b):
    name = norm(a.strip())
    return name not in {
        "",
        "bilinmiyor",
        "bilmiyorum",
        "belirsiz",
        "yok",
        "-",
        "?",
    } and name == norm(b.strip())


def rank(item, candidates):
    candidates = [
        x
        for x in candidates
        if x["category"] == item["category"] and x["kind"] != item["kind"]
    ]
    if not candidates:
        return []
    corpus = [norm(x["title"] + " " + x["detail"]) for x in [item, *candidates]]
    matrix = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 4)).fit_transform(
        corpus
    )
    similarities = (matrix[1:] @ matrix[0].T).toarray().ravel()
    results = []
    for other, sim in zip(candidates, similarities):
        lost, found = (item, other) if item["kind"] == "kayip" else (other, item)
        hours = (
            datetime.fromisoformat(found["stamp"])
            - datetime.fromisoformat(lost["stamp"])
        ).total_seconds() / 3600
        if hours < -6:
            continue
        color = same_known(item["color"], other["color"])
        place = same_known(item["place"], other["place"])
        score = 18 + 39 * sim + 19 * color + 12 * place + 12 / (1 + abs(hours) / 24)
        reasons = ["Kategori"]
        if color:
            reasons.append("renk")
        if place:
            reasons.append("konum")
        if sim > 0.22:
            reasons.append("açıklama")
        if abs(hours) <= 24:
            reasons.append("zaman")
        if item["hist"] and other["hist"]:
            overlap = (
                sum(
                    min(int(a), int(b))
                    for a, b in zip(item["hist"].split(","), other["hist"].split(","))
                )
                / 2304
            )
            if item["visual"] and other["visual"]:
                visual = similarity(item["visual"], other["visual"])
                # CLIP kosinüs benzerliğini puana dönüştüren deneysel ölçek.
                points = max(0, min(1, (visual - 0.60) / 0.40))
                score = 0.65 * score + 30 * points + 5 * overlap
                reasons.append(f"CLIP görsel benzerliği {visual:.2f}")
            else:
                score = 0.85 * score + 15 * overlap
            if overlap > 0.65:
                reasons.append("fotoğraf renkleri")
        if score >= 42:
            results.append((round(score), " · ".join(reasons), other))
    return sorted(results, key=lambda x: x[0], reverse=True)
