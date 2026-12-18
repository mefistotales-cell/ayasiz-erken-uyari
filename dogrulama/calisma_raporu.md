# Ayaz çalışma raporu

Üretildi: 2026-12-18T09:24Z

## Kaynak sağlığı

| Kaynak | Durum | Veri yaşı (sa) | 7 günde çalışma / hata |
|---|---|---|---|
| aifs | tamam | 0.0 | 14 / 0 |
| bulten | tamam | 0.0 | 11 / 0 |
| ens | tamam | 0.0 | 14 / 0 |
| gefs | tamam | 0.0 | 14 / 0 |
| kayit | tamam | 0.0 | 14 / 0 |
| lst | tamam | 0.0 | 14 / 0 |
| met | tamam | 0.0 | 14 / 0 |
| metar | tamam | 0.0 | 14 / 0 |
| synop | tamam | 0.0 | 12 / 0 |
| ttb | tamam | 0.0 | 95 / 0 |

## Ölçüm

- METAR: 4 istasyon, son 7 gecede 27 sayılan gece ölçümü
- SYNOP: 7 istasyon, son 7 gecede 28 sayılan gece ölçümü
- TTB: 6 istasyon, son 7 gecede 12 sayılan gece ölçümü

| TTB istasyonu | Son ölçüm | Veri yaşı (sa) | Son 24 saatte saat | Teşhis |
|---|---|---|---|---|
| Ali Efendioğlu | 2026-12-18T12:00:01+03:00 | 0.4 | 24 | tamam |
| Hacıbozan | 2026-12-18T08:45:15+03:00 | 3.6 | 9 | cihaz haberleşmiyor: enerji (pil, panel) ya da bağlantı kesintisi olası, yerinde bakım gerekir |
| Camilimanda | 2026-12-18T12:00:01+03:00 | 0.4 | 23 | tamam |
| Deliminnet | 2026-12-18T12:00:16+03:00 | 0.4 | 24 | tamam |
| Özlüce | 2026-12-18T12:00:08+03:00 | 0.4 | 24 | tamam |
| Verimli İklim İstasyonu | 2026-12-18T12:00:01+03:00 | 0.4 | 23 | tamam |

## Doğruluk (tahmin − ölçüm, °C)

Kalite standardından geçen istasyonlar: LTAF, LTAG, LTDA, LTDB, SYN:17320, SYN:17330, SYN:17340, SYN:17355, SYN:17370, TTB:00204B2B, TTB:00204B86. Eşleşen istasyon × gece × kaynak: 78.

| Kaynak | Tüm eşleşmeler (n, sapma, OMH) | Ortak geceler (n, sapma, OMH) |
|---|---|---|
| ECMWF AIFS | 17, 1.59, 2.42 | 17, 1.59, 2.42 |
| ECMWF ENS | 17, -0.38, 1.63 | 17, -0.38, 1.63 |
| NOAA GEFS | 22, -0.71, 2.14 | 17, 0.07, 1.78 |
| MET Norway | 22, -0.76, 1.9 | 17, -0.28, 1.69 |

## Canlı test ve öğrenme

- Sınanan gece: 17; don olayı: 0 / gereken 30
- Öğrenme bulguları: {'dogrulandi': 0, 'aday': 5, 'silinen_toplam': 0} (yalnız doğrulanan bulgu bültene uygulanır)
