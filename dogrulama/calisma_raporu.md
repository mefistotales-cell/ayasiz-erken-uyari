# Ayaz çalışma raporu

Üretildi: 2026-12-25T21:35Z

## Kaynak sağlığı

| Kaynak | Durum | Veri yaşı (sa) | 7 günde çalışma / hata |
|---|---|---|---|
| aifs | tamam | 0.1 | 23 / 0 |
| bulten | tamam | 0.1 | 23 / 2 |
| ens | tamam | 0.1 | 23 / 0 |
| gefs | tamam | 0.1 | 23 / 0 |
| kayit | tamam | 0.1 | 23 / 0 |
| lst | tamam | 0.1 | 23 / 0 |
| met | tamam | 0.1 | 23 / 0 |
| metar | tamam | 0.1 | 23 / 4 |
| synop | tamam | 0.1 | 23 / 0 |
| ttb | tamam | 0.2 | 332 / 0 |

## Ölçüm

- METAR: 4 istasyon, son 7 gecede 24 sayılan gece ölçümü
- SYNOP: 7 istasyon, son 7 gecede 42 sayılan gece ölçümü
- TTB: 6 istasyon, son 7 gecede 30 sayılan gece ölçümü

| TTB istasyonu | Son ölçüm | Veri yaşı (sa) | Son 24 saatte saat | Teşhis |
|---|---|---|---|---|
| Ali Efendioğlu | 2026-12-26T00:00:01+03:00 | 0.4 | 24 | tamam |
| Hacıbozan | 2026-12-26T00:15:15+03:00 | 0.1 | 10 | tamam |
| Camilimanda | 2026-12-26T00:00:01+03:00 | 0.4 | 24 | tamam |
| Deliminnet | 2026-12-26T00:00:16+03:00 | 0.4 | 24 | tamam |
| Özlüce | 2026-12-26T00:00:09+03:00 | 0.4 | 24 | tamam |
| Verimli İklim İstasyonu | 2026-12-25T23:00:01+03:00 | 1.4 | 21 | tamam |

## Doğruluk (tahmin − ölçüm, °C)

Kalite standardından geçen istasyonlar: LTAF, LTAG, LTDA, LTDB, SYN:17320, SYN:17330, SYN:17340, SYN:17355, SYN:17370, TTB:00204B2B, TTB:00204B86, TTB:00204BA6, TTB:00204D62, TTB:00212B8D. Eşleşen istasyon × gece × kaynak: 386.

| Kaynak | Tüm eşleşmeler (n, sapma, OMH) | Ortak geceler (n, sapma, OMH) |
|---|---|---|
| ECMWF AIFS | 94, 0.98, 2.53 | 94, 0.98, 2.53 |
| ECMWF ENS | 94, 0.49, 2.19 | 94, 0.49, 2.19 |
| NOAA GEFS | 99, 1.34, 2.95 | 94, 1.59, 2.93 |
| MET Norway | 99, 0.2, 2.21 | 94, 0.34, 2.19 |

## Canlı test ve öğrenme

- Sınanan gece: 94; don olayı: 10 / gereken 30
- Öğrenme bulguları: {'dogrulandi': 0, 'aday': 5, 'silinen_toplam': 0} (yalnız doğrulanan bulgu bültene uygulanır)
