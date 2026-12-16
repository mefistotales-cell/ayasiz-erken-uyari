# Bekleyen işler (sahip "başla" diyene kadar hiçbiri yapılmaz)

Kayıt tarihi: 16 Aralık 2026 · Durum: **BEKLİYOR** · Canlı sistemde değişiklik yok.

## Sıra

| # | İş | Belge | Durum |
|---|---|---|---|
| 0 | Ortak temel: Model Gateway (token, USD, bütçe kapısı) ve Orchestrator görev kuyruğu (kimlik, durum, süre, maliyet, sonuç) | `ILK_TESLIMAT.md` §2–§5, §9 | Bekliyor |
| 1 | Çukurova Defteri Newsroom yönetim paneli (yonetim.cukurovadefteri.com, Cloudflare Access, 30 USD aylık AI tavanı) | `ILK_TESLIMAT.md` | İlk teslimat hazır, onay bekliyor |
| 2 | AgroEngine otonom zekâ, sürekli gelişim ve kalıcı bilgi hazinesi | Bu belge, aşağıda | Talimat kayıtlı; inceleme yapılmadı |

İş 2'nin yönetim ekranı ayrı panel değil, Newsroom panelinin "AgroEngine" bölümü olur.

## Başlamak için sahipten gerekenler

1. Sunucu ölçümü (salt okunur): `uptime; free -m; df -h; systemctl list-units 'agroengine*'; docker ps; ss -tlnp`
   ve süren stres testi varsa `LIVE_STATUS.json` → `bitis`.
2. Cloudflare planı (Free/Paid) ve Access giriş yöntemi (e-posta kodu / Google / GitHub).
3. Bütçe kararı: 30 USD ve OpenAI, AgroEngine `ZERO_SPEND.md` ve `AGENTS.md` kurallarına yazılsın mı; DeepSeek
   ön ödemesi (12 USD) bu bütçeye dahil mi.
4. Panel için yeni özel depo `cukurova-defteri-yonetim` açılsın mı.

---

## İş 2: AgroEngine otonom zekâ talimatı (özet)

Sahibin talimatı, 16 Aralık 2026. Ana hedef: kendi araştırma gündemini oluşturan, geçmişini koruyan, bilgiyi
ilişkilendiren, senaryo değerlendiren ve kendi yazılımı için öneri üreten bir yapay zekâ araştırma organizasyonu.

Üç yetenek, AgroEngine Orchestrator koordinasyonunda:
1. Sürekli gelişen yazılım ve mühendislik organizasyonu (mimar, backend, veri, yapay zekâ, test, güvenlik,
   performans/maliyet rolleri; ortak model geçidi, ayrı abonelik yok).
2. Kalıcı, ilişkisel, büyüyen bilgi hazinesi (ham arşiv, yapılandırılmış kayıt, vektör arama, bilgi grafiği, iddia-kanıt,
   analiz geçmişi, senaryo sonuçları, sürüm geçmişi, kaynak güvenilirliği, yedek ve bütünlük).
3. Otonom keşif, bilgi açığı ve binlerce senaryo değerlendirme motoru.

Bağlayıcı kurallar:
- Mevcut motorlar, veri toplama, kaynak havuzu, DuckDB ve arşivler, iş akışları, dallanma düzeni korunur.
- Yeni altyapı ancak mevcut altyapının yetmediği kanıtlanırsa eklenir.
- Çukurova Defteri yayın sınırı korunur. **AYAZ ve KEŞİF açık onay olmadan kapsama girmez.**
- Yeni bilgi eskiyi silmez; çelişkili kayıtlar korunur. Korelasyon nedensellik diye sunulmaz.
- Eksik veriyle yapılan hesap varsayım diye işaretlenir. Senaryolar anlamlı, hesaplanabilir, tekrarlanabilir olmalı.
- Model adı ve fiyatı sağlayıcının güncel resmî belgesinden doğrulanır.
- Kod değişikliği: ayrı dal → otomatik test → güvenlik kontrolü → bağımsız inceleme → PR → yetkili onayı.
- Testler BAŞARILI / BAŞARISIZ / ÖLÇÜLEMEDİ; çalıştırılmayan test başarılı sayılmaz.

Aşamalar: (1) inceleme, (2) Orchestrator ve görev yönetimi, (3) kalıcı bilgi hazinesi, (4) bilgi açığı ve keşif,
(5) senaryo motoru, (6) otonom geliştirme ekibi, (7) uzun süreli dayanıklılık testi.

Zorunlu 18 test: kayıt oluşturma, eski bilgiyi bulma, ilişki kurma, çelişki koruma, kaynak doğrulama, mükerrer önleme,
sürüm geçmişi, yedek/geri yükleme, binlerce senaryo, tekrarlanabilirlik, paralel görev, ajan arızasında süreklilik,
model değişimi, maliyet kontrolü, yetki/güvenlik, performans/yük, regresyon, üretimde geri alma.

İlk teslimat (kod yazmadan önce, 12 rapor): mevcut mimari; veri ve hafıza altyapısı; geliştirme ekibi mimarisi;
Orchestrator tasarımı; bilgi hazinesi veri modeli; bilgi grafiği tasarımı; senaryo motoru tasarımı; model yönetimi ve
maliyet planı; güvenlik ve yetki planı; performans ve kapasite; aşamalı takvim; test ve geri alma planı.

### Ön bulgu (yalnız dosya adları ve belgelerden; kod ayrıntılı incelenmedi)

Kısmen var:
- Kalıcı hafıza: `app/knowledge.py`, `app/research_memory.py`, `app/memory_restore.py`, `research.duckdb`.
- Kanıt sözleşmesi: varsayım → aday → künye → doğrulandı → editör onaylı (`docs/EVIDENCE_CONTRACT.md`);
  çapraz doğrulama `app/cross_verify.py`.
- Çelişki/tutarlılık: `app/consistency.py`, `consistency.duckdb`.
- Gündem ve açıklar: `app/arastirma_gundemi.py`, `gaps-registry.json`, `config/bilgi_hazinesi_eksikleri.json`.
- Orchestrator: `app/agroengine_orchestrator.py` (5 motor, motor düşünce diğerleri sürer).
- Öğrenme ve hata: `app/engine_evolution.py`, `app/kusur_kaydi.py`, `config/golden_set.json`.
- Yedek: `backup.yml` (haftalık şifreli yedek + geri yükleme denemesi).
- Anlamsal arama: yol haritasında Ocak–Mart 2027 (DuckDB'de vektör, ONNX Runtime).

Eksik:
- Bilgi grafiği yok (NetworkX/RDFLib yalnız planda).
- Senaryo motoru tek formül (`app/policy.py` → `scenario`); çok değişkenli motor baştan tasarlanmalı.
- Otonom geliştirme ekibi yok.
- `model_usage` tablosunda token ve USD yok (İş 0 ile çözülür).
- data dalında 90 MB tek dosya sınırı yaklaşıyor; graf ve vektörler sunucuda ayrı tutulmalı.

Başlarken ilk iş kod değil, yukarıdaki 12 maddelik rapordur.
