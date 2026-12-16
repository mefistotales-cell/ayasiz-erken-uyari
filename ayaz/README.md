# Ayaz: Don ve Kuraklık Bülteni

Adana, Mersin, Hatay ve Osmaniye'nin Kadirli ilçesindeki 35 nokta (21 ilçe ve mahalle, Tarsus'ta 14 köy) için günde iki kez (05:40 ve 17:40 TSİ) üretilen erken uyarı bülteni.
AgroEngine motorundan bağımsızdır: yalnız Python standart kütüphanesini kullanır, ayrı kullanıcı (`ayaz`), ayrı klasör
(`/opt/ayaz`, `/var/lib/ayaz`) ve 512 MB bellek sınırıyla çalışır. Siteye yazmaz.

## Ne hesaplar

| Gösterge | Kaynak | Yöntem |
|---|---|---|
| Gece donu (önümüzdeki 5 gece) | MET Norway Locationforecast 2.0 (CC BY 4.0) | 18:00–09:00 arası 2 m en düşük sıcaklık. ≤0 °C yüksek, 0–2 °C orta, >2 °C düşük. Bulut ≤%30 ve rüzgâr ≤2 m/s ise "açık ve sakin gece" işareti. |
| 7 günlük yağış tahmini | MET Norway | Saatlik ve 6 saatlik adımlar çift sayılmadan toplanır. |
| Kuraklık (son 30 gün) | NASA POWER günlük (T2M_MAX, T2M_MIN, PRECTOTCORR) | FAO-56 Hargreaves ET0 eksi yağış = su açığı; 2001–2025 aynı dönemin dağılımına göre yüzdelik. ≥90 yüksek, 75–90 orta (modelleme seçimi). |

NASA POWER verisi yaklaşık 2–3 gün geriden gelir; bülten son geçerli günü (`son_veri_gunu`) yazar. -999 eksik değerleri
atlanır, 30 günün 27'sinden azı geçerliyse hesap yapılmaz. POWER ızgarası yaklaşık 0,5° × 0,625° (≈50 km) olduğu için
yakın ilçeler aynı hücreye düşüp aynı kuraklık değerini alabilir (ör. Adana–Ceyhan, Antakya–Samandağ); don tahmini ise
noktaya özeldir.

## Sınırlar

Model tahmini ve yeniden analiz verisidir; tarladaki ölçümün yerini tutmaz. 2 m sıcaklık bitki seviyesinden genellikle
yüksektir. Kuraklık seviyesi resmî kuraklık ilanı değildir. Ürüne özgü eşikler kaynaklı değer bulununca
`config/esikler.json` → `urun_esikleri` altına eklenir.

## Akış

1. cukurovadefteri.com deposundaki `Ayaz bülteni` iş akışı (GitHub Actions, günde iki kez 06:17 ve 18:17 TSİ) bu depoyu
   çeker, `python3 -m ayaz.calistir --veri <geçici>` ile bülteni üretir ve `python3 -m ayaz.dogrula` ile denetler.
2. Denetimden geçen bülten sitenin `yayin/site/ayaz/gunluk.json` dosyasına yazılır, `ayaz.html` aynı bültenden yeniden
   üretilir ve site testleri geçerse yayına alınır. Geçmeyen bülten yazılmaz; sitede son geçerli bülten kalır.

Kod ilk olarak AgroEngine deposunun `claude/ayaz-sunucu` dalında yazıldı; o dal birleştirilmedi ve sunucu akışı kurulmadı.
Ayaz bu depoda AgroEngine'den bağımsız yürür. Test: `python -m pytest tests/test_ayaz.py`.

## Kalibre don olasılığı (16 Aralık 2026)

`--topluluk <veri dalı dizini>` verilirse don seviyesi ECMWF ENS'in 50 senaryosundan kalibre olasılıkla belirlenir
(`ayaz/topluluk.py`, `erken_uyari/kalibrasyon.py`, `config/kalibrasyon.json`): 0 °C altı olasılığı ≥ %30 → yüksek,
2 °C altı olasılığı ≥ %30 → orta. Ayar 2024–25 kışında seçildi, 2025–26 kışında bağımsız test edildi (donların 41/58'i
yakalandı, uyarıların %41'i boş). Bağlı METAR istasyonu olan noktalarda (Adana, Tarsus, Antakya) son 14 gecenin
sapması önce düzeltilir. Topluluk verisi yoksa ya da 48 saatten eskiyse seviye MET Norway sıcaklığına göre verilir.

## Doğrulama ve sağlık denetimi

- **Bağımsız test** (`araclar/bagimsiz_test.py` → `veri/dogrulama/bagimsiz_test.json`): iki katlı, kışlara göre ayrık çapraz
  doğrulama; ayar bir kışta seçilir, öbür kışta sınanır. Uyarı eşiği %30 sabittir (veriye bakılarak seçilmedi). Kaçırılan don
  oranı ve yanlış alarm oranı %95 Wilson güven aralığıyla verilir.
- **Canlı doğrulama** (`veri` dalı `dogrulama/ozet.json`): yalnız gece penceresi (yerel 18:00) başlamadan alınmış tahminler,
  aynı pencerede (18:00–09:00, dört dilimin her birinde ölçüm) ölçülen gece en düşüğüyle karşılaştırılır. `yayin_kurali`
  bültende yayımlanan kuralın kendisini ölçer; `ortak_geceler` kaynakları aynı istasyon × gece kümesinde karşılaştırır.
- **Kaynak sağlığı** (`erken_uyari/saglik.py` → `dogrulama/saglik.json`, geçmiş `durum_gecmis.jsonl`): kaynak başına son
  başarılı çalışma, son hata, son 7 günün çalışma ve hata sayısı; zamanlanmış çalışma atlanırsa `gecikmis` görünür.

- **Sürekli öğrenme, gölge mod** (`erken_uyari/ogrenme.py` → `dogrulama/ogrenme.json`, `ogrenme_gecmisi.jsonl`): her
  veri toplamada iki kışlık geriye dönük kayıt ve biriken canlı çiftlerle aday düzeltmeler (sapma yok / 14 gece / 30
  gece / soğuk-ılık ayrı) ileriye dönük, sızıntısız sınanır: her gece yalnız önceki gecelerin ölçümüyle düzeltilir.
  Tüm geceler ve soğuk geceler (ölçüm ≤ 2 °C) için ayrı karar (kanit_yetersiz / fark_yok / yararli_aday / kotu).
  Gölge sonuç doğrudan uygulanmaz: aday önce bilgi bankasında yeni, bağımsız gecelerle doğrulanmalıdır (aşağıda).
  Günlük seyri `ogrenme_gecmisi.jsonl` biriktirir.
- **Bilgi bankası** (`erken_uyari/bilgi.py` → `dogrulama/bilgi.json`): Ayaz kendi verisinden bulgu üretir (istasyon
  sapması, yararlı düzeltme adayı) ve bulguyu yalnız keşfedildiği tarihten SONRA gelen, keşifte kullanılmamış ölçümlerle
  sınar: 30 gece sonra etki aynı yönde anlamlıysa `dogrulandi`; ters yönde anlamlıysa ya da 90 gece sonra hâlâ
  anlamsızsa `curudu` ve bankadan silinir. **Doğrulanan bulgu bültene kendiliğinden uygulanır** (kullanıcı kararı,
  16 Aralık 2026): doğrulanmış düzeltme adayı istasyon sapma kuralını değiştirir; doğrulanmış istasyon sapması, kayan
  sapma için yeterli ölçüm yokken yedek olur. Bülten `dogrulanmis_bilgi` alanında ve gece başına `ens.dogrulanmis_bilgi`
  ile hangi bilginin uygulandığını yazar. Bulgu `aday`a düşer ya da çürürse uygulama kendiliğinden kalkar. Uygulanan
  bulgular kural izine girer; uzun test yeni kuralı ayrı dönem olarak izler.
- **Budama** (`erken_uyari/budama.py`): bilgi kirliliği olmasın diye 21 günden eski ham tahmin özetleri ve gecesinin
  üzerinden 10 gün geçip ölçümü hâlâ gelmemiş kayıtlar çalışma dalından silinir (git geçmişinde kalır). Ölçümler,
  ölçümlü kayıtlar, öğrenme geçmişi, bilgi bankası ve bülten arşivi silinmez.
- **Bülten arşivi** (`arsiv/bulten.jsonl`): yayımlanan bültenin nokta × gece sayıları (seviye, don/ayaz olasılığı,
  P10–P90, yöntem, koşu) siteden `paylasim.json` sözleşmesiyle çekilip birikir; sayılar değişmediyse satır yazılmaz.
  Yalnız istasyonlar değil, yayımlanan her nokta tahmini sonradan sınanabilsin diye.
- **Programlar arası paylaşım** (`config/paylasim.json`, `erken_uyari/paylasim.py`): Ayaz, site ve ileride AgroEngine
  ayrı depo ve dallarda ilerler, birleşmez, birbirinin koduna yazmaz. Her üretici işlenmiş çıktısının yanına
  `paylasim.json` koyar (Ayaz: `veri` dalının kökü; site: `yayin/site/paylasim.json`): üretim anı, dosya başına şema
  sürümü, tür, son değişim, sha256. Ayaz gerektiğinde başka programdan tek dosya çeker:
  `python3 -m erken_uyari.paylasim --cek site --dosya yayin/site/haber/hal.json`. Sonuç `tamam`, `eski` (veri döner,
  karar okuyanın), `sema_farkli`, `bozuk` ya da `yok` olur; tahmin rakamını kendiliğinden değiştirmez. AgroEngine
  kaynağı kapalıdır: stres testi bitip kullanıcı onay verince ayrı dal ve PR ile açılır.
- **MGM SYNOP istasyonları** (`config/synop.json`, `erken_uyari/synop.py` → `gozlem/synop_gece.json`): Mersin (17340),
  Silifke (17330), Anamur (17320), Osmaniye (17355) ve İskenderun (17370) saatlik SYNOP raporları, WMO'nun herkese açık
  dağıttığı GTS akışından OGIMET üzerinden okunur (mgm.gov.tr taranmaz). Yalnız türetilmiş gece en düşüğü saklanır, ham
  rapor saklanmaz ve dağıtılmaz. Kimlik `SYN:<wmo>`; METAR'la aynı kalite denetiminden geçer, tahmin istasyonun kendi
  konumunda toplanır. Üç saatlik raporlayanlar (Adana, Antakya vb.) METAR zaten kapsadığı için alınmadı.
- **İstasyon kalite standardı** (`erken_uyari/kalite.py` → `dogrulama/istasyon_kalite.json`): METAR, TTB ve ileride
  eklenecek her istasyon aynı üç katmandan geçer. (1) Okuma: −20…+50 °C dışı, 90 dk içinde 6 °C'den büyük sıçrama ve
  6 okuma boyunca hiç değişmeyen (takılı) değer gece en düşüğüne girmez, kayıttan silinmez. (2) Gece: dört dilimin her
  birinde ölçüm ve en az 12 okuma. (3) İstasyon sınıfı, son 7 gecede sayılır gece oranından: A ≥ %85, B ≥ %55, C daha
  düşük ya da ölçüm gelmiyor, `yeni` 3 geceden kısa kayıt. Canlı doğrulama ölçütlerine yalnız A ve B girer; sınıf her
  çalışmada yeniden hesaplanır. Aynı gece 15 km içindeki istasyonların ortancasından 5 °C'den büyük fark `komsu_farki`
  olarak raporlanır, dışlanmaz (vadi ile yamaç arasında gerçek olabilir). Eşikler bu projenin seçimidir.
- **Mikroklima** (`erken_uyari/mikroklima.py`; geriye dönük `araclar/mikroklima.py` → `veri/dogrulama/mikroklima.json`,
  canlı `dogrulama/mikroklima.json`): istasyonun gece en düşüğünün ECMWF ENS ortancasından ortalama farkı (tüm geceler ve
  ortanca ≤ 4 °C olan don riskli geceler) ve aynı gecede istasyonlar arası fark, %95 aralıkla. Bültende `mikroklima`
  alanı ve sitede "Yerel farklar" olarak gösterilir; tahmin sayılarını değiştirmez. İki kışta Çukurova Havalimanı
  (Tarsus) modelden ortalama 1,1 °C (don riskli gecelerde 1,4 °C) soğuk.
- **Uyarı türleri** (`ayaz/calistir.py uyari_turleri`, bültende her gecede `turler`): don (0 °C altı ihtimali ≥ %30),
  ayaz (2 °C altı ihtimali ≥ %30; `acik_sakin` işaretiyle) ve bitki stresi ayrı verilir. Bitki stresi yalnız kaynaklı
  ürün eşiğiyle (`ayaz/config/esikler.json urun_esikleri`): narenciye meyvesi −2,2 °C (28 °F) altında ≥ 4 saat
  (UF/IFAS EDIS CH182). Süre MET Norway saatlik tahmininden, yalnız saatlik adımlı gecelerde; seviye ve tahmin sayıları
  değişmez.
- **Uzun süreli bağımsız test** (`erken_uyari/uzun_test.py` → `dogrulama/uzun_test.json`): yayımlanan kuralın canlı,
  ileriye dönük sınavı. Ayarlar 2024-25 ve 2025-26'da seçildi; canlı geceler bu seçimde hiç kullanılmadı. Her kayıt ilk
  yazıldığı andaki kuralın parmak izini (`kural_izi`, config/kalibrasyon.json'un SHA-256'sı) taşır; kural değişirse yeni
  dönem başlar, sonuçlar karışmaz. Dönem başına toplam, ay ay ve öncü süreye göre olay tablosu (%95 Wilson aralığı),
  geriye dönük bağımsız testteki beklenti aralığıyla karşılaştırma (`beklentiden_sapma`) ve karar yeterliliği (en az
  30 don olayı). Yalnız A/B sınıfı istasyonlar ve gece penceresinden önce alınmış tahminler sayılır.
