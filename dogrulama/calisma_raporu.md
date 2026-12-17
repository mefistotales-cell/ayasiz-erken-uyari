# Ayaz çalışma raporu

Üretildi: 2026-12-17T21:56Z

## Kaynak sağlığı

| Kaynak | Durum | Veri yaşı (sa) | 7 günde çalışma / hata |
|---|---|---|---|
| aifs | tamam | 0.1 | 13 / 0 |
| bulten | tamam | 0.1 | 10 / 0 |
| ens | tamam | 0.1 | 13 / 0 |
| gefs | tamam | 0.1 | 13 / 0 |
| kayit | tamam | 0.1 | 13 / 0 |
| lst | tamam | 0.1 | 13 / 0 |
| met | tamam | 0.1 | 13 / 0 |
| metar | tamam | 0.1 | 13 / 0 |
| synop | tamam | 0.1 | 11 / 0 |
| ttb | tamam | 0.1 | 72 / 0 |

## Ölçüm

- METAR: 4 istasyon, son 7 gecede 23 sayılan gece ölçümü
- SYNOP: 7 istasyon, son 7 gecede 21 sayılan gece ölçümü
- TTB: 6 istasyon, son 7 gecede 7 sayılan gece ölçümü

| TTB istasyonu | Son ölçüm | Veri yaşı (sa) | Son 24 saatte saat | Teşhis |
|---|---|---|---|---|
| Ali Efendioğlu | 2026-12-18T00:00:01+03:00 | 0.9 | 24 | tamam |
| Hacıbozan | 2026-12-18T00:45:16+03:00 | 0.1 | 12 | tamam |
| Camilimanda | 2026-12-18T00:00:02+03:00 | 0.9 | 24 | tamam |
| Deliminnet | 2026-12-18T00:00:15+03:00 | 0.9 | 24 | tamam |
| Özlüce | 2026-12-18T00:00:08+03:00 | 0.9 | 24 | tamam |
| Verimli İklim İstasyonu | 2026-12-17T23:00:01+03:00 | 1.9 | 21 | tamam |

## Doğruluk (tahmin − ölçüm, °C)

Kalite standardından geçen istasyonlar: LTAF, LTAG, LTDA, LTDB, SYN:17320, SYN:17330, SYN:17340, SYN:17355, SYN:17370. Eşleşen istasyon × gece × kaynak: 26.

| Kaynak | Tüm eşleşmeler (n, sapma, OMH) | Ortak geceler (n, sapma, OMH) |
|---|---|---|
| ECMWF AIFS | 4, 1.88, 1.88 | 4, 1.88, 1.88 |
| ECMWF ENS | 4, -1.45, 1.7 | 4, -1.45, 1.7 |
| NOAA GEFS | 9, -2.33, 2.47 | 4, -1.02, 1.32 |
| MET Norway | 9, -1.68, 2.01 | 4, -0.8, 1.25 |

## Canlı test ve öğrenme

- Sınanan gece: 4; don olayı: 0 / gereken 30
- Öğrenme bulguları: {'dogrulandi': 0, 'aday': 5, 'silinen_toplam': 0} (yalnız doğrulanan bulgu bültene uygulanır)
