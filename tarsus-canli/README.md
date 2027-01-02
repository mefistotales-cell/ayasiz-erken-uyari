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

## Poster harita

`tools/poster/`, QGIS ile A2 duvar haritası çizer (PDF ve PNG): kabartma, orman, yerleşim, yollar, 180 mahalle ve köy, 11 tarihî yer, şehir merkezi büyütmesi.

```
python indir.py <veri>                 # Overture Maps: su, yol, bina, zirve
python yazitipi.py <fontsource klasörü> && fc-cache -f
python kabartma.py <veri> <iş>         # zemin, yaklaşık 80 sn
python veri.py <veri> <iş>             # çizgiler ve noktalar
QT_QPA_PLATFORM=offscreen python3.12 harita.py <iş> tarsus-poster 300    # QGIS 3.34 ya da üstü
python matbaa.py tarsus-poster.pdf matbaa.pdf    # 3 mm kesim payı
```

`harita.py` adı yazılamayan ya da başka yazıya değen köy kalırsa bunu ekrana yazar. 134 köyün sınırı resmî değil, yaklaşıktır.

## Uçuş filmi

`tools/film/google_earth.py`, Google Earth Pro için uçuş dosyası (KML turu) üretir: `python tools/film/google_earth.py tur.kml` 180 mahalle ve köyle 11 tarihî yerin hepsini, sonuna `kisa` eklenince yalnız 11 durağı gezer. Video, Google Earth'ün kendi Movie Maker aracıyla çekilir.
Google Earth görüntüsü tanıtım ve reklamda kullanılamaz; paylaşılan videoda Google ve görüntü sağlayıcısının yazısı görünür kalmalıdır ([kurallar](https://about.google/brand-resource-center/products-and-services/geo-guidelines/)).

## Bilinmesi gerekenler

- **Sınırlar:** ilçe sınırı ve 46 şehir mahallesi OpenStreetMap kaydıdır. 134 köyün alanı hesaptır (en yakın köy merkezine yürüme süresi); resmî sınır değildir, haritada kesikli çizilir.
- **Sıcaklıklar:** Ayaz bülteni ve MET Norway tahmindir; yalnız Tarsus Ticaret Borsası istasyonları ve havalimanı ölçümdür. MGM verisi kullanılmaz.
- **Binalar:** yerleri gerçektir, yükseklikleri temsilîdir (açık veride yükseklik yok).
- **Türkiye için açık canlı kaynağı bulunmayanlar** (tren, gemi, trafik, baraj doluluğu, elektrik) haritada yoktur; uydurulmamıştır.
- Kaynaklar ve lisanslar: `public/data/kaynaklar.json`.
