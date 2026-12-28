# Ayaz çalışma raporu

Üretildi: 2026-12-28T09:25Z

## Kaynak sağlığı

| Kaynak | Durum | Veri yaşı (sa) | 7 günde çalışma / hata |
|---|---|---|---|
| aifs | tamam | 0.1 | 24 / 0 |
| bulten | hata_suruyor | 11.6 | 24 / 3 |
| ens | tamam | 0.1 | 24 / 0 |
| gefs | tamam | 0.1 | 24 / 0 |
| kayit | tamam | 0.1 | 24 / 0 |
| lst | tamam | 0.1 | 24 / 0 |
| met | tamam | 0.1 | 24 / 0 |
| metar | tamam | 0.1 | 24 / 4 |
| synop | tamam | 0.1 | 24 / 0 |
| ttb | tamam | 0.1 | 336 / 0 |

## Ölçüm

- METAR: 4 istasyon, son 7 gecede 28 sayılan gece ölçümü
- SYNOP: 7 istasyon, son 7 gecede 37 sayılan gece ölçümü
- TTB: 6 istasyon, son 7 gecede 35 sayılan gece ölçümü

| TTB istasyonu | Son ölçüm | Veri yaşı (sa) | Son 24 saatte saat | Teşhis |
|---|---|---|---|---|
| Ali Efendioğlu | 2026-12-28T12:00:01+03:00 | 0.4 | 24 | tamam |
| Hacıbozan | 2026-12-28T09:00:16+03:00 | 3.4 | 10 | cihaz haberleşmiyor: enerji (pil, panel) ya da bağlantı kesintisi olası, yerinde bakım gerekir |
| Camilimanda | 2026-12-28T12:00:01+03:00 | 0.4 | 24 | tamam |
| Deliminnet | 2026-12-28T11:00:16+03:00 | 1.4 | 23 | tamam |
| Özlüce | 2026-12-28T12:00:09+03:00 | 0.4 | 24 | tamam |
| Verimli İklim İstasyonu | 2026-12-28T11:00:01+03:00 | 1.4 | 24 | tamam |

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
