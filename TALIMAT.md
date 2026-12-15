# Ayaz erken uyarı: motor ve uydu için talimat

Bu depo Çukurova için erken uyarı sisteminin (Ayaz) tek kaynağıdır. Bu belge, Ayaz'ı **kullanacak** ya da Ayaz'a
**veri sağlayacak** motorlar (AgroEngine) ve uydu katmanı için bağlayıcı kuralları ve arayüzü tanımlar.

## Hedef ve sıra

1. **Çalışan bir don uyarı motoru.** (Şu an: `ayaz/` bülteni günde iki kez, 34 nokta.)
2. **Gerçek verilerle doğruluk testleri.** (Şu an: `erken_uyari/dogrulama.py`, ECMWF ENS × METAR, iki kış.)
3. **Kuraklık, aşırı yağış ve diğer riskler.** Don motoru doğrulanmadan yeni risk motoru yayına girmez.
4. **Çiftçinin güvenebileceği erken uyarı platformu.**

Bir adım bitmeden sonrakine geçilmez. "Bitti", ölçülmüş doğrulukla kanıtlanmış demektir.

## Depo düzeni

| Klasör | Ne yapar | Kaynak |
|---|---|---|
| `ayaz/` | Yayındaki bülten: 34 nokta, 5 gece don, 7 gün yağış, 30 gün kuraklık | MET Norway (CC BY 4.0), NASA POWER |
| `erken_uyari/ens.py` | ECMWF topluluk tahmini (50 üye): gece en düşük olasılığı, %10–%90 aralık, güven | ECMWF açık veri (CC BY 4.0) |
| `erken_uyari/gozlem.py` | Gerçekleşen gece en düşüğü | METAR: aviationweather.gov (canlı), IEM (arşiv) |
| `erken_uyari/dogrulama.py` | Tahmin-gerçekleşme ölçümü, geriye dönük test, istasyon sapma düzeltmesi | yukarıdakiler |
| `config/` | Eşikler, noktalar, METAR istasyonları | her değerin kaynağı dosyada yazılı |

Yayın akışı: cukurovadefteri.com deposundaki `Ayaz bülteni` iş akışı bu deponun `main` dalını çeker, bülteni üretir,
denetler ve siteye yazar. Bu depo siteye kendisi yazmaz.

## Herkes için değişmez kurallar

1. **Kaynaksız eşik yok.** Ürün ve gelişme dönemine özgü kritik sıcaklıklar yalnız kaynağıyla (yayın, sayfa, tablo)
   `config/esikler.json` → `urun_esikleri` altına girer. Modelleme seçimi olan sınırlar (ör. güven yayılımı 2/4 °C)
   dosyada "modelleme seçimi" diye işaretlenir.
2. **Model ölçüm değildir.** Her değer kökeniyle etiketlenir: `tahmin` (MET, ECMWF), `yeniden_analiz` (ERA5-Land, AgERA5,
   NASA POWER), `olcum` (METAR, istasyon), `uydu` (yüzey sıcaklığı). Uydu yüzey sıcaklığı hava sıcaklığı diye yazılmaz.
3. **MGM taranmaz.** MGM ham verisi yazılı yeniden dağıtım izni olmadan okunmaz ve depoya girmez. NOAA'nın yeniden
   yayımladığı METAR/ISD kullanılabilir; kökeninin MGM/DHMİ olduğu yazılır.
4. **Her uyarı kaydedilir, sonradan ölçülür.** Verilen her uyarı (nokta, gece, olasılık, seviye, kaynak, koşu zamanı)
   tahmin-gerçekleşme kaydına girer; gözlem gelince sonuç yazılır. Bu kayıt Ayaz'ın en değerli verisidir; silinmez,
   geriye dönük düzeltilmez.
5. **Çelişki saklanmaz.** Kaynaklar (MET, ECMWF, ileride ICON/GFS) gece en düşüğünde birbirinden ayrışırsa bu bültende
   gösterilir ve güven bir kademe düşer. Ayrışma ölçütü ve kademesi `config/esikler.json` → `ens` altında tanımlanır.
6. **Gelecek bilgisi sızmaz.** Doğrulamada bir gecenin düzeltmesi yalnız o geceden önceki verilerle hesaplanır.
7. **Bağımsız alt motorlar.** Don, kuraklık, aşırı yağış ve bitki stresi ayrı modüllerdir; aynı arayüzü uygular
   (aşağıda). Biri hata verirse diğerleri ve bülten çalışmaya devam eder; hata `hatalar` listesine yazılır.
8. **Anlaşılır bildirim.** Uyarı "risk yüksek" demekle kalmaz: hangi ürün, hangi köy/ilçe, hangi gece ve saat aralığı,
   ne kadar olası, ne kadar güvenilir ve hangi kaynağa dayandığı yazılır.

## Alt motor arayüzü

Her risk motoru bir Python modülüdür ve şu işlevi sağlar:

```python
def degerlendir(nokta: dict, simdi: datetime, kaynaklar: dict) -> dict:
    """Dönüş:
    {
      "risk": "don" | "kuraklik" | "asiri_yagis" | "bitki_stresi",
      "donemler": [{"bas": ISO, "bit": ISO, "seviye": "dusuk|orta|yuksek|veri_yok",
                    "olasilik_yuzde": int | None, "aralik": [p10, p50, p90] | None,
                    "guven": "dusuk|orta|yuksek", "gerekce": str}],
      "kaynaklar": [{"ad": str, "koken": "tahmin|olcum|yeniden_analiz|uydu", "zaman": ISO}],
      "celiskiler": [str],
      "urunler": [{"urun": str, "donem": str, "esik_c": float, "kaynak": str, "seviye": str}]
    }"""
```

`urunler` yalnız kaynaklı eşik varsa doldurulur. Yeni motor, kendi doğrulama ölçütleri ölçülmeden bültene girmez.

## Motor (AgroEngine) için talimat

1. **AgroEngine Ayaz'ı yalnız okur.** Kaynak: `https://www.cukurovadefteri.com/ayaz/gunluk.json` (yayındaki bülten) ve bu
   deponun `veri/dogrulama/` dosyaları. AgroEngine bu depoya ve siteye yazmaz.
2. **AgroEngine'in Ayaz'a katkısı veri dosyasıdır, kod değil.** Geçmiş sezon karşılaştırması için ERA5-Land, AgERA5 ve
   Karaoğlu 2014 don takvimi özetleri, AgroEngine'de üretilip sürümlü bir dosya (ör. GitHub Release eki, SHA-256 ile)
   olarak verilir; Ayaz bunu okur. Dosyada kaynak, lisans, köken türü ve üretim tarihi bulunur.
3. **`claude/ayaz-sunucu` dalı birleştirilmez.** Ayaz'ın kodu artık bu depodadır. O dal yalnız geçmiş kaydıdır; kapatma
   kararı depo sahibinindir.
4. **Stres testi sırasında değişiklik yok.** AgroEngine sunucusunda test sürerken (`LIVE_STATUS.json` → `bitis`) `main`
   birleştirmesi, sunucu kurulumu ya da servis yeniden başlatması yapılmaz. Ayaz'ın çalışması sunucuya bağlı değildir.
5. **Kaynak keşfi.** AgroEngine yeni bir meteoroloji ya da istasyon kaynağı bulursa (ör. TARBİL, il müdürlüğü ağı),
   bunu Ayaz'a kaynak adayı olarak bildirir: adres, lisans, robots durumu, örnek veri, gecikme. Ayaz'a doğrudan
   bağlanmaz; ekleme kararı doğrulamadan sonra verilir.

## Uydu katmanı için talimat

Amaç: köy ve parsel ölçeğinde **mikroklima düzeltmesi**: hangi nokta komşusundan sistematik olarak daha soğuk.

1. **Konum:** `erken_uyari/uydu/` altında bağımsız alt motor. Çıktısı nokta başına `ofset_c` (gece en düşüğüne eklenecek
   düzeltme, °C), `guven` ve `dayanak` (kaç gece, hangi dönem). Tahminin yerine geçmez, yalnız düzeltir.
2. **Veri:**
   - Gece yüzey sıcaklığı (LST): MODIS (MOD11A1/MYD11A1) ve VIIRS (VNP21A1N), NASA Earthdata. Hesap anahtarı gerekir;
     anahtar yalnız ortam sırrı olarak verilir, depoya ve günlüğe yazılmaz.
   - Yükseklik: Copernicus DEM GLO-30 (AWS Açık Veri). Çukur ve vadi tabanı (soğuk hava birikimi) göstergesi.
   - Arazi örtüsü: ESA WorldCover (AgroEngine'de mevcut; veri dosyası olarak alınır).
3. **Yöntem:** Açık ve sakin gecelerde (bulut ≤ %30, rüzgâr ≤ 2 m/s) nokta LST'sinin, çevresindeki 10 km halkanın
   ortalamasından farkı; en az 3 kış, en az 30 gece. Bulutlu piksel ve kalite işareti kötü gözlem atılır.
4. **Kural:** LST yüzey sıcaklığıdır, 2 m hava sıcaklığı değildir. Mutlak değer olarak bültene yazılmaz; yalnız
   noktalar arası **fark** olarak kullanılır ve METAR istasyonlarında (LTAF, LTAG, LTDB, LTDA) sınanır. Örnek:
   İncirlik ile Adana Havalimanı arası ölçülen fark (23 Şubat 2025: −7 ve −3 °C) uydu ofsetiyle yeniden üretilebiliyorsa
   ofset kabul edilir.
5. **Kabul:** Uydu ofseti, geriye dönük testte ortalama mutlak hatayı düşürmüyorsa ya da don yakalama oranını
   artırmıyorsa bültene girmez. Sonuç `veri/dogrulama/` altına yazılır.

## Yayına alma ölçütleri

Bir motor ya da düzeltme yayındaki bültene ancak şu ölçütler geriye dönük testte, en az iki kış üzerinde ölçülüp
`veri/dogrulama/` altına yazıldıktan sonra girer:

- Ortalama mutlak hata (gece en düşüğü) ve sapma, istasyon ve öncü süre başına.
- Don olayı (≤ 0 °C ve ≤ 2 °C) için yakalama oranı, yanlış alarm oranı ve Brier puanı.
- Kapsama: ölçümün %10–%90 aralığına düşme oranı.

Sayısal kabul sınırları (ör. "yakalama ≥ %80") ilk tam doğrulama raporundan sonra depo sahibi tarafından belirlenir ve
bu bölüme yazılır. O zamana kadar ölçütler yalnız raporlanır.
