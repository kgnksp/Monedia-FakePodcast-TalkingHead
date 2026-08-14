"""fal çağrıları, ffmpeg işleri ve kalite kontrolü.

Bu modülün bildiği tek şey: nasıl kare üretilir, nasıl video üretilir, nasıl
doğrulanır, nasıl birleştirilir. Formatları bilmez.
"""

from __future__ import annotations

import json
import math
import re
import subprocess
import tempfile
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

import fal_client

# --- modeller ve fiyatlar -------------------------------------------------

FRAME_MODEL = "fal-ai/nano-banana-2/edit"
VIDEO_MODEL = "fal-ai/veo3.1/lite/image-to-video"
STT_MODEL = "fal-ai/elevenlabs/speech-to-text/scribe-v2"

FRAME_COST = 0.08
VIDEO_COST_PER_SEC = 0.05  # 720p, sesli
STT_COST = 0.001

VEO_DURATIONS = (4, 6, 8)          # Veo 3.1 Lite'ın kabul ettiği tek değerler
WORDS_PER_SECOND = 2.5             # Türkçe, kendi çıktılarımızdan ölçüldü


class VidgenError(RuntimeError):
    pass


@dataclass
class Ledger:
    """Harcamayı takip eder; rapora aynen giriyor."""

    items: list[dict] = field(default_factory=list)

    def add(self, what: str, model: str, cost: float) -> None:
        self.items.append({"islem": what, "model": model, "usd": round(cost, 4)})

    @property
    def total(self) -> float:
        return round(sum(i["usd"] for i in self.items), 4)


# --- süre / metin hesabı --------------------------------------------------

def pick_duration(text: str) -> int:
    """Metne en uygun Veo süresini seç.

    Veo boş kalan süreyi doldurmak için kelime uyduruyor: tek kişi varsa "eee"
    der, iki kişi varsa diğerine cümle kurdurur. Bu yüzden süre metinden kısa
    olmalı, uzun değil — kalan boşluk ne kadar azsa o kadar iyi.
    """
    need = len(text.split()) / WORDS_PER_SECOND
    for d in VEO_DURATIONS:
        if need <= d - 0.3:
            return d
    return VEO_DURATIONS[-1]


def text_fits(text: str, duration: int) -> tuple[bool, str]:
    """Metin süreyi dolduruyor mu? Doldurmuyorsa uyarı döndür."""
    need = len(text.split()) / WORDS_PER_SECOND
    bosluk = duration - need
    if bosluk > 1.5:
        return False, (
            f"metin {need:.1f} sn, video {duration} sn — {bosluk:.1f} sn boşluk "
            "kalıyor, model kelime uydurabilir. Metni uzat."
        )
    if need > duration:
        return False, f"metin {need:.1f} sn, video {duration} sn — taşıyor, sonu kesilir."
    return True, ""


# --- fal çağrıları --------------------------------------------------------

def make_frame(prompt: str, reference_urls: list[str], ledger: Ledger) -> str:
    """Ürün/sahne referanslarından bir başlangıç karesi üretir, URL döndürür."""
    res = fal_client.subscribe(
        FRAME_MODEL,
        arguments={"prompt": prompt, "image_urls": reference_urls, "num_images": 1},
    )
    ledger.add("kare", FRAME_MODEL, FRAME_COST)
    return res["images"][0]["url"]


def make_video(prompt: str, frame_url: str, duration: int, ledger: Ledger) -> str:
    """Kareyi canlandırır ve konuşturur, URL döndürür."""
    if duration not in VEO_DURATIONS:
        raise VidgenError(f"Veo yalnızca {VEO_DURATIONS} saniye kabul ediyor, {duration} verildi")
    res = fal_client.subscribe(
        VIDEO_MODEL,
        arguments={
            "prompt": prompt,
            "image_url": frame_url,
            "duration": f"{duration}s",
            "resolution": "720p",
            "generate_audio": True,
        },
    )
    ledger.add(f"video {duration}sn", VIDEO_MODEL, VIDEO_COST_PER_SEC * duration)
    return res["video"]["url"]


def upload(path: Path) -> str:
    return fal_client.upload_file(str(path))


def download(url: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    urllib.request.urlretrieve(url, dest)
    return dest


# --- ffmpeg ---------------------------------------------------------------

def _run(args: list[str]) -> str:
    p = subprocess.run(args, capture_output=True, text=True)
    if p.returncode != 0:
        raise VidgenError(f"ffmpeg hatası: {p.stderr.strip()[:400]}")
    return p.stdout


def probe(path: Path, stream: str, field_: str) -> str:
    return _run([
        "ffprobe", "-v", "error", "-select_streams", stream,
        "-show_entries", f"stream={field_}", "-of", "csv=p=0", str(path),
    ]).strip().splitlines()[0]


def extract_audio(video: Path, dest: Path, rate: int = 16000) -> Path:
    _run(["ffmpeg", "-y", "-v", "error", "-i", str(video), "-vn",
          "-ac", "1", "-ar", str(rate), "-codec:a", "libmp3lame", "-q:a", "4", str(dest)])
    return dest


def _pcm(video: Path, rate: int = 48000) -> array_type:  # noqa: F821
    import array
    out = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(video), "-vn", "-ac", "1",
         "-ar", str(rate), "-f", "s16le", "-"],
        capture_output=True,
    ).stdout
    a = array.array("h")
    a.frombytes(out)
    return a


def find_double_attack(video: Path) -> float:
    """Açılıştaki çift atağı bul.

    Veo bazen ilk heceyi iki kez patlatıyor ("pp-peki"). İlk 0.45 saniyede iki
    zirve arasında belirgin bir düşüş varsa, ikinci zirvenin başladığı yeri
    döndürür — oradan kesilmeli. Yoksa 0.0 döner.
    """
    a = _pcm(video)
    sr, step = 48000, int(0.03 * 48000)
    peaks = []
    for i in range(15):  # 0.45 sn
        s = a[i * step:(i + 1) * step]
        if not len(s):
            break
        peaks.append(20 * math.log10(max(max(abs(x) for x in s), 1) / 32768))
    if len(peaks) < 8:
        return 0.0
    # ilk zirveyi bul, ardından >=10 dB düşüş, ardından yeni zirve
    first = max(range(6), key=lambda i: peaks[i])
    if peaks[first] < -30:
        return 0.0
    for j in range(first + 1, len(peaks) - 1):
        if peaks[first] - peaks[j] >= 10 and peaks[j + 1] - peaks[j] >= 8:
            return round((j + 1) * 0.03, 3)
    return 0.0


def assemble(segments: list[dict], out: Path) -> Path:
    """Planları birleştirir.

    segments: [{"path": Path, "start": float, "end": float}, ...]

    ÖNEMLİ: ses tarafında acrossfade KULLANILMIYOR. Her çapraz geçiş sesi
    kısaltıyor, video kısalmadığı için dudak senkronu kayıyor ve kayma
    planlar boyunca birikiyor. Düz ekleme + parça kenarlarında kısa fade
    zamanlamayı korur.
    """
    inputs, vparts, aparts = [], [], []
    for i, s in enumerate(segments):
        inputs += ["-i", str(s["path"])]
        st, en = s["start"], s["end"]
        dur = en - st
        vparts.append(f"[{i}:v]trim={st}:{en},setpts=PTS-STARTPTS[v{i}]")
        aparts.append(
            f"[{i}:a]atrim={st}:{en},asetpts=PTS-STARTPTS,"
            f"afade=t=in:st=0:d=0.03,afade=t=out:st={dur - 0.03:.3f}:d=0.03[a{i}]"
        )
    n = len(segments)
    vlist = "".join(f"[v{i}]" for i in range(n))
    alist = "".join(f"[a{i}]" for i in range(n))
    fc = ";".join(vparts + aparts) + \
        f";{vlist}concat=n={n}:v=1:a=0[v];{alist}concat=n={n}:v=0:a=1[a]"

    out.parent.mkdir(parents=True, exist_ok=True)
    _run(["ffmpeg", "-y", "-v", "error", *inputs, "-filter_complex", fc,
          "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-crf", "18",
          "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
          str(out)])
    return out


# --- kalite kontrolü ------------------------------------------------------

_WORD_RE = re.compile(r"[^\wçğıöşüÇĞİÖŞÜ ]")


def _norm(s: str) -> list[str]:
    return _WORD_RE.sub("", s.lower()).split()


def transcribe(video: Path, ledger: Ledger) -> dict:
    with tempfile.TemporaryDirectory() as td:
        mp3 = extract_audio(video, Path(td) / "a.mp3")
        url = upload(mp3)
    res = fal_client.subscribe(
        STT_MODEL, arguments={"audio_url": url, "language_code": "tur", "diarize": True}
    )
    ledger.add("ses dökümü", STT_MODEL, STT_COST)
    return res


def check_shot(video: Path, expected_text: str, ledger: Ledger) -> dict:
    """Bir planı doğrula.

    Yakaladıkları: uydurulmuş kelime, ikinci konuşmacı, sondaki doldurma sesi.
    Yakalayamadığı: dudak senkronu kalitesi — bu ölçülemiyor, insan bakmalı.
    """
    tr = transcribe(video, ledger)
    text = (tr.get("text") or "").strip()
    words = [w for w in (tr.get("words") or []) if w.get("type") in (None, "word")]

    expected = set(_norm(expected_text))
    extra = [w for w in _norm(text) if w not in expected]
    speakers = {str(w.get("speaker_id")) for w in words}

    # sondaki fazlalığın nerede başladığını bul → kırpma noktası
    trim_end = None
    if extra and words:
        for w in reversed(words):
            if _norm(w.get("text", "")) and _norm(w.get("text", ""))[0] in expected:
                trim_end = round(float(w.get("end", 0)) + 0.12, 3)
                break

    return {
        "metin": text,
        "fazla_kelime": extra,
        "konusmaci_sayisi": len(speakers),
        "konusma_basi": float(words[0].get("start", 0)) if words else None,
        "konusma_sonu": float(words[-1].get("end", 0)) if words else None,
        "onerilen_bitis": trim_end,
        "gecti": not extra and len(speakers) <= 1,
    }


def check_sync(video: Path, expected_total: float) -> dict:
    """Birleştirmeden sonra ses ile video aynı uzunlukta mı.

    Eşit değilse kurguda kayma var demektir; bu, dudak senkronunu bozan en
    sinsi hata ve gözle zor fark ediliyor.
    """
    v = float(probe(video, "v:0", "duration"))
    a = float(probe(video, "a:0", "duration"))
    return {
        "video_sn": round(v, 3),
        "ses_sn": round(a, 3),
        "beklenen_sn": round(expected_total, 3),
        "kayma_sn": round(abs(a - expected_total), 3),
        "gecti": abs(a - expected_total) < 0.05,
    }
