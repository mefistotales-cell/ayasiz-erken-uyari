"""Uzun süreli bağımsız test: yayımlanan don/ayaz kuralının canlı (ileriye dönük) sınavı.

Kural ve ayarlar (config/kalibrasyon.json) 2024-25 ve 2025-26 kışlarında seçildi; canlı kayıtlar o kışlardan sonradır,
bu yüzden ayar seçiminde hiç kullanılmamış, gerçekten bağımsız bir örnektir. Kural değişirse (ayar dosyasının parmak izi
değişir) sayaç yeni bir dönem başlatır: farklı kuralların sonuçları karıştırılmaz.

Çıktı (dogrulama/uzun_test.json):
- donemler: her kural sürümü için toplam ve ay ay olay tablosu (don ≤ 0 °C yüksek uyarı; ayaz ≤ 2 °C orta ve üstü),
  %95 Wilson aralığıyla;
- beklenti: geriye dönük bağımsız testteki (veri/dogrulama/bagimsiz_test.json) kaçırma ve yanlış alarm aralıkları;
  canlı sonuç bu aralığın dışına çıkarsa `beklentiden_sapma` yazılır;
- yeterlilik: güvenilir bir karar için gereken olay sayısı (en az 30 don olayı) ve şu ana kadarki sayı.
Yalnız kalite standardından (A/B) geçen istasyonlar ve gece penceresinden önce alınmış tahminler sayılır.
"""
import hashlib
import json
import os

from .ortak import KOK

EN_AZ_OLAY = 30
BAGIMSIZ = os.path.join(KOK, "veri", "dogrulama", "bagimsiz_test.json")


def kural_izi(yol=None, bulgular=None):
    """Kalibrasyon ayarı + bültene uygulanan doğrulanmış bulgular. Bulgu yoksa iz eskisiyle aynıdır."""
    yol = yol or os.path.join(KOK, "config", "kalibrasyon.json")
    with open(yol, "rb") as f:
        h = hashlib.sha256(f.read())
    if bulgular:
        h.update(("|" + ",".join(sorted(bulgular))).encode())
    return h.hexdigest()[:12]


def beklenti(yol=BAGIMSIZ):
    if not os.path.exists(yol):
        return None
    with open(yol, encoding="utf-8") as f:
        d = json.load(f)
    y = d.get("yururlukteki_ayar_2025_26", {})
    sonuc = {}
    for oncu, t in y.items():
        sonuc[oncu] = {tur: {"kacirma_ga95": v.get("kacirma_ga95"), "yanlis_alarm_ga95": v.get("yanlis_alarm_ga95")}
                       for tur, v in t.items() if isinstance(v, dict)}
    return {"kaynak": "veri/dogrulama/bagimsiz_test.json (yürürlükteki ayar, 2025-26 kışı)", "oncu_gun": sonuc}


def _sapma(tablo, bek):
    """Canlı oranın %95 aralığı beklenti aralığıyla hiç örtüşmüyorsa işaret."""
    notlar = []
    for ad in ("kacirma", "yanlis_alarm"):
        c, b = tablo.get(ad + "_ga95"), (bek or {}).get(ad + "_ga95")
        if c and b and (c[0] > b[1] or c[1] < b[0]):
            notlar.append(ad + (" beklenenden kötü" if c[0] > b[1] else " beklenenden iyi"))
    return notlar


def hesapla(kayitlar, kullan, izi=None, bek=None):
    """kayitlar: canlı kayıt satırları. Her istasyon × gece için pencere öncesi en yeni ENS koşusu; kuralın değerlendirmesi
    o kaydın içine yazılan `kural_izi` ile dönemlere ayrılır (yoksa yürürlükteki iz)."""
    from . import dogrulama, kalibrasyon
    izi = izi or kural_izi()
    secili = {}
    for k in kayitlar:
        if (k.get("kaynak") == "ens" and k.get("olcum_c") is not None and k.get("pencere_oncesi")
                and k["istasyon"] in kullan):
            a = (k["istasyon"], k["gece"])
            if a not in secili or k["kosu"] > secili[a]["kosu"]:
                secili[a] = k
    donem = {}
    for (ist, gece), k in sorted(secili.items(), key=lambda x: x[0][1]):
        # Kayıt yazıldığında yürürlükteki kural (doğrulanmış bulgular uygulanıyorsa kayıtta "kural" alanı)
        sapma, _ = kalibrasyon.sapma_bilgiyle(kayitlar, ist, gece, k["uyeler"], k.get("kural"))
        d = kalibrasyon.degerlendir(k["uyeler"], sapma)
        D = donem.setdefault(k.get("kural_izi") or izi, {"ilk_gece": gece, "son_gece": gece, "aylar": {}, "don": [], "ayaz": [],
                                                       "oncu": {}})
        D["son_gece"] = gece
        cift_don = (d["seviye"] == "yuksek", k["olcum_c"] <= 0.0)
        cift_ayaz = (d["seviye"] in ("yuksek", "orta"), k["olcum_c"] <= 2.0)
        D["don"].append(cift_don)
        D["ayaz"].append(cift_ayaz)
        A = D["aylar"].setdefault(gece[:7], {"don": [], "ayaz": []})
        A["don"].append(cift_don)
        A["ayaz"].append(cift_ayaz)
        O = D["oncu"].setdefault(str(k.get("oncu_gun")), {"don": [], "ayaz": []})
        O["don"].append(cift_don)
        O["ayaz"].append(cift_ayaz)
    bek = bek if bek is not None else beklenti()
    cikti = {}
    for z, D in donem.items():
        don, ayaz = dogrulama.olay_tablosu(D["don"]), dogrulama.olay_tablosu(D["ayaz"])
        b0 = ((bek or {}).get("oncu_gun") or {}).get("0", {})
        cikti[z] = {"ilk_gece": D["ilk_gece"], "son_gece": D["son_gece"], "yururlukte": z == izi,
                    "don_le_0": don, "ayaz_le_2": ayaz,
                    "oncu_gun": {o: {"don_le_0": dogrulama.olay_tablosu(v["don"]), "ayaz_le_2": dogrulama.olay_tablosu(v["ayaz"])}
                                 for o, v in sorted(D["oncu"].items())},
                    "aylar": {ay: {"don_le_0": dogrulama.olay_tablosu(v["don"]), "ayaz_le_2": dogrulama.olay_tablosu(v["ayaz"])}
                              for ay, v in sorted(D["aylar"].items())},
                    "yeterlilik": {"don_olayi": don["olay"], "gereken": EN_AZ_OLAY, "karar_verilebilir": don["olay"] >= EN_AZ_OLAY},
                    "beklentiden_sapma": (_sapma(don, b0.get("don_le_0")) + [x + " (ayaz)" for x in _sapma(ayaz, b0.get("ayaz_le_2"))])
                    if don["olay"] >= 10 else []}
    return {"aciklama": "Canlı (ileriye dönük) bağımsız test: kural ayar seçiminde kullanılmamış kışlarda sınanır. "
                        "Karar için en az %d don olayı gerekir; altında oranlar yalnız gösterge niteliğindedir." % EN_AZ_OLAY,
            "kural_izi": izi, "beklenti": bek, "donemler": cikti,
            # Süreç görünür olsun: dönem yokken de kaç gece sınandığı ve 30 don olayına ne kadar kaldığı yazılır.
            "ilerleme": {"sinanan_gece": len(secili), "don_olayi": sum(1 for k in secili.values() if k["olcum_c"] <= 0.0),
                         "ayaz_olayi": sum(1 for k in secili.values() if k["olcum_c"] <= 2.0), "gereken_don_olayi": EN_AZ_OLAY,
                         "bekleyen_gece": len({k["gece"] for k in kayitlar if k.get("kaynak") == "ens" and k.get("pencere_oncesi")
                                               and k.get("olcum_c") is None and k["istasyon"] in kullan}),
                         "kural": "yalnız gece penceresinden önce alınmış ENS tahmini ile o gecenin ölçümü eşleşir"}}
