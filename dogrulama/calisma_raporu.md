# Ayaz çalışma raporu

Üretildi: 2026-12-22T21:55Z

## Kaynak sağlığı

| Kaynak | Durum | Veri yaşı (sa) | 7 günde çalışma / hata |
|---|---|---|---|
| aifs | tamam | 0.1 | 29 / 0 |
| bulten | tamam | 0.1 | 26 / 0 |
| ens | tamam | 0.1 | 29 / 0 |
| gefs | tamam | 0.1 | 29 / 0 |
| kayit | tamam | 0.1 | 29 / 0 |
| lst | tamam | 0.1 | 29 / 0 |
| met | tamam | 0.1 | 29 / 0 |
| metar | tamam | 0.1 | 29 / 4 |
| synop | tamam | 0.1 | 27 / 0 |
| ttb | tamam | 0.1 | 308 / 0 |

## Ölçüm

- METAR: 4 istasyon, son 7 gecede 24 sayılan gece ölçümü
- SYNOP: 7 istasyon, son 7 gecede 42 sayılan gece ölçümü
- TTB: 6 istasyon, son 7 gecede 30 sayılan gece ölçümü

| TTB istasyonu | Son ölçüm | Veri yaşı (sa) | Son 24 saatte saat | Teşhis |
|---|---|---|---|---|
| Ali Efendioğlu | 2026-12-23T00:00:01+03:00 | 0.9 | 24 | tamam |
| Hacıbozan | 2026-12-23T00:45:16+03:00 | 0.1 | 9 | tamam |
| Camilimanda | 2026-12-23T00:00:01+03:00 | 0.9 | 23 | tamam |
| Deliminnet | 2026-12-23T00:00:15+03:00 | 0.9 | 24 | tamam |
| Özlüce | 2026-12-23T00:00:08+03:00 | 0.9 | 24 | tamam |
| Verimli İklim İstasyonu | 2026-12-22T23:00:01+03:00 | 1.9 | 22 | tamam |

## Doğruluk (tahmin − ölçüm, °C)

Kalite standardından geçen istasyonlar: LTAF, LTAG, LTDA, LTDB, SYN:17320, SYN:17330, SYN:17340, SYN:17355, SYN:17370, TTB:00204B2B, TTB:00204B86, TTB:00204BA6, TTB:00204D62, TTB:00212B8D. Eşleşen istasyon × gece × kaynak: 254.

| Kaynak | Tüm eşleşmeler (n, sapma, OMH) | Ortak geceler (n, sapma, OMH) |
|---|---|---|
| ECMWF AIFS | 61, 1.03, 2.45 | 61, 1.03, 2.45 |
| ECMWF ENS | 61, 0.45, 2.01 | 61, 0.45, 2.01 |
| NOAA GEFS | 66, 1.22, 2.81 | 61, 1.6, 2.77 |
| MET Norway | 66, 0.09, 2.16 | 61, 0.3, 2.12 |

## Canlı test ve öğrenme

- Sınanan gece: 61; don olayı: 9 / gereken 30
- Öğrenme bulguları: {'dogrulandi': 0, 'aday': 5, 'silinen_toplam': 0} (yalnız doğrulanan bulgu bültene uygulanır)
