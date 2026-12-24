# Ayaz çalışma raporu

Üretildi: 2026-12-24T22:24Z

## Kaynak sağlığı

| Kaynak | Durum | Veri yaşı (sa) | 7 günde çalışma / hata |
|---|---|---|---|
| aifs | tamam | 0.0 | 22 / 0 |
| bulten | hata_suruyor | 1.0 | 22 / 2 |
| ens | tamam | 0.0 | 22 / 0 |
| gefs | tamam | 0.0 | 22 / 0 |
| kayit | tamam | 0.0 | 22 / 0 |
| lst | tamam | 0.0 | 22 / 0 |
| met | tamam | 0.0 | 22 / 0 |
| metar | tamam | 0.0 | 22 / 4 |
| synop | tamam | 0.0 | 22 / 0 |
| ttb | tamam | 0.0 | 332 / 0 |

## Ölçüm

- METAR: 4 istasyon, son 7 gecede 24 sayılan gece ölçümü
- SYNOP: 7 istasyon, son 7 gecede 42 sayılan gece ölçümü
- TTB: 6 istasyon, son 7 gecede 30 sayılan gece ölçümü

| TTB istasyonu | Son ölçüm | Veri yaşı (sa) | Son 24 saatte saat | Teşhis |
|---|---|---|---|---|
| Ali Efendioğlu | 2026-12-25T00:00:01+03:00 | 1.4 | 23 | tamam |
| Hacıbozan | 2026-12-25T01:15:16+03:00 | 0.1 | 10 | tamam |
| Camilimanda | 2026-12-25T00:00:01+03:00 | 1.4 | 23 | tamam |
| Deliminnet | 2026-12-25T01:00:16+03:00 | 0.4 | 24 | tamam |
| Özlüce | 2026-12-25T01:00:09+03:00 | 0.4 | 24 | tamam |
| Verimli İklim İstasyonu | 2026-12-25T01:00:01+03:00 | 0.4 | 20 | tamam |

## Doğruluk (tahmin − ölçüm, °C)

Kalite standardından geçen istasyonlar: LTAF, LTAG, LTDA, LTDB, SYN:17320, SYN:17330, SYN:17340, SYN:17355, SYN:17370, TTB:00204B2B, TTB:00204B86, TTB:00204BA6, TTB:00204D62, TTB:00212B8D. Eşleşen istasyon × gece × kaynak: 342.

| Kaynak | Tüm eşleşmeler (n, sapma, OMH) | Ortak geceler (n, sapma, OMH) |
|---|---|---|
| ECMWF AIFS | 83, 1.16, 2.5 | 83, 1.16, 2.5 |
| ECMWF ENS | 83, 0.69, 2.1 | 83, 0.69, 2.1 |
| NOAA GEFS | 88, 1.62, 2.97 | 83, 1.92, 2.94 |
| MET Norway | 88, 0.33, 2.16 | 83, 0.49, 2.13 |

## Canlı test ve öğrenme

- Sınanan gece: 83; don olayı: 10 / gereken 30
- Öğrenme bulguları: {'dogrulandi': 0, 'aday': 5, 'silinen_toplam': 0} (yalnız doğrulanan bulgu bültene uygulanır)
