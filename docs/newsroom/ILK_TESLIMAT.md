# Çukurova Defteri Newsroom: ilk teslimat (inceleme, mimari, plan)

Tarih: 16 Aralık 2026 · Durum: **TASLAK, onay bekliyor** · Canlı sistemde hiçbir değişiklik yapılmadı.

İş bölümü (sahip kararı, 16 Aralık 2026): **AgroEngine hazırlar; Çukurova Defteri ve Ayaz pişirir.**
AgroEngine araştırır, editörlere görev verir, doğrular ve yayına hazır paketi üretir. Yayını yalnız Çukurova Defteri
kendi deposu ve kendi yetkisiyle yapar. Ayaz kendi bültenini üretmeye devam eder; site onu çeker.

> Bu belge şimdilik Ayaz deposunun geliştirme dalında duruyor. Yönetim paneli deposu açılınca oraya taşınır.

---

## 1. Mevcut sistem inceleme raporu (salt okunur)

İncelenen: `AgroEngine-Continuous-Intelligence` (main, 41 dal), `tarimdapusula-brecete` (site, main, 33 dal),
`ayasiz-erken-uyari` (Ayaz). Hiçbir depoya yazılmadı.

### 1.1 Bulgular

| Alan | Bulunan | Kaynak |
|---|---|---|
| AgroEngine sunucusu | Ubuntu 24.04.5, **12 vCPU, 24 GB RAM, 242 GB disk**; ölçümde 932 MB RAM ve 20 GB disk kullanılıyor. Döngü `MemoryMax=20G` | `config/sunucu_olcum.json` (15 Ara 2026 19:43 TSİ) |
| Eski kapasite bilgisi | `MASTER_INFRASTRUCTURE_ROADMAP.md` hâlâ "4 vCPU, 4 GB" diyor: **eskimiş**, düzeltilmeli | aynı depo |
| Sunucu servisleri | systemd: `agroengine-cycle` (4 saatte bir), `agroengine-watch` (saatlik, 256 MB), `agroengine-stres`; Docker: SearXNG (yalnız 127.0.0.1:8888), FastAPI (yalnız 127.0.0.1:8765) | `deploy/systemd`, `compose.yaml` |
| Dışarı açık port | Yok: bütün servisler 127.0.0.1'e bağlı | `compose.yaml`, `docs/SERVER_SERVICES.md` |
| Veritabanları (AgroEngine) | DuckDB `research.duckdb` 62,9 MB, `consistency` 37,5 MB, `tuik` 64,2 MB; **data dalında 90 MB tek dosya sınırı** yaklaşıyor. SQLite `workflow.sqlite3` (taslak durumları + audit) | `docs/SISTEM_PANELI.md` |
| AI yönlendirme | `app/model_router.py`: sıra deepseek → groq → openrouter → claude; sıfır harcama kipi varsayılan açık; Claude yalnız son denetçi (günde 10 çağrı); DeepSeek ön ödemeli 12 USD, 2 USD taban | `docs/ZERO_SPEND.md` |
| **Maliyet kaydı** | `model_usage` tablosunda yalnız zaman, sağlayıcı, model, başarı, hata var. **Token ve USD tutulmuyor.** 30 USD bütçe bu hâliyle ölçülemez | `app/model_router.py` DDL |
| OpenAI | Yönlendiricide OpenAI sağlayıcısı **yok** (Groq ve OpenRouter OpenAI uyumlu uç kullanıyor) | `KEYS` sözlüğü |
| Editoryal durumlar | `draft → review → approved / rejected`; onay için iki farklı alan adında HTTPS kanıt ve editör notu zorunlu; demo kayıt onaylanamaz | `app/workflow.py` |
| Kimlik doğrulama | Tek paylaşılan `ADMIN_TOKEN` başlığı; rol yok, MFA yok | `app/api.py` |
| Mevcut panel | `app/dashboard.html`: tek sayfa taslak kuyruğu | aynı |
| Koordinasyon | `agroengine_orchestrator` (5 motor), `master_orchestrator` (görev çizelgesi), `analysis_queue`, `run_ledger` | `docs/AGROENGINE_ORCHESTRATOR.md` |
| Uzman editör | **9 uzman editör ve Baş Editör henüz yok.** `app/policy.py` içinde 13 analiz başlığı var | — |
| Yayın köprüsü | Yalnız tasarım: AgroEngine site deposuna taslak PR açar, insan birleştirir; Cloudflare anahtarı AgroEngine'de olmaz | `docs/PUBLISH_BRIDGE.md` |
| Kural | AgroEngine `AGENTS.md` madde 6: AgroEngine siteye, site deposuna ve Cloudflare'a yazan kod eklemez; `publish_enabled` hiçbir yerde `true` olmaz | `AGENTS.md` |
| Site | Cloudflare Worker `cukurovadefteri`; `main`'e her push yaklaşık 1 dakikada canlıya çıkar (Workers Builds, kök `/yayin`). D1 `cukurovadefteri-db` (`yazilar` tablosu), KV `GORSEL`, cron `21,51 * * * *` | `yayin/wrangler.toml`, `yayin/YAYIN.md` |
| Site içeriği | 224 yazı, 9 kategori: dunyadan 75, destekler-ve-mevzuat 41, sorunlar 40, teknoloji 25, arastirma 21, yapilmasi-gerekenler 10, hava-ve-iklim 6, muhasebe-ve-vergi 5, b-recete 1 | `yayin/site/haber/icerik.json` |
| Site yayın aracı | `yazi-ekle.mjs` → `paketle.mjs` (denetim, "YAYIN DURDURULDU" kapısı) → testler → push | `yayin/YAYIN.md` |
| Site iş akışları | ayaz-bulten, ayaz-olcum, fiyat-cek, indexnow, istanbul-hal, kaynak-oku, zamanlayici | `.github/workflows` |
| Ayaz | Siteye kendisi yazmaz; site `Ayaz bülteni` iş akışıyla çeker. AgroEngine Ayaz'ı yalnız okur | `TALIMAT.md` |
| GitHub Actions | AgroEngine 36 iş akışı; yayın kapısı (16 Ara): `main` birleştirmesi ve kurulum yalnız GitHub yayını + editör onayıyla | `docs/SUNUCU_ILKESI.md` |

### 1.2 Ölçülemeyenler (bu oturumdan erişim yok)

| Konu | Durum | Nasıl ölçülür (sahip çalıştırır, salt okunur) |
|---|---|---|
| Cloudflare hesabı: plan (Free/Paid), DNS kayıtları, Access, Zero Trust | ÖLÇÜLEMEDİ | Panel → Workers & Pages → Plans; DNS → Records; Zero Trust → Access. Ya da `npx wrangler whoami` |
| Sunucunun anlık CPU, RAM, ağ, çalışan servisler | ÖLÇÜLEMEDİ | `uptime; free -m; df -h; systemctl list-units 'agroengine*'; docker ps; ss -tlnp` |
| Süren stres testi (`LIVE_STATUS.json` → `bitis`) | ÖLÇÜLEMEDİ | Sunucuda dosyayı oku; test sürerken kurulum yapılmaz |
| OpenAI ve Anthropic hesap harcama sınırları | ÖLÇÜLEMEDİ | Sağlayıcı konsolu → Billing / Limits |
| GitHub Actions son çalışma başarıları | ÖLÇÜLEMEDİ (bu oturumda) | Sistem paneli betiği zaten ölçüyor |

---

## 2. Önerilen teknik mimari

### 2.1 İlke

1. **Çekme modeli.** Hiçbir sistem diğerine itmez. Panel AgroEngine'den okur; site paneldeki onaylı paketi çeker.
   Böylece AgroEngine'in `AGENTS.md` madde 6 kuralı bozulmaz: AgroEngine Cloudflare'a ve siteye yazmaz.
2. **Sunucuya gelen bağlantı yok.** Ubuntu'da açık port açılmaz; Cloudflare Tunnel (`cloudflared`) yalnız dışarı bağlanır.
3. **Canlı siteye dokunmayan ayrı Worker.** Panel `cukurovadefteri` Worker'ında değil, ayrı `cukurovadefteri-yonetim`
   Worker'ında çalışır. Panel çökerse ya da hatalı dağıtılırsa site etkilenmez.
4. **Ayrı veritabanı.** Panel kendi D1 veritabanını (`newsroom-db`) kullanır; sitenin `cukurovadefteri-db`'si değişmez.
5. **Yeni ücretli servis yok.** Queues ve R2 yerine D1'de giden kutusu (outbox) tablosu ve cron kullanılır.

### 2.2 Çizim

```
                    ┌──────────────────── Cloudflare ─────────────────────┐
  Yönetici (iPhone, │  Access (MFA) ──► yonetim.cukurovadefteri.com        │
  masaüstü) ───────►│                   Worker: cukurovadefteri-yonetim    │
                    │                   ├─ D1: newsroom-db (içerik, sürüm, │
                    │                   │   doğrulama, maliyet, denetim,   │
                    │                   │   yayın kuyruğu, komutlar)       │
                    │                   ├─ cron: 5 dk özet çekme           │
                    │                   └─ /api/yayin/* (yalnız servis     │
                    │                       anahtarıyla, salt okunur)      │
                    │                          │            ▲              │
                    │  Access servis anahtarı  │            │ servis       │
                    │  agroengine-api.…  ◄─────┘            │ anahtarı     │
                    │  (Tunnel, insan girişi kapalı)        │              │
                    │                                       │              │
                    │  Worker: cukurovadefteri (CANLI SİTE, DEĞİŞMEZ)      │
                    │  D1: cukurovadefteri-db · KV: GORSEL                 │
                    └──────────────┬────────────────────────┼──────────────┘
                     cloudflared   │ (yalnız dışarı)        │
  ┌─────── Ubuntu (AgroEngine) ────▼───────┐   ┌── GitHub: tarimdapusula-brecete ──┐
  │ FastAPI 127.0.0.1:8765 /newsroom/v1    │   │ newsroom-yayin.yml (cron 30 dk)    │
  │ Editorial Orchestrator                 │   │  1. onaylı paketleri çeker         │
  │  ├─ 9 uzman editör + Baş Editör        │   │  2. yazi-ekle → paketle → test     │
  │  ├─ AI Model Gateway (bütçe kapısı)    │   │  3. aşama 12–13: taslak PR         │
  │  └─ Doğrulama motoru                   │   │     aşama 14: main'e push          │
  │ newsroom.sqlite3 (görev, maliyet defteri)│ │  4. sonucu panele bildirir (GET    │
  │ Araştırma döngüsü (DEĞİŞMEZ, bağımsız) │   │     ile değil: ayrı POST ucu)      │
  └────────────────────────────────────────┘   └──────────────┬─────────────────────┘
                                                              │ Workers Builds
  Ayaz (ayasiz-erken-uyari, veri dalı) ── panel yalnız okur    ▼ canlı site
```

### 2.3 Bileşenler ve nerede durdukları

| Bileşen | Yer | Not |
|---|---|---|
| Web yönetim arayüzü | Yeni özel depo `cukurova-defteri-yonetim`, Worker `cukurovadefteri-yonetim` | Bağımlılıksız HTML/JS, mobil öncelikli |
| Authentication | Cloudflare Access (Zero Trust Free, 50 kullanıcıya kadar), e-posta tek kullanımlık kod ya da Google/GitHub ile MFA | Worker ayrıca `Cf-Access-Jwt-Assertion` imzasını doğrular |
| Editorial Orchestrator API | Mevcut FastAPI'ye `/newsroom/v1` uçları | Yeni süreç değil, mevcut kapsayıcı |
| AI Model Gateway | Mevcut `model_router.py` genişletilir: token, USD, bütçe kapısı, OpenAI sağlayıcısı | Fiyat tablosu `config/model_fiyatlari.json` (kaynak ve tarih zorunlu) |
| Content Store | AgroEngine: `newsroom.sqlite3` (çalışma kopyası) · Panel: D1 `newsroom-db` (yönetim kopyası) | data dalına girmez (90 MB sınırı) |
| Editorial Audit Log | İki tarafta da yalnız ekleme yapılan tablo | Silme ve güncelleme yok |
| Publishing Queue | D1 `yayin_kuyrugu` (outbox) | Queues gerekmez |
| Çukurova Defteri Publisher | Site deposunda `newsroom-yayin.yml` | Mevcut `yazi-ekle.mjs` ve `paketle.mjs` kapıları kullanılır |
| Monitoring and Recovery | Panel cron'u + mevcut `scripts/sistem_paneli.py` çıktısı | Ölçülmeyen gösterge "ölçülemedi" |

### 2.4 Bağımsızlık kuralları

- Araştırma döngüsü (`cycle.sh`) Newsroom'a bağımlı değildir. Newsroom durursa araştırma sürer.
- Tunnel ya da panel kesilirse AgroEngine çalışmaya devam eder; panel "son okuma: … önce" gösterir.
- Yayın servisi durursa üretim ve doğrulama sürer; paketler kuyrukta bekler, kaybolmaz.
- "Sistemi durdur" komutu editoryal üretimi ve yayını durdurur, araştırmayı durdurmaz (ayrı "araştırmayı durdur" yok;
  araştırma yalnız sunucuda `systemctl` ile durur).

---

## 3. AI editör kadrosu

Sitenin 9 kategorisi 9 uzman editöre birebir karşılık gelir:

| # | Editör | Kategori | Uzmanlık |
|---|---|---|---|
| 1 | Dünya Editörü | `dunyadan` | Dünya gelişmesi ve Türkiye karşılaştırması |
| 2 | Teknoloji Editörü | `teknoloji` | Tarım teknolojileri, agtech |
| 3 | Araştırma Editörü | `arastirma` | Bilimsel yayın, yöntem, örneklem |
| 4 | Sorunlar Editörü | `sorunlar` | Neden-sonuç, sahadaki sorun |
| 5 | Çözüm Editörü | `yapilmasi-gerekenler` | Uygulanabilir öneri, pilot tasarımı |
| 6 | Destek ve Mevzuat Editörü | `destekler-ve-mevzuat` | Resmî Gazete, destek, kurum yetkisi |
| 7 | İklim Editörü | `hava-ve-iklim` | İklim, su, toprak; Ayaz verisini yalnız okur |
| 8 | Muhasebe ve Vergi Editörü | `muhasebe-ve-vergi` | Maliyet, vergi, finansman |
| 9 | Reçete Editörü | `b-recete` | Bitki koruma; en sıkı doğrulama |
| BE | Baş Editör | hepsi | Son değerlendirme; yazandan farklı model (mevcut `review_order` kuralı) |

Model seçimi: yazma ve sınıflandırma ücretsiz modellerde (Groq, OpenRouter :free) kalır; ücretli modeller
(OpenAI, Claude) Baş Editör ve zor görevlerde, bütçe kapısının arkasında kullanılır. Model değişikliği yalnız
`editor_model` tablosuna yeni satır ekler; geçmiş görev kayıtları eski modelle kalır.

Sınırlar: editör başka editörün çıktısını yalnız `inceleme` olarak okur, değiştiremez. Araştırma motorlarının yayın
kuyruğuna yazma yolu yoktur (kuyruk yalnız Baş Editör kararından sonra panelde dolar).

---

## 4. Veri modeli

### 4.1 Panel D1 (`newsroom-db`)

```sql
CREATE TABLE icerik (
  content_id TEXT PRIMARY KEY,          -- 'cd-' + ULID; sitedeki yazı id'si ayrı alan
  site_id TEXT UNIQUE,                  -- yayın sonrası yazi/<site_id>.html
  durum TEXT NOT NULL CHECK (durum IN ('arastiriliyor','siniflandirildi','editor_atandi','taslak',
     'dogrulama_bekliyor','duzeltme_gerekli','bas_editor','yayina_hazir','yayin_kuyrugunda','yayinlandi',
     'guncelleme_gerekli','istisna','reddedildi','geri_cekildi')),
  kategori TEXT, editor_id TEXT, oncelik INTEGER DEFAULT 5,
  guncel_surum INTEGER NOT NULL DEFAULT 1,
  test_verisi INTEGER NOT NULL DEFAULT 0,   -- 1 ise hiçbir sayaçta gerçek sayılmaz, yayımlanamaz
  olusturma TEXT NOT NULL, guncelleme TEXT NOT NULL
);
CREATE TABLE icerik_surum (             -- yalnız ekleme
  content_id TEXT, surum INTEGER, baslik TEXT, ozet TEXT, govde_json TEXT, etiketler TEXT,
  seo_baslik TEXT, seo_aciklama TEXT, gorseller_json TEXT, kaynaklar_json TEXT,
  ozet_sha256 TEXT NOT NULL, yazan TEXT, model TEXT, zaman TEXT,
  PRIMARY KEY (content_id, surum)
);
CREATE TABLE iddia_kanit (content_id TEXT, surum INTEGER, iddia TEXT, kaynak_url TEXT, alinti TEXT, durum TEXT);
CREATE TABLE dogrulama (
  content_id TEXT, surum INTEGER, kontrol TEXT,   -- kaynak_erisim, kaynak_guven, iddia_dayanak, tarih_tutarlilik,
                                                  -- celiski, mukerrer, bilimsel, gorsel_hak, kopya, sema
  sonuc TEXT CHECK (sonuc IN ('BASARILI','BASARISIZ','OLCULEMEDI')), ayrinti TEXT, zaman TEXT,
  PRIMARY KEY (content_id, surum, kontrol)
);
CREATE TABLE degerlendirme (content_id TEXT, surum INTEGER, degerlendiren TEXT, rol TEXT, karar TEXT, not_metni TEXT, model TEXT, zaman TEXT);
CREATE TABLE editor (editor_id TEXT PRIMARY KEY, ad TEXT, kategori TEXT, gorev_tanimi TEXT, etkin INTEGER, guncelleme TEXT);
CREATE TABLE editor_model (editor_id TEXT, saglayici TEXT, model TEXT, surum TEXT, baslangic TEXT, degistiren TEXT);
CREATE TABLE gorev (gorev_id TEXT PRIMARY KEY, content_id TEXT, editor_id TEXT, tur TEXT, durum TEXT, deneme INTEGER,
                    model TEXT, sure_ms INTEGER, giris_token INTEGER, cikis_token INTEGER, usd REAL, hata_kodu TEXT,
                    baslangic TEXT, bitis TEXT);
CREATE TABLE maliyet (cagri_id TEXT PRIMARY KEY, zaman TEXT, gun TEXT, ay TEXT, saglayici TEXT, model TEXT,
                      editor_id TEXT, content_id TEXT, gorev_id TEXT, giris_token INTEGER, cikis_token INTEGER,
                      usd REAL, fiyat_surumu TEXT, basarili INTEGER, kaynak TEXT CHECK (kaynak IN ('api_usage','tahmin')));
CREATE TABLE butce (anahtar TEXT PRIMARY KEY, deger REAL, degistiren TEXT, zaman TEXT);
  -- aylik_toplam=30, uyari=24, kritik=27, gunluk_toplam, makale_basi_azami, gorev_basi_azami_token, model:<ad>
CREATE TABLE yayin_kuyrugu (
  content_id TEXT, surum INTEGER, islem TEXT CHECK (islem IN ('yayimla','guncelle','geri_cek')),
  idempotency_key TEXT UNIQUE NOT NULL,   -- sha256(content_id|surum|islem)
  planlanan TEXT, durum TEXT, deneme INTEGER DEFAULT 0, son_hata TEXT, pr_no INTEGER, commit_sha TEXT,
  yayin_url TEXT, olusturma TEXT, bitis TEXT
);
CREATE TABLE komut (komut_id TEXT PRIMARY KEY, tur TEXT, parametre TEXT, veren TEXT, rol TEXT, zaman TEXT,
                    durum TEXT, uygulanma TEXT);   -- sunucu çeker, uygular, sonucu yazar
CREATE TABLE anahtar_durum (ad TEXT PRIMARY KEY, deger TEXT, degistiren TEXT, zaman TEXT);
  -- editoryal_uretim, yayin_kuyrugu_beklet, yayin_servisi, pahali_model
CREATE TABLE denetim (islem_id TEXT PRIMARY KEY, zaman TEXT, baslatan TEXT, tur TEXT, content_id TEXT, model TEXT,
                      sonuc TEXT, hata_kodu TEXT, sure_ms INTEGER, ayrinti TEXT);  -- gizli bilgi yazılmaz
CREATE TABLE saglik_ornegi (zaman TEXT, bilesen TEXT, durum TEXT, deger_json TEXT);
CREATE TABLE performans (site_id TEXT, gun TEXT, olcu TEXT, deger REAL, kaynak TEXT, PRIMARY KEY (site_id, gun, olcu));
```

Kurallar: `icerik_surum`, `maliyet`, `denetim` yalnız eklenir (Worker kodunda UPDATE/DELETE yok; testle denetlenir).
Ölçülmemiş metrik satır olarak yazılmaz; panel yokluğu "ölçülemedi" diye gösterir.

### 4.2 AgroEngine (`newsroom.sqlite3`, sunucu)

Aynı `gorev`, `maliyet`, `icerik_surum`, `dogrulama` şeması; panel bunları cron ile `?sonra=<imleç>` artımlı çeker.
Gerçek kaynak AgroEngine'dir; panel kopyası yönetim ve görünüm içindir. Mevcut `workflow.sqlite3` ve DuckDB arşivleri
değişmez; köprü tablosu `newsroom_kayit(record_id, content_id)` ile bağlanır.

---

## 5. API ve servis sözleşmeleri

### 5.1 AgroEngine → (Tunnel) → panel: `agroengine-api.cukurovadefteri.com/newsroom/v1`

Erişim: Cloudflare Access **yalnız servis anahtarı** (insan girişi kapalı) + uygulamada ikinci anahtar
(`NEWSROOM_PANEL_TOKEN`, sabit zamanlı karşılaştırma). Bütün yanıtlar `publish_enabled:false` taşır.

| Yöntem | Uç | Ne yapar |
|---|---|---|
| GET | `/saglik` | Döngü, kuyruk, son başarılı işlem, CPU yükü, RAM, disk (mevcut `server-status`) |
| GET | `/icerik?sonra=<imleç>&limit=100` | Yeni/değişen içerik ve sürümler |
| GET | `/gorev?sonra=…` | Görev kayıtları |
| GET | `/maliyet?sonra=…` | Çağrı başına token ve USD |
| GET | `/dogrulama?sonra=…` | Kontrol sonuçları |
| GET | `/komut` | (Panel değil, sunucu çağırır: bkz. 5.2) |
| POST | `/gorev` | Editoryal görev oluştur `{konu, kategori, oncelik}` |
| POST | `/gorev/{id}/oncelik` | Öncelik değiştir |
| POST | `/anahtar` | `editoryal_uretim`, `pahali_model` aç/kapa |
| POST | `/editor/{id}` | Etkinleştir, devre dışı bırak, model değiştir |
| POST | `/rapor` | Sağlık raporu üret |

Her POST `Idempotency-Key` başlığı ister; aynı anahtar ikinci kez uygulanmaz.

### 5.2 Panel yayın uçları (site iş akışı çağırır)

| Yöntem | Uç | Ne yapar |
|---|---|---|
| GET | `/api/yayin/bekleyen` | `yayin_kuyrugu` içinde zamanı gelmiş, beklemede olmayan paketler; `yayin_servisi=kapali` ya da `yayin_kuyrugu_beklet=acik` ise boş liste |
| POST | `/api/yayin/sonuc` | `{idempotency_key, durum, pr_no, commit_sha, yayin_url, hata}` |

Erişim: ayrı Access servis anahtarı (yalnız bu iki uç). Yayın paketi şeması sitenin `icerik.json` yazı şemasıyla
aynıdır (`id, tur, tarih, yer, etiket, kategori, baslik, seoBaslik, ozet, govde, kaynaklar …`) + `content_id`, `surum`,
`ai_destekli: true`, `onaylayan`, `onay_zamani`.

### 5.3 Site yayın iş akışı (`newsroom-yayin.yml`, site deposu)

1. Depo değişkeni `NEWSROOM_YAYIN` (`kapali` | `golge` | `pr` | `canli`, varsayılan **kapali**).
2. Bekleyen paketleri çeker. Her paket için: `site_id` `icerik.json`'da varsa ve özet aynıysa **atlar** (mükerrer yok).
3. `yazi-ekle.mjs` → `paketle.mjs` → `node --test`. Biri düşerse paket `basarisiz`, site değişmez.
4. `golge`: yalnız çalışır ve raporlar. `pr`: taslak PR açar. `canli` (aşama 14): `main`'e push → Workers Builds.
5. Sonucu panele bildirir; IndexNow mevcut `indexnow.yml` ile.
6. Geri çekme: yazı silinmez; `durum: geri_cekildi` alanıyla sayfa "geri çekildi" notu ve `noindex` alır (site tarafında
   küçük ek gerekir, ayrı PR).

---

## 6. Güvenlik ve yetki planı

### 6.1 Roller

| Yetki | Sistem yöneticisi | Editoryal yönetici (sonra) | Teknik ekip | Denetçi (sonra) |
|---|---|---|---|---|
| Bütün modülleri görme | ✔ | ✔ | ✔ (maliyet ayrıntısı hariç değil, salt okunur) | ✔ salt okunur |
| İçerik onayı, yayın kuyruğuna alma | ✔ | ✔ | ✘ | ✘ |
| Yayın servisi aç/kapa, acil geri çekme | ✔ | ✘ | ✘ | ✘ |
| Model değiştirme | ✔ | ✘ | ✘ | ✘ |
| Bütçe değiştirme | ✔ | ✘ | ✘ | ✘ |
| Sistem yapılandırması | ✔ | ✘ | sınırlı (bağlantı testi, sağlık raporu) | ✘ |
| Hata kayıtları | ✔ | ✔ | ✔ | ✔ |

Rol, Access kimliğindeki e-postaya göre D1 `kullanici` tablosundan okunur; Worker her istekte JWT imzasını doğrular.
Yayın, model ve yapılandırma yetkileri ayrı izinlerdir (`yayin`, `model`, `sistem`, `butce`).

### 6.2 Kurallar

- Sunucuda yeni açık port yok; `cloudflared` yalnız `127.0.0.1:8765`'i yayar.
- Anahtarlar: Cloudflare Worker sırları (`wrangler secret`), GitHub Secrets, sunucuda `/etc/agroengine/*` (640). Depoda yok.
- Günlüğe yazılmaz: anahtar, token, Access JWT, istek başlıkları. Denetim kaydı yalnız işlem özetini tutar.
- Doğrulamada BAŞARISIZ uydurma kaynak, doğrulanamayan önemli iddia ya da ciddi çelişki → içerik kuyruğa giremez.
- Güvenlik hatası (imza doğrulanamadı, beklenmeyen 401/403, şema dışı paket) → `yayin_servisi` kendiliğinden `kapali`.
- Bütçe kapısı güvenlik ve doğrulamayı kapatmaz: bütçe dolunca içerik bekler, doğrulama atlanmaz. Belirleyici
  kontroller (bağlantı erişimi, şema, mükerrer, tarih) AI gerektirmez ve her zaman çalışır.

---

## 7. Panel ekranları (taslak)

Mobil: tek sütun, altta 5 sekmeli menü (Genel, İçerik, Yayın, Maliyet, Daha), tablolar kart listesine dönüşür.

```
┌ Genel Bakış ─────────────────────────────── son okuma: 3 dk önce ┐
│ Araştırma (bugün)  Makale  Atanmış  Doğrulama  Baş Ed.  Hazır     │
│      ölçülemedi       4       6        3          2       1       │
│ Yayınlanan  Başarısız yayın  İstisna   AI bugün   AI bu ay  CPU/RAM│
│      0             0            1       0,42 $   7,80/30 $  0,3/4%│
│ Yayın servisi: KAPALI (gölge)   Araştırma döngüsü: çalışıyor       │
│ [Editoryal üretimi durdur] [Yayın kuyruğunu beklet] [Sağlık raporu]│
└───────────────────────────────────────────────────────────────────┘
┌ İçerik: cd-01JF… ─────────────────── durum: Baş Editör ┐
│ Başlık · Özet · Kategori: dunyadan · Editör: Dünya      │
│ [Sürüm 3 ▾] [Fark] Kaynaklar (4) · İddia-kanıt (7/7)    │
│ Doğrulama: ✔✔✔✔✔✔ ? ✔✔✔   (? = ölçülemedi: görsel hak) │
│ Baş Editör: "kaynak 2 tarih tutarsız" → düzeltme        │
│ [Onayla → kuyruğa] [Düzeltmeye gönder] [Reddet]         │
└─────────────────────────────────────────────────────────┘
┌ AI Maliyet ──────────────────────── Aralık: 7,80 / 30 $ ┐
│ ████████░░░░░░░░░░░░░░░░░░░  uyarı 24 · kritik 27 · dur 30│
│ Sağlayıcı | Model | Editör | Makale başı | Giriş/Çıkış tok │
│ Başarısız çağrı maliyeti: 0,06 $                          │
└──────────────────────────────────────────────────────────┘
```

(Rakamlar yalnız yerleşim örneğidir; panelde örnek veri gösterilmez, test verisi "TEST" etiketiyle ayrılır.)

---

## 8. Kaynak tüketimi tahmini

| Nerede | Ek yük | Dayanak |
|---|---|---|
| Ubuntu: `cloudflared` | ~30–60 MB RAM, boşta CPU ihmal edilir | `MemoryMax=128M` ile sınırlanır |
| Ubuntu: `/newsroom/v1` uçları | Mevcut FastAPI kapsayıcısında; 5 dk'da bir artımlı okuma | Yeni süreç yok |
| Ubuntu: editör görevleri | AI çağrıları ağ bekler, CPU değil; eşzamanlılık 2 | Döngüyle aynı `MemoryMax` altında değil, ayrı `agroengine-newsroom.service` `MemoryMax=1G` |
| Ağ | Artımlı JSON; günde birkaç MB | Ham veri taşınmaz |
| Cloudflare | Worker istekleri günde birkaç bin; D1 birkaç MB | Free plan sınırları içinde (doğrulanacak) |

Sunucuda 24 GB'ın ~1 GB'ı kullanılıyor (15 Ara ölçümü). Ek yük araştırma döngüsünün 20 GB tavanını etkilemez.
"Mevcut bellek sorunu" eski 4 GB sunucuya aitti; yeni ölçümde sorun görünmüyor, ama stres testi bitmeden kurulum yapılmaz.

## 9. Aylık maliyet tahmini

### 9.1 Altyapı

| Kalem | Tahmin | Not |
|---|---|---|
| Ubuntu sunucu | 0 ek | Mevcut |
| Workers, D1, Access (≤50 kullanıcı), Tunnel | 0 USD (Free plan sınırlarında) | Sitenin mevcut planı ÖLÇÜLEMEDİ; Free ise yeterli |
| Queues, R2 | Kullanılmıyor | D1 outbox yeterli |
| GitHub Actions | 0 (açık depo) | Site deposu açık |

### 9.2 AI (tavan 30 USD)

Bütçe kodla ve sağlayıcı konsolunda iki kez kilitlenir:

1. **Kodda:** her çağrıdan önce `ay_harcama + (giris_token × giris_fiyati + max_tokens × cikis_fiyati)` hesaplanır;
   30 USD'yi aşacaksa çağrı yapılmaz (rezervasyon). Çağrıdan sonra gerçek `usage` alanıyla düzeltilir.
   24 USD uyarı, 27 USD kritik (yalnız Baş Editör çağrıları), 30 USD dur (yalnız ücretsiz modeller).
2. **Sağlayıcıda:** OpenAI proje bütçesi ve Anthropic çalışma alanı harcama sınırı sahip tarafından ayarlanır
   (ör. ikisi toplam 30 USD). Kod hatası olsa bile tavan aşılmaz.

Makale başı tahmini token (ölçülmedi, ilk 7 günlük gölge çalışmada ölçülecek):

| Adım | Giriş | Çıkış | Model türü |
|---|---|---|---|
| Sınıflandırma | 2 bin | 0,3 bin | ücretsiz |
| Taslak (uzman editör) | 15 bin | 3 bin | ücretsiz |
| Akran incelemesi | 8 bin | 1 bin | ücretsiz |
| Doğrulama yardımı | 10 bin | 1 bin | ücretsiz / ucuz ücretli |
| Baş Editör | 12 bin | 1 bin | ücretli |

Ücretli kısım makale başı ~12 bin giriş + 1 bin çıkış token. USD karşılığı `config/model_fiyatlari.json`'daki
sağlayıcı fiyatıyla hesaplanır; fiyatlar bu belgede **bilerek yazılmadı** (sahip sağlayıcı sayfasından doğrulayıp
tarihiyle girer). Hesap biçimi: `aylik_usd = makale_sayisi × (12 000 × giris_fiyati + 1 000 × cikis_fiyati) / 1e6`.
Hedef: günde 2–4 makale ile 30 USD'nin yarısının altında kalmak. Ölçüm bunu doğrulamazsa ücretli model yalnız
Baş Editörde kalır.

Not: Mevcut DeepSeek ön ödemesi (12 USD) bu bütçeye dahil edilir mi? Sahip kararı.

---

## 10. Geliştirme görev listesi ve takvim

Her satır ayrı dal ve ayrı PR. Kod depoları: **Y** = yeni `cukurova-defteri-yonetim`, **A** = AgroEngine
(`ai/claude/newsroom-*` dalları), **S** = site deposu. Sahip işleri **⚑** ile işaretli.

| Aşama | İş | Depo | Kim | Süre |
|---|---|---|---|---|
| 1 | Salt okunur inceleme (bu belge) | — | Claude | bitti; Cloudflare/sunucu ölçümü ⚑ |
| 1 | Sunucu ve Cloudflare salt okunur ölçüm komutlarını çalıştır, sonucu ilet | — | ⚑ | 30 dk |
| 2 | Bu planın onayı; AGENTS.md ve ZERO_SPEND.md için kural değişikliği kararı (30 USD, OpenAI) | A | ⚑ | — |
| 3 | `cukurova-defteri-yonetim` deposu (özel), Worker iskeleti, D1 şeması, test ortamı `*.workers.dev` | Y | Claude | 2 gün |
| 4 | DNS `yonetim.` ve Access uygulaması, MFA, iki rol | Cloudflare | ⚑ (adım adım kılavuz Claude) | 1 saat |
| 5 | `cloudflared` kurulumu, `agroengine-api.` servis anahtarlı Access | sunucu | ⚑ kılavuzla | 1 saat |
| 5 | FastAPI `/newsroom/v1` salt okunur uçlar + testler | A | Claude | 2 gün |
| 6 | Genel Bakış + Sistem Sağlığı | Y | Claude | 3 gün |
| 7 | Editör kadrosu, `editor_model`, orchestrator görev akışı (yalnız ücretsiz modeller) | A + Y | Claude | 5 gün |
| 8 | İçerik Merkezi, sürümleme, Doğrulama Merkezi (10 kontrol) | A + Y | Claude | 5 gün |
| 8 | Yayın kuyruğu + `newsroom-yayin.yml` (`kapali`/`golge`) | Y + S | Claude | 3 gün |
| 9 | Model Gateway: token/USD kaydı, OpenAI sağlayıcısı, bütçe kapısı, fiyat tablosu | A | Claude | 3 gün |
| 9 | Sağlayıcı konsollarında harcama sınırı | — | ⚑ | 15 dk |
| 10 | Yayın Takvimi, Performans (yalnız ölçülen: IndexNow, bağlantı denetimi; Search Console sonra), Denetim | Y | Claude | 4 gün |
| 11 | Güvenlik ve performans testleri (aşağıdaki liste) | hepsi | Claude | 2 gün |
| 12 | 7 gün gölge çalışma: üretim gerçek, yayın `golge` | — | sistem | 7 gün |
| 13 | Kontrollü pilot: `pr` kipi, her yayın insan birleştirmesiyle | — | ⚑ onay | 7–14 gün |
| 14 | `canli` kipi: ayrı yazılı yetkiyle | S | ⚑ | — |

Toplam geliştirme yaklaşık 6 hafta, gölge ve pilotla 8–9 hafta.

## 11. Kabul testleri (henüz hiçbiri çalıştırılmadı)

| Test | Nasıl | Sonuç |
|---|---|---|
| Panel erişim / yönetici giriş | Access olmadan 302, JWT'siz doğrudan Worker isteği 403 | ÖLÇÜLEMEDİ |
| Mobil uyumluluk | Playwright iPhone 15 ve 375 px; yatay kaydırma yok | ÖLÇÜLEMEDİ |
| Yönetici / teknik ekip yetki sınırı | Teknik ekip yayın, bütçe, model uçlarında 403 | ÖLÇÜLEMEDİ |
| Cloudflare ve Ubuntu bağlantısı | Servis anahtarıyla 200, anahtarsız 403; tunnel kesikken panel "ölçülemedi" | ÖLÇÜLEMEDİ |
| API güvenlik | Yanlış Idempotency-Key, şema dışı gövde, eski JWT | ÖLÇÜLEMEDİ |
| AI model bağlantısı | Her sağlayıcıya tek küçük çağrı, usage kaydı | ÖLÇÜLEMEDİ |
| 30 USD bütçe sınırı | Sahte fiyatla 23,9 / 24 / 27 / 29,99 / 30 senaryoları; 30'da çağrı gitmiyor | ÖLÇÜLEMEDİ |
| Editör görev dağıtımı, model değiştirme | Model değişince eski görev kayıtları aynı | ÖLÇÜLEMEDİ |
| Görev kuyruğu | Sunucu yeniden başlatmada iş kaybı yok | ÖLÇÜLEMEDİ |
| İçerik sürümleme / veri kaybı | UPDATE/DELETE denemesi reddediliyor; D1 yedeğinden geri yükleme | ÖLÇÜLEMEDİ |
| Doğrulama raporu | Uydurma kaynaklı test içeriği kuyruğa giremiyor | ÖLÇÜLEMEDİ |
| Yayın adaptörü / mükerrer yayın | Aynı paket iki kez → tek yazı | ÖLÇÜLEMEDİ |
| Yayın durdurma | `beklet` iken liste boş, kayıtlar duruyor | ÖLÇÜLEMEDİ |
| Servis kesintisi | Panel kapalıyken araştırma döngüsü sürüyor | ÖLÇÜLEMEDİ |
| Bellek ve CPU | Gölge çalışmada `newsroom` servisinin tepe RAM'i | ÖLÇÜLEMEDİ |
| Yedekleme ve geri yükleme | `wrangler d1 export` + sunucu SQLite yedeği + geri yükleme denemesi | ÖLÇÜLEMEDİ |
| İşlem kayıtları | Her komut denetimde; kayıtta anahtar yok (desen taraması) | ÖLÇÜLEMEDİ |

## 12. Risk ve geri dönüş planı

| Risk | Önlem | Geri dönüş |
|---|---|---|
| Panel hatası canlı siteyi bozar | Ayrı Worker, ayrı D1; site Worker'ına dokunulmaz | Panel Worker'ını önceki sürüme döndür (`wrangler rollback`) |
| Hatalı yazı yayımlanır | `paketle.mjs` kapısı, pilotta insan birleştirmesi | Site deposunda revert; Workers Builds 1 dk'da geri alır |
| Mükerrer yayın | `idempotency_key` UNIQUE + `icerik.json` id denetimi | Tekrarı revert et |
| Bütçe aşımı | Kod rezervasyonu + sağlayıcı konsol sınırı | `pahali_model=kapali` |
| Sunucu dışarı açılır | Tunnel yalnız servis anahtarı; açık port yok | `cloudflared` durdur; panel salt okunur kalır |
| Anahtar sızar | Kısa ömürlü servis anahtarı, rotasyon | Access'te anahtarı iptal et |
| data dalı 90 MB sınırı | Newsroom verisi data dalına girmez | — |
| Kural çatışması (AGENTS.md madde 6) | Çekme modeli: AgroEngine yazmaz | Sahip kuralı açıkça günceller |
| Stres testi sırasında kurulum | `LIVE_STATUS.json` kontrolü kurulum adımında | Kurulumu ertele |
| D1 veri kaybı | Günlük `d1 export` (GitHub Actions, şifreli yedek mevcut düzende) + Time Travel | Geri yükle, denemesi aylık |

Genel geri dönüş: her aşama yalnız yeni dosya ve yeni servis ekler. `NEWSROOM_YAYIN=kapali`, `cloudflared` durdur ve
panel Worker'ını sil: sistem bugünkü hâline döner; AgroEngine, Ayaz ve site etkilenmez.

## 13. Sahip kararı gereken konular

1. Panel kodu için yeni özel depo `cukurova-defteri-yonetim` açılsın mı?
2. AgroEngine kuralları: 30 USD aylık bütçe ve OpenAI eklenmesi `ZERO_SPEND.md` ve `AGENTS.md`'ye yazılsın mı?
   DeepSeek ön ödemesi bu bütçeye dahil mi?
3. Sitenin Cloudflare planı (Free/Paid) ve Access için kullanılacak giriş yöntemi (e-posta kodu / Google / GitHub).
4. Pilotta günde en çok kaç yazı (öneri: 2).
