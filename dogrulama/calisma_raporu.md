# Ayaz çalışma raporu

Üretildi: 2027-01-02T09:55Z

## Kaynak sağlığı

| Kaynak | Durum | Veri yaşı (sa) | 7 günde çalışma / hata |
|---|---|---|---|
| aifs | tamam | 0.1 | 19 / 0 |
| bulten | tamam | 0.1 | 19 / 1 |
| ens | tamam | 0.1 | 19 / 0 |
| gefs | tamam | 0.1 | 19 / 0 |
| kayit | tamam | 0.1 | 19 / 0 |
| lst | tamam | 0.1 | 19 / 0 |
| met | tamam | 0.1 | 19 / 0 |
| metar | tamam | 0.1 | 19 / 0 |
| synop | tamam | 0.1 | 19 / 0 |
| ttb | tamam | 0.1 | 334 / 0 |

## Ölçüm

- METAR: 4 istasyon, son 7 gecede 28 sayılan gece ölçümü
- SYNOP: 7 istasyon, son 7 gecede 30 sayılan gece ölçümü
- TTB: 6 istasyon, son 7 gecede 35 sayılan gece ölçümü

| TTB istasyonu | Son ölçüm | Veri yaşı (sa) | Son 24 saatte saat | Teşhis |
|---|---|---|---|---|
| Ali Efendioğlu | 2027-01-02T12:00:01+03:00 | 0.9 | 24 | tamam |
| Hacıbozan | 2027-01-02T01:15:16+03:00 | 11.6 | 11 | cihaz haberleşmiyor: enerji (pil, panel) ya da bağlantı kesintisi olası, yerinde bakım gerekir |
| Camilimanda | 2027-01-02T12:00:01+03:00 | 0.9 | 23 | tamam |
| Deliminnet | 2027-01-02T12:00:16+03:00 | 0.9 | 24 | tamam |
| Özlüce | 2027-01-02T12:00:09+03:00 | 0.9 | 24 | tamam |
| Verimli İklim İstasyonu | 2027-01-02T12:00:01+03:00 | 0.9 | 23 | tamam |

## Doğruluk (tahmin − ölçüm, °C)

Kalite standardından geçen istasyonlar: LTAF, LTAG, LTDA, LTDB, SYN:17320, SYN:17340, SYN:17355, SYN:17370, TTB:00204B2B, TTB:00204B86, TTB:00204BA6, TTB:00204D62, TTB:00212B8D. Eşleşen istasyon × gece × kaynak: 624.

| Kaynak | Tüm eşleşmeler (n, sapma, OMH) | Ortak geceler (n, sapma, OMH) |
|---|---|---|
| ECMWF AIFS | 154, 1.02, 2.38 | 154, 1.02, 2.38 |
| ECMWF ENS | 154, 0.2, 1.99 | 154, 0.2, 1.99 |
| NOAA GEFS | 158, 1.07, 2.64 | 154, 1.18, 2.63 |
| MET Norway | 158, 0.2, 2.0 | 154, 0.27, 1.98 |

## Canlı test ve öğrenme

- Sınanan gece: 154; don olayı: 11 / gereken 30
- Öğrenme bulguları: {'dogrulandi': 0, 'aday': 5, 'silinen_toplam': 0} (yalnız doğrulanan bulgu bültene uygulanır)
