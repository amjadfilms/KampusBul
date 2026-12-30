"""CLIP ViT-B/32 ile yerel görsel analizi."""

from functools import lru_cache
from io import BytesIO
from pathlib import Path

import numpy as np
import onnxruntime as rt
from PIL import Image, ImageOps

MODEL = Path(__file__).with_name("model")
with np.load(MODEL / "labels.npz") as archive:
    labels, vectors = archive["labels"], archive["vectors"]


@lru_cache(maxsize=1)
def encoder():
    options = rt.SessionOptions()
    options.intra_op_num_threads = 2
    return rt.InferenceSession(
        str(MODEL / "vision.onnx"), options, providers=["CPUExecutionProvider"]
    )


def _embedding(image):
    rgb = ImageOps.fit(image, (224, 224), method=Image.Resampling.BICUBIC)
    x = np.asarray(rgb, dtype=np.float32) / 255
    x = (x - [0.48145466, 0.4578275, 0.40821073]) / [0.26862954, 0.26130258, 0.27577711]
    batch = x.transpose(2, 0, 1)[None].astype(np.float32)
    vector = encoder().run(["image_embeds"], {"pixel_values": batch})[0][0]
    return vector / np.linalg.norm(vector)


def encode(data):
    """Genel görünüm ile merkezdeki ayrıntıları eşit ağırlıkla birleştir."""
    if not data:
        return None
    with Image.open(BytesIO(data)) as original:
        image = original.convert("RGB")
    w, h = image.size
    center = image.crop((w // 4, h // 4, w - w // 4, h - h // 4))
    combined = _embedding(image) + _embedding(center)
    return (combined / np.linalg.norm(combined)).astype("<f4").tobytes()


def predict(blob):
    if not blob:
        return None
    similarities = vectors @ np.frombuffer(blob, dtype="<f4")
    runner, best = np.argsort(similarities)[-2:]
    if {labels[best], labels[runner]} == {"Telefon", "Telefon kılıfı"} and similarities[
        best
    ] > 0.21:
        return "Telefon veya telefon kılıfı"
    if (
        best >= len(labels) - 4
        or similarities[best] < 0.19
        or similarities[best] - similarities[runner] < 0.008
    ):
        return None
    return str(labels[best])


def similarity(a, b):
    dot = np.frombuffer(a, dtype="<f4") @ np.frombuffer(b, dtype="<f4")
    return float(np.clip(dot, 0, 1))
