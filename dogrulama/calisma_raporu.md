# Ayaz çalışma raporu

Üretildi: 2026-12-24T09:56Z

## Kaynak sağlığı

| Kaynak | Durum | Veri yaşı (sa) | 7 günde çalışma / hata |
|---|---|---|---|
| aifs | tamam | 0.1 | 21 / 0 |
| bulten | tamam | 0.1 | 21 / 0 |
| ens | tamam | 0.1 | 21 / 0 |
| gefs | tamam | 0.1 | 21 / 0 |
| kayit | tamam | 0.1 | 21 / 0 |
| lst | tamam | 0.1 | 21 / 0 |
| met | tamam | 0.1 | 21 / 0 |
| metar | tamam | 0.1 | 21 / 4 |
| synop | tamam | 0.1 | 21 / 0 |
| ttb | tamam | 0.1 | 332 / 0 |

## Ölçüm

- METAR: 4 istasyon, son 7 gecede 28 sayılan gece ölçümü
- SYNOP: 7 istasyon, son 7 gecede 49 sayılan gece ölçümü
- TTB: 6 istasyon, son 7 gecede 35 sayılan gece ölçümü

| TTB istasyonu | Son ölçüm | Veri yaşı (sa) | Son 24 saatte saat | Teşhis |
|---|---|---|---|---|
| Ali Efendioğlu | 2026-12-24T11:00:01+03:00 | 1.9 | 23 | tamam |
| Hacıbozan | 2026-12-24T08:00:15+03:00 | 4.9 | 9 | cihaz haberleşmiyor: enerji (pil, panel) ya da bağlantı kesintisi olası, yerinde bakım gerekir |
| Camilimanda | 2026-12-24T12:00:01+03:00 | 0.9 | 24 | tamam |
| Deliminnet | 2026-12-24T12:00:16+03:00 | 0.9 | 24 | tamam |
| Özlüce | 2026-12-24T12:00:08+03:00 | 0.9 | 23 | tamam |
| Verimli İklim İstasyonu | 2026-12-24T11:00:01+03:00 | 1.9 | 21 | tamam |

## Doğruluk (tahmin − ölçüm, °C)

Kalite standardından geçen istasyonlar: LTAF, LTAG, LTDA, LTDB, SYN:17320, SYN:17330, SYN:17340, SYN:17355, SYN:17370, TTB:00204B2B, TTB:00204B86, TTB:00204BA6, TTB:00204D62, TTB:00212B8D. Eşleşen istasyon × gece × kaynak: 342.

| Kaynak | Tüm eşleşmeler (n, sapma, OMH) | Ortak geceler (n, sapma, OMH) |
|---|---|---|
| ECMWF AIFS | 83, 1.16, 2.5 | 83, 1.16, 2.5 |
| ECMWF ENS | 83, 0.69, 2.1 | 83, 0.69, 2.1 |
| NOAA GEFS | 88, 1.62, 2.97 | 83, 1.92, 2.94 |
| MET Norway | 88, 0.33, 2.16 | 83, 0.49, 2.13 |

## Canlı test ve öğrenme

- Sınanan gece: 83; don olayı: 10 / gereken 30
- Öğrenme bulguları: {'dogrulandi': 0, 'aday': 5, 'silinen_toplam': 0} (yalnız doğrulanan bulgu bültene uygulanır)
