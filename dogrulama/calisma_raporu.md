# Ayaz çalışma raporu

Üretildi: 2026-12-17T10:56Z

## Kaynak sağlığı

| Kaynak | Durum | Veri yaşı (sa) | 7 günde çalışma / hata |
|---|---|---|---|
| aifs | tamam | 0.1 | 12 / 0 |
| bulten | tamam | 0.1 | 9 / 0 |
| ens | tamam | 0.1 | 12 / 0 |
| gefs | tamam | 0.1 | 12 / 0 |
| kayit | tamam | 0.1 | 12 / 0 |
| lst | tamam | 0.1 | 12 / 0 |
| met | tamam | 0.1 | 12 / 0 |
| metar | tamam | 0.1 | 12 / 0 |
| synop | tamam | 0.1 | 10 / 0 |
| ttb | tamam | 0.1 | 50 / 0 |

## Ölçüm

- METAR: 4 istasyon, son 7 gecede 23 sayılan gece ölçümü
- SYNOP: 7 istasyon, son 7 gecede 21 sayılan gece ölçümü
- TTB: 6 istasyon, son 7 gecede 7 sayılan gece ölçümü

| TTB istasyonu | Son ölçüm | Veri yaşı (sa) | Son 24 saatte saat | Teşhis |
|---|---|---|---|---|
| Ali Efendioğlu | 2026-12-17T13:00:01+03:00 | 0.9 | 24 | tamam |
| Hacıbozan | 2026-12-17T11:45:16+03:00 | 2.1 | 12 | tamam |
| Camilimanda | 2026-12-17T12:00:01+03:00 | 1.9 | 22 | tamam |
| Deliminnet | 2026-12-17T13:00:16+03:00 | 0.9 | 24 | tamam |
| Özlüce | 2026-12-17T13:00:08+03:00 | 0.9 | 24 | tamam |
| Verimli İklim İstasyonu | 2026-12-17T13:00:01+03:00 | 0.9 | 24 | tamam |

## Doğruluk (tahmin − ölçüm, °C)

Kalite standardından geçen istasyonlar: LTAF, LTAG, LTDA, LTDB, SYN:17320, SYN:17330, SYN:17340, SYN:17355, SYN:17370, TTB:00204B2B, TTB:00204B86. Eşleşen istasyon × gece × kaynak: 34.

| Kaynak | Tüm eşleşmeler (n, sapma, OMH) | Ortak geceler (n, sapma, OMH) |
|---|---|---|
| ECMWF AIFS | 6, 2.81, 2.81 | 6, 2.81, 2.81 |
| ECMWF ENS | 6, -0.2, 1.9 | 6, -0.2, 1.9 |
| NOAA GEFS | 11, -1.61, 2.32 | 6, -0.14, 1.43 |
| MET Norway | 11, -0.85, 2.17 | 6, 0.43, 1.8 |

## Canlı test ve öğrenme

- Sınanan gece: 6; don olayı: 0 / gereken 30
- Öğrenme bulguları: {'dogrulandi': 0, 'aday': 5, 'silinen_toplam': 0} (yalnız doğrulanan bulgu bültene uygulanır)
