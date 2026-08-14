"""Fake podcast: iki kişi, soru-cevap, konuşmacı değişiminde kesme.

İki kare üretilir ve tüm planlar bu ikisini paylaşır:
  A = konuk yakın plan (ürün onda)
  B = sunucu yakın plan (üründe değil, ters açı)

Ters açı 180 derece kuralına uyar: ana planda konuk solda sağa bakıyorsa, ters
açıda konuk solda ön planda sırtı dönük, sunucu sağda sola bakıyor. Aksi halde
ikisi aynı yöne bakıyormuş gibi görünür.

Her konuşma planı YAKIN plandır. Geniş planda yüz kadrajın ~%20'sinde kalıyor ve
ağız hareketi mekanikleşiyor — ölçüldü.
"""

from __future__ import annotations

from pathlib import Path

from . import common as C
from . import prompts as P
from .shots import Result, Shot, render

GUEST = "guest"
HOST = "host"


def generate(
    product_images: list[str | Path],
    dialogue: list[dict],
    detail: str,
    out_dir: str | Path = "out",
    product_desc: str = "the jewellery piece",
    name: str = "fake_podcast",
    on_progress=None,
) -> Result:
    """Fake podcast videosu üretir.

    dialogue : [{"speaker": "host"|"guest", "text": "..."}, ...]
               Sıra kurgu sırasıdır; her eleman bir plan olur.
    detail   : stüdyo/sahne tarifi (serbest metin)
    """
    out_dir = Path(out_dir)
    ledger = C.Ledger()

    refs = [
        img if str(img).startswith("http") else C.upload(Path(img))
        for img in product_images
    ]

    if on_progress:
        on_progress("konuk karesi üretiliyor")
    frame_a = C.make_frame(P.podcast_frame_a(detail, product_desc), refs, ledger)

    if on_progress:
        on_progress("sunucu karesi (ters açı) üretiliyor")
    # ters açı ana kareyi referans alır — oda, kıyafet, saç rengi taşınsın diye
    frame_b = C.make_frame(P.podcast_frame_b(detail), [frame_a], ledger)

    shots: list[Shot] = []
    for turn in dialogue:
        is_guest = turn.get("speaker", GUEST).lower() == GUEST
        shots.append(
            Shot(
                text=turn["text"],
                frame_url=frame_a if is_guest else frame_b,
                speaker=GUEST if is_guest else HOST,
                who="The GUEST" if is_guest else "The HOST",
                extra=(
                    "" if is_guest else
                    "She looks across the table at the guest with warm curiosity."
                ),
            )
        )

    return render(shots, out_dir, name, ledger, P.speech, on_progress)
