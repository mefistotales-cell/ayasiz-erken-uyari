# Ayaz çalışma raporu

Üretildi: 2026-12-21T23:37Z

## Kaynak sağlığı

| Kaynak | Durum | Veri yaşı (sa) | 7 günde çalışma / hata |
|---|---|---|---|
| aifs | tamam | 0.3 | 25 / 0 |
| bulten | tamam | 0.3 | 22 / 0 |
| ens | tamam | 0.3 | 25 / 0 |
| gefs | tamam | 0.3 | 25 / 0 |
| kayit | tamam | 0.3 | 25 / 0 |
| lst | tamam | 0.3 | 25 / 0 |
| met | tamam | 0.3 | 25 / 0 |
| metar | hata_suruyor | 13.8 | 25 / 3 |
| synop | tamam | 0.3 | 23 / 0 |
| ttb | tamam | 0.3 | 263 / 0 |

## Ölçüm

- METAR: 4 istasyon, son 7 gecede 24 sayılan gece ölçümü
- SYNOP: 7 istasyon, son 7 gecede 42 sayılan gece ölçümü
- TTB: 6 istasyon, son 7 gecede 27 sayılan gece ölçümü

| TTB istasyonu | Son ölçüm | Veri yaşı (sa) | Son 24 saatte saat | Teşhis |
|---|---|---|---|---|
| Ali Efendioğlu | 2026-12-22T01:00:01+03:00 | 1.4 | 23 | tamam |
| Hacıbozan | 2026-12-22T01:45:16+03:00 | 0.6 | 11 | tamam |
| Camilimanda | 2026-12-22T01:00:01+03:00 | 1.4 | 23 | tamam |
| Deliminnet | 2026-12-22T02:00:16+03:00 | 0.4 | 24 | tamam |
| Özlüce | 2026-12-22T02:00:09+03:00 | 0.4 | 24 | tamam |
| Verimli İklim İstasyonu | 2026-12-22T01:00:01+03:00 | 1.4 | 20 | tamam |

## Doğruluk (tahmin − ölçüm, °C)

Kalite standardından geçen istasyonlar: LTAF, LTAG, LTDA, LTDB, SYN:17320, SYN:17330, SYN:17340, SYN:17355, SYN:17370, TTB:00204B2B, TTB:00204B86, TTB:00204BA6, TTB:00204D62, TTB:00212B8D. Eşleşen istasyon × gece × kaynak: 210.

| Kaynak | Tüm eşleşmeler (n, sapma, OMH) | Ortak geceler (n, sapma, OMH) |
|---|---|---|
| ECMWF AIFS | 50, 0.92, 2.34 | 50, 0.92, 2.34 |
| ECMWF ENS | 50, 0.28, 1.95 | 50, 0.28, 1.95 |
| NOAA GEFS | 55, 0.87, 2.65 | 50, 1.3, 2.57 |
| MET Norway | 55, -0.06, 2.11 | 50, 0.17, 2.06 |

## Canlı test ve öğrenme

- Sınanan gece: 50; don olayı: 8 / gereken 30
- Öğrenme bulguları: {'dogrulandi': 0, 'aday': 5, 'silinen_toplam': 0} (yalnız doğrulanan bulgu bültene uygulanır)
