"""Plan dizisini üretip birleştiren motor.

İki format da buraya bir plan listesi veriyor; gerisi ortak.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

from . import common as C


@dataclass
class Shot:
    """Tek bir plan."""

    text: str                  # bu planda söylenecek Türkçe cümle
    frame_url: str             # hangi kareden canlandırılacak
    speaker: str = "kisi"      # rapor için etiket
    who: str = "The woman"     # prompt içinde nasıl anılacak
    extra: str = ""            # plana özel ek talimat
    duration: int | None = None  # verilmezse metinden hesaplanır


@dataclass
class ShotResult:
    shot: Shot
    video: Path
    start: float
    end: float
    qc: dict


@dataclass
class Result:
    video: Path
    report: dict
    shots: list[ShotResult] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return self.report["kalite"]["gecti"]


def render(
    shots: list[Shot],
    out_dir: Path,
    name: str,
    ledger: C.Ledger,
    speech_prompt,
    on_progress=None,
) -> Result:
    """Planları üret, doğrula, kırp, birleştir."""
    from .prompts import speech as default_speech

    speech_prompt = speech_prompt or default_speech
    work = out_dir / "planlar"
    work.mkdir(parents=True, exist_ok=True)

    results: list[ShotResult] = []
    uyarilar: list[str] = []

    for i, sh in enumerate(shots, 1):
        dur = sh.duration or C.pick_duration(sh.text)
        uygun, mesaj = C.text_fits(sh.text, dur)
        if not uygun:
            uyarilar.append(f"plan {i}: {mesaj}")

        if on_progress:
            on_progress(f"plan {i}/{len(shots)} üretiliyor ({dur} sn)")

        url = C.make_video(speech_prompt(sh.text, sh.who, sh.extra), sh.frame_url, dur, ledger)
        path = C.download(url, work / f"{name}_{i:02d}.mp4")

        qc = C.check_shot(path, sh.text, ledger)

        # açılıştaki çift atağı kes ("pp-peki" etkisi)
        start = C.find_double_attack(path)
        # sondaki uydurma kelimeyi kes
        end = qc.get("onerilen_bitis") or float(C.probe(path, "v:0", "duration"))
        end = min(end, float(C.probe(path, "v:0", "duration")))

        if qc["fazla_kelime"]:
            uyarilar.append(f"plan {i}: fazla kelime {qc['fazla_kelime']} — kırpıldı")
        if qc["konusmaci_sayisi"] > 1:
            uyarilar.append(f"plan {i}: ikinci konuşmacı tespit edildi")

        results.append(ShotResult(sh, path, start, end, qc))

    if on_progress:
        on_progress("birleştiriliyor")

    final = C.assemble(
        [{"path": r.video, "start": r.start, "end": r.end} for r in results],
        out_dir / f"{name}.mp4",
    )
    beklenen = sum(r.end - r.start for r in results)
    sync = C.check_sync(final, beklenen)
    if not sync["gecti"]:
        uyarilar.append(f"senkron kayması {sync['kayma_sn']} sn")

    report = {
        "cikti": str(final),
        "sure_sn": sync["video_sn"],
        "plan_sayisi": len(results),
        "planlar": [
            {
                "no": i,
                "konusmaci": r.shot.speaker,
                "metin": r.shot.text,
                "kirpma": [r.start, r.end],
                "kalite": r.qc,
            }
            for i, r in enumerate(results, 1)
        ],
        "maliyet": {"kalemler": ledger.items, "toplam_usd": ledger.total},
        "kalite": {
            "senkron": sync,
            "uyarilar": uyarilar,
            "gecti": sync["gecti"] and not any("ikinci konuşmacı" in u for u in uyarilar),
            "not": (
                "Dudak senkronu kalitesi otomatik ölçülemiyor — bu kontrol insanda. "
                "Ses dökümü kapısı da %100 değil, aynı sesi iki kez döktürdüğümüzde "
                "farklı sonuç verebiliyor."
            ),
        },
    }
    return Result(video=final, report=report, shots=results)
