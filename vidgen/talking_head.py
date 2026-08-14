"""Talking head: tek kişi, ürünü üzerinde, kameraya değil yana konuşuyor.

8 saniyeden uzun istenirse birden fazla plana bölünür — Veo tek çağrıda en fazla
8 saniye üretiyor. Planlar arasında kadraj değişmezse kesme atlama gibi görünür,
bu yüzden uzun videolarda ikinci bir kare üretilir.
"""

from __future__ import annotations

from pathlib import Path

from . import common as C
from . import prompts as P
from .shots import Result, Shot, render


def generate(
    product_images: list[str | Path],
    script: str | list[str],
    detail: str,
    out_dir: str | Path = "out",
    product_desc: str = "the jewellery piece",
    subject: str = "a woman in her early 30s",
    name: str = "talking_head",
    on_progress=None,
) -> Result:
    """Talking head videosu üretir.

    product_images : ürün fotoğrafları (yol veya URL)
    script         : tek cümle ya da plan plan cümle listesi
    detail         : sahnenin nasıl olacağı (serbest metin)
    """
    out_dir = Path(out_dir)
    ledger = C.Ledger()

    refs = [
        img if str(img).startswith("http") else C.upload(Path(img))
        for img in product_images
    ]

    if on_progress:
        on_progress("sahne karesi üretiliyor")
    frame = C.make_frame(P.product_frame(detail, product_desc, subject), refs, ledger)

    lines = [script] if isinstance(script, str) else list(script)
    shots = [
        Shot(text=line, frame_url=frame, speaker="anlatici", who="The woman in the reference image")
        for line in lines
    ]

    return render(shots, out_dir, name, ledger, P.speech, on_progress)
