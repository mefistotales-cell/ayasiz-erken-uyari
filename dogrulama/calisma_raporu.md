# Ayaz çalışma raporu

Üretildi: 2026-12-31T09:55Z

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
| ttb | tamam | 0.1 | 334 / 0 |

## Ölçüm

- METAR: 4 istasyon, son 7 gecede 28 sayılan gece ölçümü
- SYNOP: 7 istasyon, son 7 gecede 30 sayılan gece ölçümü
- TTB: 6 istasyon, son 7 gecede 35 sayılan gece ölçümü

| TTB istasyonu | Son ölçüm | Veri yaşı (sa) | Son 24 saatte saat | Teşhis |
|---|---|---|---|---|
| Ali Efendioğlu | 2026-12-31T12:00:01+03:00 | 0.9 | 24 | tamam |
| Hacıbozan | 2026-12-31T08:30:16+03:00 | 4.4 | 9 | cihaz haberleşmiyor: enerji (pil, panel) ya da bağlantı kesintisi olası, yerinde bakım gerekir |
| Camilimanda | 2026-12-31T11:00:01+03:00 | 1.9 | 23 | tamam |
| Deliminnet | 2026-12-31T12:00:15+03:00 | 0.9 | 24 | tamam |
| Özlüce | 2026-12-31T12:00:09+03:00 | 0.9 | 24 | tamam |
| Verimli İklim İstasyonu | 2026-12-31T11:00:01+03:00 | 1.9 | 23 | tamam |

## Doğruluk (tahmin − ölçüm, °C)

Kalite standardından geçen istasyonlar: LTAF, LTAG, LTDA, LTDB, SYN:17320, SYN:17340, SYN:17355, SYN:17370, TTB:00204B2B, TTB:00204B86, TTB:00204BA6, TTB:00204D62, TTB:00212B8D. Eşleşen istasyon × gece × kaynak: 544.

| Kaynak | Tüm eşleşmeler (n, sapma, OMH) | Ortak geceler (n, sapma, OMH) |
|---|---|---|
| ECMWF AIFS | 134, 1.14, 2.4 | 134, 1.14, 2.4 |
| ECMWF ENS | 134, 0.23, 2.02 | 134, 0.23, 2.02 |
| NOAA GEFS | 138, 1.09, 2.68 | 134, 1.21, 2.67 |
| MET Norway | 138, 0.25, 2.03 | 134, 0.32, 2.01 |

## Canlı test ve öğrenme

- Sınanan gece: 134; don olayı: 10 / gereken 30
- Öğrenme bulguları: {'dogrulandi': 0, 'aday': 5, 'silinen_toplam': 0} (yalnız doğrulanan bulgu bültene uygulanır)
