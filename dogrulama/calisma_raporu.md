# Ayaz çalışma raporu

Üretildi: 2026-12-29T09:54Z

## Kaynak sağlığı

| Kaynak | Durum | Veri yaşı (sa) | 7 günde çalışma / hata |
|---|---|---|---|
| aifs | tamam | 0.0 | 22 / 0 |
| bulten | tamam | 0.0 | 22 / 3 |
| ens | tamam | 0.0 | 22 / 0 |
| gefs | tamam | 0.0 | 22 / 0 |
| kayit | tamam | 0.0 | 22 / 0 |
| lst | tamam | 0.0 | 22 / 0 |
| met | tamam | 0.0 | 22 / 0 |
| metar | tamam | 0.0 | 22 / 0 |
| synop | tamam | 0.0 | 22 / 0 |
| ttb | tamam | 0.0 | 334 / 0 |

## Ölçüm

- METAR: 4 istasyon, son 7 gecede 28 sayılan gece ölçümü
- SYNOP: 7 istasyon, son 7 gecede 31 sayılan gece ölçümü
- TTB: 6 istasyon, son 7 gecede 35 sayılan gece ölçümü

| TTB istasyonu | Son ölçüm | Veri yaşı (sa) | Son 24 saatte saat | Teşhis |
|---|---|---|---|---|
| Ali Efendioğlu | 2026-12-29T11:00:01+03:00 | 1.9 | 23 | tamam |
| Hacıbozan | 2026-12-29T08:45:16+03:00 | 4.1 | 9 | cihaz haberleşmiyor: enerji (pil, panel) ya da bağlantı kesintisi olası, yerinde bakım gerekir |
| Camilimanda | 2026-12-29T11:00:01+03:00 | 1.9 | 23 | tamam |
| Deliminnet | 2026-12-29T12:00:16+03:00 | 0.9 | 24 | tamam |
| Özlüce | 2026-12-29T12:00:08+03:00 | 0.9 | 24 | tamam |
| Verimli İklim İstasyonu | 2026-12-29T12:00:01+03:00 | 0.9 | 23 | tamam |

## Doğruluk (tahmin − ölçüm, °C)

Kalite standardından geçen istasyonlar: LTAF, LTAG, LTDA, LTDB, TTB:00204B2B, TTB:00204B86, TTB:00204BA6, TTB:00204D62, TTB:00212B8D. Eşleşen istasyon × gece × kaynak: 312.

| Kaynak | Tüm eşleşmeler (n, sapma, OMH) | Ortak geceler (n, sapma, OMH) |
|---|---|---|
| ECMWF AIFS | 78, 2.27, 2.68 | 78, 2.27, 2.68 |
| ECMWF ENS | 78, 1.05, 1.92 | 78, 1.05, 1.92 |
| NOAA GEFS | 78, 2.14, 3.03 | 78, 2.14, 3.03 |
| MET Norway | 78, 1.21, 1.83 | 78, 1.21, 1.83 |

## Canlı test ve öğrenme

- Sınanan gece: 78; don olayı: 9 / gereken 30
- Öğrenme bulguları: {'dogrulandi': 0, 'aday': 5, 'silinen_toplam': 0} (yalnız doğrulanan bulgu bültene uygulanır)
