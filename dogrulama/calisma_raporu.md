# Ayaz çalışma raporu

Üretildi: 2026-12-30T21:56Z

## Kaynak sağlığı

| Kaynak | Durum | Veri yaşı (sa) | 7 günde çalışma / hata |
|---|---|---|---|
| aifs | tamam | 0.1 | 22 / 0 |
| bulten | tamam | 0.1 | 22 / 3 |
| ens | tamam | 0.1 | 22 / 0 |
| gefs | tamam | 0.1 | 22 / 0 |
| kayit | tamam | 0.1 | 22 / 0 |
| lst | tamam | 0.1 | 22 / 0 |
| met | tamam | 0.1 | 22 / 0 |
| metar | tamam | 0.1 | 22 / 0 |
| synop | tamam | 0.1 | 22 / 0 |
| ttb | tamam | 0.6 | 333 / 0 |

## Ölçüm

- METAR: 4 istasyon, son 7 gecede 24 sayılan gece ölçümü
- SYNOP: 7 istasyon, son 7 gecede 23 sayılan gece ölçümü
- TTB: 6 istasyon, son 7 gecede 30 sayılan gece ölçümü

| TTB istasyonu | Son ölçüm | Veri yaşı (sa) | Son 24 saatte saat | Teşhis |
|---|---|---|---|---|
| Ali Efendioğlu | 2026-12-31T00:00:01+03:00 | 0.4 | 24 | tamam |
| Hacıbozan | 2026-12-31T00:15:16+03:00 | 0.1 | 13 | tamam |
| Camilimanda | 2026-12-31T00:00:01+03:00 | 0.4 | 24 | tamam |
| Deliminnet | 2026-12-31T00:00:15+03:00 | 0.4 | 24 | tamam |
| Özlüce | 2026-12-31T00:00:09+03:00 | 0.4 | 24 | tamam |
| Verimli İklim İstasyonu | 2026-12-30T23:00:01+03:00 | 1.4 | 20 | tamam |

## Doğruluk (tahmin − ölçüm, °C)

Kalite standardından geçen istasyonlar: LTAF, LTAG, LTDA, LTDB, TTB:00204B2B, TTB:00204B86, TTB:00204BA6, TTB:00204D62, TTB:00212B8D. Eşleşen istasyon × gece × kaynak: 336.

| Kaynak | Tüm eşleşmeler (n, sapma, OMH) | Ortak geceler (n, sapma, OMH) |
|---|---|---|
| ECMWF AIFS | 84, 2.26, 2.64 | 84, 2.26, 2.64 |
| ECMWF ENS | 84, 1.03, 1.89 | 84, 1.03, 1.89 |
| NOAA GEFS | 84, 2.06, 2.93 | 84, 2.06, 2.93 |
| MET Norway | 84, 1.2, 1.81 | 84, 1.2, 1.81 |

## Canlı test ve öğrenme

- Sınanan gece: 84; don olayı: 9 / gereken 30
- Öğrenme bulguları: {'dogrulandi': 0, 'aday': 5, 'silinen_toplam': 0} (yalnız doğrulanan bulgu bültene uygulanır)
