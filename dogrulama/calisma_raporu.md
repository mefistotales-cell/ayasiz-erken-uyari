# Ayaz çalışma raporu

Üretildi: 2026-12-23T21:54Z

## Kaynak sağlığı

| Kaynak | Durum | Veri yaşı (sa) | 7 günde çalışma / hata |
|---|---|---|---|
| aifs | tamam | 0.0 | 21 / 0 |
| bulten | tamam | 0.0 | 21 / 0 |
| ens | tamam | 0.0 | 21 / 0 |
| gefs | tamam | 0.0 | 21 / 0 |
| kayit | tamam | 0.0 | 21 / 0 |
| lst | tamam | 0.0 | 21 / 0 |
| met | tamam | 0.0 | 21 / 0 |
| metar | tamam | 0.0 | 21 / 4 |
| synop | tamam | 0.0 | 21 / 0 |
| ttb | tamam | 0.0 | 332 / 0 |

## Ölçüm

- METAR: 4 istasyon, son 7 gecede 24 sayılan gece ölçümü
- SYNOP: 7 istasyon, son 7 gecede 42 sayılan gece ölçümü
- TTB: 6 istasyon, son 7 gecede 30 sayılan gece ölçümü

| TTB istasyonu | Son ölçüm | Veri yaşı (sa) | Son 24 saatte saat | Teşhis |
|---|---|---|---|---|
| Ali Efendioğlu | 2026-12-23T23:00:01+03:00 | 1.9 | 23 | tamam |
| Hacıbozan | 2026-12-24T00:45:16+03:00 | 0.1 | 13 | tamam |
| Camilimanda | 2026-12-23T23:00:01+03:00 | 1.9 | 23 | tamam |
| Deliminnet | 2026-12-24T00:00:16+03:00 | 0.9 | 24 | tamam |
| Özlüce | 2026-12-24T00:00:08+03:00 | 0.9 | 24 | tamam |
| Verimli İklim İstasyonu | 2026-12-23T23:00:01+03:00 | 1.9 | 20 | tamam |

## Doğruluk (tahmin − ölçüm, °C)

Kalite standardından geçen istasyonlar: LTAF, LTAG, LTDA, LTDB, SYN:17320, SYN:17330, SYN:17340, SYN:17355, SYN:17370, TTB:00204B2B, TTB:00204B86, TTB:00204BA6, TTB:00204D62, TTB:00212B8D. Eşleşen istasyon × gece × kaynak: 298.

| Kaynak | Tüm eşleşmeler (n, sapma, OMH) | Ortak geceler (n, sapma, OMH) |
|---|---|---|
| ECMWF AIFS | 72, 1.17, 2.57 | 72, 1.17, 2.57 |
| ECMWF ENS | 72, 0.61, 2.1 | 72, 0.61, 2.1 |
| NOAA GEFS | 77, 1.53, 2.99 | 72, 1.87, 2.96 |
| MET Norway | 77, 0.24, 2.24 | 72, 0.42, 2.21 |

## Canlı test ve öğrenme

- Sınanan gece: 72; don olayı: 10 / gereken 30
- Öğrenme bulguları: {'dogrulandi': 0, 'aday': 5, 'silinen_toplam': 0} (yalnız doğrulanan bulgu bültene uygulanır)
