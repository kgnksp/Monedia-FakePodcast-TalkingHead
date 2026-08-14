# Monedia — Fake Podcast & Talking Head üretimi

Hazır gelen **ürün görselleri + konuşma metni + sahne tarifi**nden dikey (9:16)
Türkçe video üretir. İki format destekleniyor.

| Format | Yapı | Örnek süre | Maliyet |
|---|---|---|---|
| `talking_head` | tek kişi, tek plan | 8 sn | ~$0.48 |
| `fake_podcast` | iki kişi, soru-cevap, kesmeli | 22.7 sn / 4 plan | ~$1.46 |

Saniye başına yaklaşık **$0.065**.

## Kullanım

```python
from vidgen import talking_head, fake_podcast

sonuc = talking_head.generate(
    product_images=["urun.webp"],
    script="Bu taşı ben seçmedim aslında, o beni seçti diyeyim. "
           "Nepal'den gelmiş, kim bilir kaç elden geçmiş. Kalıp yok, tekrar yok, sadece bu.",
    detail="A woman sits at a raw wooden workbench in a sunlit artisan jewellery "
           "atelier, linen cloth and a tray of stone beads on the bench.",
    product_desc="a necklace of irregular pale-pink and cream shell chips with "
                 "deep magenta accent stones on a fine gold chain",
    out_dir="out",
)

print(sonuc.video)              # çıktı yolu
print(sonuc.report["maliyet"])  # gerçek harcama
print(sonuc.ok)                 # kalite kapısından geçti mi
```

```python
sonuc = fake_podcast.generate(
    product_images=["urun.webp"],
    dialogue=[
        {"speaker": "host",  "text": "Peki bu taşları siz mi seçiyorsunuz, yoksa nasıl oluyor?"},
        {"speaker": "guest", "text": "Yok, seçmiyoruz aslında. Malzeme konuşur, biz sadece dinleriz."},
        {"speaker": "host",  "text": "Peki insanlar bunu fark ediyor mu?"},
        {"speaker": "guest", "text": "Fark edenler oluyor tabii. Kalıp yok çünkü, tekrar yok."},
    ],
    detail="A warm sunlit artisan studio with a raw wooden table, shelves of "
           "stone beads and a plant in the background.",
    product_desc="a shell-chip necklace with deep magenta accent stones",
    out_dir="out",
)
```

## Gereksinimler

- `FAL_KEY` ortam değişkeni
- Sistemde `ffmpeg` / `ffprobe`
- `pip install fal-client`

## Entegrasyon notu

**Bu fonksiyonlar bloke eder.** Bir Veo çağrısı ~50 saniye; 4 planlı podcast
~4-5 dakika sürüyor. Web isteği içinden değil, kuyruk/worker içinden çağrılmalı.
İlerleme takibi için `on_progress=callable` verilebilir.

## Kullanılan modeller

| Adım | Model | Fiyat |
|---|---|---|
| Sahne karesi | `fal-ai/nano-banana-2/edit` | $0.08 / görsel |
| Video + Türkçe konuşma | `fal-ai/veo3.1/lite/image-to-video` | $0.05 / sn (720p, sesli) |
| Kalite doğrulama | `fal-ai/elevenlabs/speech-to-text/scribe-v2` | ~$0.001 |
| Kurgu | ffmpeg | — |

Veo tek çağrıda **en fazla 8 saniye** üretiyor (4/6/8). Daha uzun video birden
fazla plandan birleştirilir.

## Üretim kuralları

Aşağıdakilerin hepsi deneyerek öğrenildi ve kodda uygulanıyor:

1. **Metin süreyi doldurmalı.** Veo boş kalan süreyi doldurmak zorunda
   hissediyor: tek kişi varsa "eee" der, **iki kişi varsa diğerine cümle
   uydurur**. Türkçe ~2.5 kelime/saniye ile hesaplanıyor.
2. **Tek konuşmacı şartı** prompt'ta açıkça yazılmalı — diğerinin ağzı kapalı,
   ikinci ses duyulmaz.
3. **Konuşma planı yakın plan olmalı.** Yüz kadrajın ~%20'sinde kalınca ağız
   hareketi mekanikleşiyor; ~%50'de sorun kalkıyor.
4. **Mikrofon ağzı kapatmamalı** — çene altına, aşağıdan açılı.
5. **Kamera hareketi isteme.** "Hafifçe yakınlaş" dendiğinde gerçekten zoom
   yapıyor ve görüntü bozuluyor.
6. **Konuşma planında ek eylem isteme** (el hareketi, ürüne dokunma) —
   performansı yüze bırak.
7. **180 derece kuralı** ters açıda korunmalı; ön plandaki kişi taraf değiştirir.
8. **Ürün tek kişide kalmalı** — ters açı karesinde sunucuya ürün takılmaması
   açıkça belirtilmeli.
9. **Ses birleştirmede çapraz geçiş kullanma.** Her `acrossfade` sesi kısaltıyor,
   video kısalmadığı için dudak senkronu kayıyor ve kayma planlar boyunca
   birikiyor. Düz ekleme + parça kenarlarında kısa fade.
10. **Açılıştaki çift atağı kes.** Veo bazen ilk heceyi iki kez patlatıyor
    ("pp-peki"); kod bunu ölçüp otomatik kırpıyor.

## Kalite kapısının sınırı

Otomatik yakalananlar: uydurulmuş kelime, ikinci konuşmacı, sondaki doldurma
sesi, açılış patlaması, senkron kayması, süre uyumsuzluğu.

**Yakalanamayan: dudak senkronu kalitesi.** Üç farklı ölçüm yöntemi denendi,
hiçbiri ayırt edemedi. Bu kontrol insanda kalıyor.

Ayrıca ses dökümü %100 değil — aynı ses iki kez döktürüldüğünde farklı sonuç
verebiliyor. Rapordaki uyarılar bu yüzden kesin değil, gösterge.
