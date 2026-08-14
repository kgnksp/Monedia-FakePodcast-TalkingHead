"""Prompt şablonları.

Buradaki her kural, üretim sırasında hata yapılarak öğrenildi. Değiştirmeden
önce neden orada olduğunu oku.
"""

from __future__ import annotations

# Veo boş kalan süreyi doldurmak zorunda hissediyor: tek kişi varsa "eee" der,
# iki kişi varsa diğerine cümle uydurur ("Akesene Süban" gibi anlamsız şeyler).
# Bu blok onu engelliyor — tamamen değil ama büyük ölçüde.
AUDIO_RULES = """
CRITICAL AUDIO RULES: ONLY ONE PERSON SPEAKS in this shot. Any other person in
frame is completely SILENT with her mouth closed — not a single word, not even a
reaction sound. No second voice is audible anywhere. Do NOT add filler sounds,
hesitation sounds, 'uh', 'um', 'eee', 'ııı', breaths or improvised words. Do not
extend or pad the speech. Speak the given line and nothing else.
""".strip()

# "kamera hafifçe yakınlaşsın" gibi bir ifade eklendiğinde model gerçekten
# zoom yapıyor ve görüntü bozuluyor. Sabitliği açıkça istemek gerekiyor.
CAMERA_RULES = """
Static camera — no zoom, no push-in, no dolly, no handheld drift. Soft natural
daylight, warm neutral tones, shallow depth of field, natural skin texture.
No on-screen text, no captions, no subtitles.
""".strip()

# Konuşma planında ek eylem istendiğinde (el hareketi, ürüne dokunma) model
# dikkatini oraya veriyor. Performansı yüze bırakmak daha temiz sonuç veriyor.
STILL_HANDS = """
Her hands stay still and relaxed where they are. She makes no hand gestures and
does not touch anything. The only movement is her mouth speaking, natural
blinking and very small natural head movement.
""".strip()


def product_frame(detail: str, product_desc: str, subject: str = "a woman in her early 30s") -> str:
    """Ürünü kişinin üzerine yerleştiren sahne karesi (talking head)."""
    return f"""
Place the exact jewellery piece from the reference image onto the person in this
scene, reproducing it faithfully — same shape, same number and form of the
individual pieces, same colours, same texture, same clasp and chain. Do not
redesign it or substitute a similar piece.

Scene: vertical 9:16 candid documentary photograph. {subject}. {detail}

MEDIUM CLOSE-UP: the subject fills most of the frame from mid-chest up, head
large in frame, face in sharp focus with clear visible detail on the mouth and
eyes. {product_desc} clearly visible and unobstructed.

Natural daylight, warm neutral tones, uncluttered background, organic
minimalism, shallow depth of field, natural skin texture, photorealistic, no text.
""".strip()


def podcast_frame_a(detail: str, product_desc: str) -> str:
    """Podcast ana planı — konuk yakın planda, ürün üzerinde."""
    return f"""
Place the exact jewellery piece from the reference image onto the GUEST,
reproducing it faithfully — same shapes, same density, same accent stones, same
chain. Do not redesign it.

Scene: vertical 9:16 candid documentary photograph of a two-person podcast
recording. {detail}

MEDIUM CLOSE-UP on the GUEST: she fills the left two-thirds of the frame from
mid-chest up, head large in frame, face in sharp focus with clear detail on her
mouth and eyes. She wears black over-ear headphones and faces SCREEN RIGHT,
looking across the table at the host, never at the camera. {product_desc} clearly
visible on her collarbone.

The black condenser microphone sits LOW at chest height below her chin, angled up
from below — it must NOT cross or cover her mouth or jaw.

In the FOREGROUND on the RIGHT edge of frame, heavily out of focus, only a soft
sliver of the host's shoulder and hair is visible. Her face is NOT visible.

Natural daylight, warm neutral tones, shallow depth of field, natural skin
texture, photorealistic documentary podcast look, no text.
""".strip()


def podcast_frame_b(detail: str) -> str:
    """Podcast ters açısı — sunucu yakın planda.

    180 derece kuralı: ana planda konuk solda sağa bakıyorsa, ters açıda konuk
    SOLDA ön planda sırtı dönük, sunucu SAĞDA sola bakıyor olmalı. Aksi halde
    ikisi aynı yöne bakıyormuş gibi görünür ve izleyici mekanı kaybeder.

    Ayrıca: sunucuya ürün takılmamalı — ürün markanın kurucusunda kalmalı.
    """
    return f"""
REVERSE ANGLE of the exact same podcast scene in the reference image — same room,
same table, same shelves, same daylight, same two women, same wardrobe. The
camera has moved to the other side of the table AND MOVED CLOSER. {detail}

MEDIUM CLOSE-UP on the HOST: she fills the right two-thirds of the frame from
mid-chest up, head large in frame, face in sharp focus with clear detail on her
mouth and eyes. Black over-ear headphones. She faces SCREEN LEFT, looking across
the table at the guest, never at the camera.

IMPORTANT: the HOST wears NO NECKLACE and no visible jewellery — her neckline is
bare. Only the guest wears the product.

The black condenser microphone sits LOW at chest height below her chin, angled up
from below — it must NOT cross or cover her mouth or jaw.

In the FOREGROUND on the LEFT edge of frame, heavily out of focus, only a soft
sliver of the guest's shoulder and dark hair is visible. Her face is NOT visible.

Natural daylight, warm neutral tones, shallow depth of field, natural skin
texture, photorealistic documentary podcast look, no text.
""".strip()


def speech(line: str, who: str, extra: str = "") -> str:
    """Bir planın konuşma promptu."""
    return f"""
{who} speaks in TURKISH, saying EXACTLY these words and NOTHING else:
"{line}"

{STILL_HANDS}

{AUDIO_RULES}

Her Turkish pronunciation is natural and her mouth shapes match Turkish phonetics
precisely, following the audio closely. The product she is wearing stays exactly
as in the reference image. {extra}

{CAMERA_RULES}
""".strip()
