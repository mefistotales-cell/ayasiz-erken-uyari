# Ayaz çalışma raporu

Üretildi: 2026-12-19T09:55Z

## Kaynak sağlığı

| Kaynak | Durum | Veri yaşı (sa) | 7 günde çalışma / hata |
|---|---|---|---|
| aifs | tamam | 0.1 | 17 / 0 |
| bulten | tamam | 0.1 | 14 / 0 |
| ens | tamam | 0.1 | 17 / 0 |
| gefs | tamam | 0.1 | 17 / 0 |
| kayit | tamam | 0.1 | 17 / 0 |
| lst | tamam | 0.1 | 17 / 0 |
| met | tamam | 0.1 | 17 / 0 |
| metar | tamam | 0.1 | 17 / 0 |
| synop | tamam | 0.1 | 15 / 0 |
| ttb | tamam | 0.1 | 144 / 0 |

## Ölçüm

- METAR: 4 istasyon, son 7 gecede 27 sayılan gece ölçümü
- SYNOP: 7 istasyon, son 7 gecede 35 sayılan gece ölçümü
- TTB: 6 istasyon, son 7 gecede 17 sayılan gece ölçümü

| TTB istasyonu | Son ölçüm | Veri yaşı (sa) | Son 24 saatte saat | Teşhis |
|---|---|---|---|---|
| Ali Efendioğlu | 2026-12-19T12:00:01+03:00 | 0.9 | 23 | tamam |
| Hacıbozan | 2026-12-19T07:30:16+03:00 | 5.4 | 8 | cihaz haberleşmiyor: enerji (pil, panel) ya da bağlantı kesintisi olası, yerinde bakım gerekir |
| Camilimanda | 2026-12-19T12:00:01+03:00 | 0.9 | 24 | tamam |
| Deliminnet | 2026-12-19T12:00:16+03:00 | 0.9 | 24 | tamam |
| Özlüce | 2026-12-19T12:00:09+03:00 | 0.9 | 24 | tamam |
| Verimli İklim İstasyonu | 2026-12-19T12:00:01+03:00 | 0.9 | 23 | tamam |

## Doğruluk (tahmin − ölçüm, °C)

Kalite standardından geçen istasyonlar: LTAF, LTAG, LTDA, LTDB, SYN:17320, SYN:17330, SYN:17340, SYN:17355, SYN:17370, TTB:00204B2B, TTB:00204B86, TTB:00204BA6, TTB:00204D62, TTB:00212B8D. Eşleşen istasyon × gece × kaynak: 122.

| Kaynak | Tüm eşleşmeler (n, sapma, OMH) | Ortak geceler (n, sapma, OMH) |
|---|---|---|
| ECMWF AIFS | 28, 1.36, 2.33 | 28, 1.36, 2.33 |
| ECMWF ENS | 28, -0.0, 1.82 | 28, -0.0, 1.82 |
| NOAA GEFS | 33, 0.25, 2.44 | 28, 0.9, 2.28 |
| MET Norway | 33, -0.43, 1.97 | 28, -0.09, 1.85 |

## Canlı test ve öğrenme

- Sınanan gece: 28; don olayı: 6 / gereken 30
- Öğrenme bulguları: {'dogrulandi': 0, 'aday': 5, 'silinen_toplam': 0} (yalnız doğrulanan bulgu bültene uygulanır)
