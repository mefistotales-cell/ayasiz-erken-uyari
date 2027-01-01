# Canlı Tarsus

Tarsus'un 180 mahalle ve köyünü gösteren canlı 3B harita. [España viva](https://github.com/ManuFrauca/espana-viva) (MIT, ManuFrauca) kodunun Tarsus uyarlamasıdır; özgün lisans `LICENSE` dosyasındadır.

**Durum: çalışma sürüyor.** Harita açılıyor ve canlı veri geliyor; `*.test.ts` dosyaları henüz España viva'dan kalma hâlde ve geçmiyor.

## Çalıştırma

```
npm ci
npm run dev
npx vite build && npx vite preview
node --experimental-strip-types server/check.ts   # bütün canlı kaynakları çağırır
```

## Bilinmesi gerekenler

- **Sınırlar:** ilçe sınırı ve 46 şehir mahallesi OpenStreetMap kaydıdır. 134 köyün alanı hesaptır (en yakın köy merkezine yürüme süresi); resmî sınır değildir, haritada kesikli çizilir.
- **Sıcaklıklar:** Ayaz bülteni ve MET Norway tahmindir; yalnız Tarsus Ticaret Borsası istasyonları ve havalimanı ölçümdür. MGM verisi kullanılmaz.
- **Binalar:** yerleri gerçektir, yükseklikleri temsilîdir (açık veride yükseklik yok).
- **Türkiye için açık canlı kaynağı bulunmayanlar** (tren, gemi, trafik, baraj doluluğu, elektrik) haritada yoktur; uydurulmamıştır.
- Kaynaklar ve lisanslar: `public/data/kaynaklar.json`.
