"""Instagram hikâyesi ve profil simgesi için kişisel veri içermeyen şablonlar."""

from io import BytesIO

import qrcode
from PIL import Image, ImageDraw, ImageFont

DARK = "#103E40"
LIME = "#C5F38E"
GOLD = "#FFC273"


def emblem(pen, x, y, size):
    def box(a, b, c, d):
        return tuple(
            round(v) for v in (x + a * size, y + b * size, x + c * size, y + d * size)
        )

    pen.line(box(0.62, 0.62, 0.80, 0.80), fill=LIME, width=int(0.084 * size))
    pen.ellipse(box(0.17, 0.15, 0.76, 0.74), outline=LIME, width=int(0.075 * size))
    pen.arc(box(0.401, 0.29, 0.529, 0.42), 180, 360, fill=GOLD, width=int(0.026 * size))
    pen.rounded_rectangle(
        box(0.35, 0.35, 0.58, 0.55), radius=int(0.03 * size), fill=GOLD
    )
    pen.line(box(0.39, 0.465, 0.54, 0.465), fill=DARK, width=int(0.023 * size))


def profile():
    canvas = Image.new("RGB", (1080, 1080), DARK)
    emblem(ImageDraw.Draw(canvas), 0, 0, 1080)
    return canvas


def font(n, bold=True):
    name = "segoeuib.ttf" if bold else "segoeui.ttf"
    fallback = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    try:
        return ImageFont.truetype(name, n)
    except OSError:
        return ImageFont.truetype(fallback, n)


def story(url, category="", area="", day="", lost=True):
    canvas = Image.new("RGB", (1080, 1920), DARK)
    draw = ImageDraw.Draw(canvas)

    def line(y, text, n, color="white", bold=True):
        while draw.textlength(text, font=font(n, bold)) > 908:
            n -= 2
        draw.text((540, y), text, font=font(n, bold), fill=color, anchor="mm")

    emblem(draw, 330, 160, 118)
    draw.text((440, 214), "KampüsBul", font=font(52), fill="white", anchor="lm")
    line(
        380,
        ("KAYIP EŞYA" if lost else "BULUNAN EŞYA") if category else "KAMPÜS PANOSU",
        46,
        GOLD,
    )
    line(546, category or "Bir şey mi kaybettin?", 100, LIME)
    line(708, area or "İlanını paylaş, benzer eşyaları gör.", 48)
    line(791, day or "Kişisel bilgilerini paylaşmadan mesajlaş.", 38, "#D8EAE7", False)
    draw.rounded_rectangle((86, 928, 994, 1550), radius=62, fill="white")
    qr = qrcode.QRCode(border=3, box_size=10)
    qr.add_data(url)
    qr.make(fit=True)
    bitmap = qr.make_image(fill_color=DARK, back_color="white").convert("RGB")
    bitmap.thumbnail((490, 490), Image.Resampling.NEAREST)
    canvas.paste(bitmap, ((1080 - bitmap.width) // 2, 1178 - bitmap.height // 2))
    line(1470, "İlanı görüntüle" if category else "Uygulamayı aç", 46, DARK)
    line(1660, "Bağlantıya dokun veya kodu okut.", 39, LIME)
    file = BytesIO()
    canvas.save(file, "PNG")
    file.seek(0)
    return file
