"""İsteğe bağlı hazırlık. Dağıtımda hazır metin vektörleri kullanılır."""

import numpy as np
import onnxruntime as rt
from tokenizers import Tokenizer

names = {
    "Sırt çantası": "backpack",
    "El çantası": "handbag",
    "Bez çanta": "tote bag",
    "Cüzdan": "wallet",
    "Anahtar": "set of keys",
    "Telefon": "smartphone",
    "Telefon kılıfı": "phone case",
    "Kulaklık": "pair of headphones",
    "Kablosuz kulaklık": "pair of wireless earbuds in a charging case",
    "Dizüstü bilgisayar": "laptop computer",
    "Tablet": "tablet computer",
    "Kart": "plastic student ID card",
    "Kitap": "book",
    "Defter": "spiral notebook",
    "Kalem": "pen",
    "Kalem kutusu": "pencil case",
    "Mont": "jacket",
    "Şapka": "hat",
    "Sweatshirt": "hoodie",
    "Atkı": "scarf",
    "Ayakkabı": "pair of shoes",
    "Gözlük": "pair of eyeglasses",
    "Güneş gözlüğü": "pair of sunglasses",
    "Saat": "wristwatch",
    "Su şişesi": "water bottle",
    "Termos": "thermos flask",
    "Şemsiye": "umbrella",
    "Şarj cihazı": "phone charger",
    "Kablo": "USB cable",
    "Bellek": "USB flash drive",
    "Fare": "computer mouse",
    "Yüzük": "ring",
    "Bileklik": "bracelet",
    "Kolye": "necklace",
    "Hesap makinesi": "calculator",
    "Diğer": "random background scene",
    "Belirsiz": "blank solid color image",
    "Farklı görüntü": "person or animal",
    "Ekran görüntüsü": "screenshot of a website",
}


def unit(x):
    return x / np.linalg.norm(x, axis=-1, keepdims=True)


if __name__ == "__main__":
    tokenizer = Tokenizer.from_file(".tools/tokenizer.json")
    encoder = rt.InferenceSession(
        ".tools/text.onnx", providers=["CPUExecutionProvider"]
    )
    vectors = []
    for noun in names.values():
        phrases = [
            "a photo of a " + noun,
            "a close up photo of a " + noun,
            "a " + noun + " on a table",
        ]
        embeddings = []
        for phrase in phrases:
            ids = np.array([tokenizer.encode(phrase).ids], dtype=np.int64)
            embeddings.append(encoder.run(None, {"input_ids": ids})[0][0])
        vectors.append(unit(unit(np.stack(embeddings)).mean(axis=0)))
    np.savez("model/labels.npz", labels=list(names), vectors=np.stack(vectors))
