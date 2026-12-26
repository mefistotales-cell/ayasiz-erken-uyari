# Ayaz çalışma raporu

Üretildi: 2026-12-26T09:55Z

## Kaynak sağlığı

| Kaynak | Durum | Veri yaşı (sa) | 7 günde çalışma / hata |
|---|---|---|---|
| aifs | tamam | 0.1 | 23 / 0 |
| bulten | tamam | 0.1 | 23 / 2 |
| ens | tamam | 0.1 | 23 / 0 |
| gefs | tamam | 0.1 | 23 / 0 |
| kayit | tamam | 0.1 | 23 / 0 |
| lst | tamam | 0.1 | 23 / 0 |
| met | tamam | 0.1 | 23 / 0 |
| metar | tamam | 0.1 | 23 / 4 |
| synop | tamam | 0.1 | 23 / 0 |
| ttb | tamam | 0.1 | 332 / 0 |

## Ölçüm

- METAR: 4 istasyon, son 7 gecede 28 sayılan gece ölçümü
- SYNOP: 7 istasyon, son 7 gecede 49 sayılan gece ölçümü
- TTB: 6 istasyon, son 7 gecede 35 sayılan gece ölçümü

| TTB istasyonu | Son ölçüm | Veri yaşı (sa) | Son 24 saatte saat | Teşhis |
|---|---|---|---|---|
| Ali Efendioğlu | 2026-12-26T12:00:01+03:00 | 0.9 | 24 | tamam |
| Hacıbozan | 2026-12-26T09:15:15+03:00 | 3.6 | 10 | cihaz haberleşmiyor: enerji (pil, panel) ya da bağlantı kesintisi olası, yerinde bakım gerekir |
| Camilimanda | 2026-12-26T12:00:01+03:00 | 0.9 | 23 | tamam |
| Deliminnet | 2026-12-26T12:00:16+03:00 | 0.9 | 24 | tamam |
| Özlüce | 2026-12-26T12:00:09+03:00 | 0.9 | 24 | tamam |
| Verimli İklim İstasyonu | 2026-12-26T12:00:01+03:00 | 0.9 | 24 | tamam |

## Doğruluk (tahmin − ölçüm, °C)

Kalite standardından geçen istasyonlar: LTAF, LTAG, LTDA, LTDB, SYN:17320, SYN:17330, SYN:17340, SYN:17355, SYN:17370, TTB:00204B2B, TTB:00204B86, TTB:00204BA6, TTB:00204D62, TTB:00212B8D. Eşleşen istasyon × gece × kaynak: 430.

| Kaynak | Tüm eşleşmeler (n, sapma, OMH) | Ortak geceler (n, sapma, OMH) |
|---|---|---|
| ECMWF AIFS | 105, 0.73, 2.46 | 105, 0.73, 2.46 |
| ECMWF ENS | 105, 0.17, 2.22 | 105, 0.17, 2.22 |
| NOAA GEFS | 110, 0.99, 2.87 | 105, 1.2, 2.85 |
| MET Norway | 110, -0.01, 2.21 | 105, 0.1, 2.19 |

## Canlı test ve öğrenme

- Sınanan gece: 105; don olayı: 10 / gereken 30
- Öğrenme bulguları: {'dogrulandi': 0, 'aday': 5, 'silinen_toplam': 0} (yalnız doğrulanan bulgu bültene uygulanır)
