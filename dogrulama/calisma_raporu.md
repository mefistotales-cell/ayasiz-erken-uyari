# Ayaz çalışma raporu

Üretildi: 2027-01-01T21:53Z

## Kaynak sağlığı

| Kaynak | Durum | Veri yaşı (sa) | 7 günde çalışma / hata |
|---|---|---|---|
| aifs | tamam | 0.0 | 19 / 0 |
| bulten | tamam | 0.0 | 19 / 1 |
| ens | tamam | 0.0 | 19 / 0 |
| gefs | tamam | 0.0 | 19 / 0 |
| kayit | tamam | 0.0 | 19 / 0 |
| lst | tamam | 0.0 | 19 / 0 |
| met | tamam | 0.0 | 19 / 0 |
| metar | tamam | 0.0 | 19 / 0 |
| synop | tamam | 0.0 | 19 / 0 |
| ttb | tamam | 0.0 | 334 / 0 |

## Ölçüm

- METAR: 4 istasyon, son 7 gecede 24 sayılan gece ölçümü
- SYNOP: 7 istasyon, son 7 gecede 23 sayılan gece ölçümü
- TTB: 6 istasyon, son 7 gecede 30 sayılan gece ölçümü

| TTB istasyonu | Son ölçüm | Veri yaşı (sa) | Son 24 saatte saat | Teşhis |
|---|---|---|---|---|
| Ali Efendioğlu | 2027-01-02T00:00:01+03:00 | 0.9 | 24 | tamam |
| Hacıbozan | 2027-01-01T22:00:15+03:00 | 2.9 | 22 | tamam |
| Camilimanda | 2027-01-02T00:00:01+03:00 | 0.9 | 24 | tamam |
| Deliminnet | 2027-01-02T00:00:16+03:00 | 0.9 | 24 | tamam |
| Özlüce | 2027-01-01T23:00:09+03:00 | 1.9 | 23 | tamam |
| Verimli İklim İstasyonu | 2027-01-01T23:00:01+03:00 | 1.9 | 21 | tamam |

## Doğruluk (tahmin − ölçüm, °C)

Kalite standardından geçen istasyonlar: LTAF, LTAG, LTDA, LTDB, TTB:00204B2B, TTB:00204B86, TTB:00204BA6, TTB:00204D62, TTB:00212B8D. Eşleşen istasyon × gece × kaynak: 384.

| Kaynak | Tüm eşleşmeler (n, sapma, OMH) | Ortak geceler (n, sapma, OMH) |
|---|---|---|
| ECMWF AIFS | 96, 2.33, 2.7 | 96, 2.33, 2.7 |
| ECMWF ENS | 96, 1.08, 1.88 | 96, 1.08, 1.88 |
| NOAA GEFS | 96, 2.19, 2.98 | 96, 2.19, 2.98 |
| MET Norway | 96, 1.25, 1.83 | 96, 1.25, 1.83 |

## Canlı test ve öğrenme

- Sınanan gece: 96; don olayı: 10 / gereken 30
- Öğrenme bulguları: {'dogrulandi': 0, 'aday': 5, 'silinen_toplam': 0} (yalnız doğrulanan bulgu bültene uygulanır)
