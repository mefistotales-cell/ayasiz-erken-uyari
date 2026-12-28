# Ayaz çalışma raporu

Üretildi: 2026-12-28T21:53Z

## Kaynak sağlığı

| Kaynak | Durum | Veri yaşı (sa) | 7 günde çalışma / hata |
|---|---|---|---|
| aifs | tamam | 0.0 | 25 / 0 |
| bulten | tamam | 0.0 | 25 / 3 |
| ens | tamam | 0.0 | 25 / 0 |
| gefs | tamam | 0.0 | 25 / 0 |
| kayit | tamam | 0.0 | 25 / 0 |
| lst | tamam | 0.0 | 25 / 0 |
| met | tamam | 0.0 | 25 / 0 |
| metar | tamam | 0.0 | 25 / 3 |
| synop | tamam | 0.0 | 25 / 0 |
| ttb | tamam | 0.0 | 336 / 0 |

## Ölçüm

- METAR: 4 istasyon, son 7 gecede 24 sayılan gece ölçümü
- SYNOP: 7 istasyon, son 7 gecede 30 sayılan gece ölçümü
- TTB: 6 istasyon, son 7 gecede 30 sayılan gece ölçümü

| TTB istasyonu | Son ölçüm | Veri yaşı (sa) | Son 24 saatte saat | Teşhis |
|---|---|---|---|---|
| Ali Efendioğlu | 2026-12-28T17:00:01+03:00 | 7.9 | 17 | cihaz haberleşiyor, ölçüm gelmiyor: algılayıcı ya da kayıt sorunu olası |
| Hacıbozan | 2026-12-29T00:45:16+03:00 | 0.1 | 10 | tamam |
| Camilimanda | 2026-12-29T00:00:01+03:00 | 0.9 | 24 | tamam |
| Deliminnet | 2026-12-29T00:00:16+03:00 | 0.9 | 24 | tamam |
| Özlüce | 2026-12-29T00:00:09+03:00 | 0.9 | 24 | tamam |
| Verimli İklim İstasyonu | 2026-12-28T23:00:01+03:00 | 1.9 | 22 | tamam |

## Doğruluk (tahmin − ölçüm, °C)

Kalite standardından geçen istasyonlar: LTAF, LTAG, LTDA, LTDB, TTB:00204B2B, TTB:00204B86, TTB:00204BA6, TTB:00204D62, TTB:00212B8D. Eşleşen istasyon × gece × kaynak: 288.

| Kaynak | Tüm eşleşmeler (n, sapma, OMH) | Ortak geceler (n, sapma, OMH) |
|---|---|---|
| ECMWF AIFS | 72, 2.15, 2.6 | 72, 2.15, 2.6 |
| ECMWF ENS | 72, 1.1, 1.96 | 72, 1.1, 1.96 |
| NOAA GEFS | 72, 2.1, 3.03 | 72, 2.1, 3.03 |
| MET Norway | 72, 1.2, 1.83 | 72, 1.2, 1.83 |

## Canlı test ve öğrenme

- Sınanan gece: 72; don olayı: 9 / gereken 30
- Öğrenme bulguları: {'dogrulandi': 0, 'aday': 5, 'silinen_toplam': 0} (yalnız doğrulanan bulgu bültene uygulanır)
