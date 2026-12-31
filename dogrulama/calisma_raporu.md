# Ayaz çalışma raporu

Üretildi: 2026-12-31T21:54Z

## Kaynak sağlığı

| Kaynak | Durum | Veri yaşı (sa) | 7 günde çalışma / hata |
|---|---|---|---|
| aifs | tamam | 0.0 | 21 / 0 |
| bulten | tamam | 0.0 | 21 / 2 |
| ens | tamam | 0.0 | 21 / 0 |
| gefs | tamam | 0.0 | 21 / 0 |
| kayit | tamam | 0.0 | 21 / 0 |
| lst | tamam | 0.0 | 21 / 0 |
| met | tamam | 0.0 | 21 / 0 |
| metar | tamam | 0.0 | 21 / 0 |
| synop | tamam | 0.0 | 21 / 0 |
| ttb | tamam | 0.1 | 334 / 0 |

## Ölçüm

- METAR: 4 istasyon, son 7 gecede 24 sayılan gece ölçümü
- SYNOP: 7 istasyon, son 7 gecede 23 sayılan gece ölçümü
- TTB: 6 istasyon, son 7 gecede 30 sayılan gece ölçümü

| TTB istasyonu | Son ölçüm | Veri yaşı (sa) | Son 24 saatte saat | Teşhis |
|---|---|---|---|---|
| Ali Efendioğlu | 2027-01-01T00:00:01+03:00 | 0.9 | 23 | tamam |
| Hacıbozan | 2027-01-01T00:45:16+03:00 | 0.1 | 9 | tamam |
| Camilimanda | 2027-01-01T00:00:01+03:00 | 0.9 | 23 | tamam |
| Deliminnet | 2027-01-01T00:00:15+03:00 | 0.9 | 24 | tamam |
| Özlüce | 2027-01-01T00:00:09+03:00 | 0.9 | 24 | tamam |
| Verimli İklim İstasyonu | 2026-12-31T23:00:01+03:00 | 1.9 | 22 | tamam |

## Doğruluk (tahmin − ölçüm, °C)

Kalite standardından geçen istasyonlar: LTAF, LTAG, LTDA, LTDB, TTB:00204B2B, TTB:00204B86, TTB:00204BA6, TTB:00204D62, TTB:00212B8D. Eşleşen istasyon × gece × kaynak: 360.

| Kaynak | Tüm eşleşmeler (n, sapma, OMH) | Ortak geceler (n, sapma, OMH) |
|---|---|---|
| ECMWF AIFS | 90, 2.27, 2.66 | 90, 2.27, 2.66 |
| ECMWF ENS | 90, 1.01, 1.86 | 90, 1.01, 1.86 |
| NOAA GEFS | 90, 2.09, 2.92 | 90, 2.09, 2.92 |
| MET Norway | 90, 1.2, 1.81 | 90, 1.2, 1.81 |

## Canlı test ve öğrenme

- Sınanan gece: 90; don olayı: 9 / gereken 30
- Öğrenme bulguları: {'dogrulandi': 0, 'aday': 5, 'silinen_toplam': 0} (yalnız doğrulanan bulgu bültene uygulanır)
