# Ayaz çalışma raporu

Üretildi: 2027-01-01T09:41Z

## Kaynak sağlığı

| Kaynak | Durum | Veri yaşı (sa) | 7 günde çalışma / hata |
|---|---|---|---|
| aifs | tamam | 0.1 | 20 / 0 |
| bulten | tamam | 0.1 | 20 / 1 |
| ens | tamam | 0.1 | 20 / 0 |
| gefs | tamam | 0.1 | 20 / 0 |
| kayit | tamam | 0.1 | 20 / 0 |
| lst | tamam | 0.1 | 20 / 0 |
| met | tamam | 0.1 | 20 / 0 |
| metar | tamam | 0.1 | 20 / 0 |
| synop | tamam | 0.1 | 20 / 0 |
| ttb | tamam | 0.3 | 334 / 0 |

## Ölçüm

- METAR: 4 istasyon, son 7 gecede 28 sayılan gece ölçümü
- SYNOP: 7 istasyon, son 7 gecede 30 sayılan gece ölçümü
- TTB: 6 istasyon, son 7 gecede 35 sayılan gece ölçümü

| TTB istasyonu | Son ölçüm | Veri yaşı (sa) | Son 24 saatte saat | Teşhis |
|---|---|---|---|---|
| Ali Efendioğlu | 2027-01-01T12:00:01+03:00 | 0.4 | 23 | tamam |
| Hacıbozan | 2027-01-01T12:15:15+03:00 | 0.1 | 13 | tamam |
| Camilimanda | 2027-01-01T11:00:01+03:00 | 1.4 | 22 | tamam |
| Deliminnet | 2027-01-01T12:00:15+03:00 | 0.4 | 24 | tamam |
| Özlüce | 2027-01-01T12:00:08+03:00 | 0.4 | 24 | tamam |
| Verimli İklim İstasyonu | 2027-01-01T12:00:01+03:00 | 0.4 | 24 | tamam |

## Doğruluk (tahmin − ölçüm, °C)

Kalite standardından geçen istasyonlar: LTAF, LTAG, LTDA, LTDB, SYN:17320, SYN:17340, SYN:17355, SYN:17370, TTB:00204B2B, TTB:00204B86, TTB:00204BA6, TTB:00204D62, TTB:00212B8D. Eşleşen istasyon × gece × kaynak: 584.

| Kaynak | Tüm eşleşmeler (n, sapma, OMH) | Ortak geceler (n, sapma, OMH) |
|---|---|---|
| ECMWF AIFS | 144, 1.17, 2.4 | 144, 1.17, 2.4 |
| ECMWF ENS | 144, 0.29, 2.01 | 144, 0.29, 2.01 |
| NOAA GEFS | 148, 1.17, 2.69 | 144, 1.28, 2.68 |
| MET Norway | 148, 0.29, 2.03 | 144, 0.37, 2.01 |

## Canlı test ve öğrenme

- Sınanan gece: 144; don olayı: 11 / gereken 30
- Öğrenme bulguları: {'dogrulandi': 0, 'aday': 5, 'silinen_toplam': 0} (yalnız doğrulanan bulgu bültene uygulanır)
