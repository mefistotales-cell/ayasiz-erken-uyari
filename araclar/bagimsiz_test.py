"""Don tahmininin bağımsız testi: yanlış alarm ve kaçırılan don oranları, %95 güven aralığıyla.

Yöntem (iki katlı, zamana göre ayrık çapraz doğrulama):
- Veriler: veri/dogrulama/geriye_test_kayitlar.jsonl (ECMWF ENS 50 üye × METAR ölçümü; 4 istasyon, 2024-25 ve 2025-26 kışları,
  öncü süre 0 ve 2 gün). İstasyon sapma düzeltmesi yalnız o geceden ÖNCEKİ gecelerden hesaplanır (geleceğe bakılmaz).
- Kat 1: yayılım ayarları (genişletme, sigma) 2024-25'te Brier puanıyla seçilir, 2025-26'da sınanır.
  Kat 2: tersi. Sınanan kış ayar seçiminde hiç kullanılmaz.
- Uyarı eşiği %30 sabittir (kullanıcı kararı, veriye bakılarak seçilmedi); böylece eşik de sınanan kıştan bağımsızdır.
- Ayrıca yürürlükteki ayarlar (config/kalibrasyon.json, 2024-25'te seçildi) yalnız 2025-26'da raporlanır: yayımlanan
  oranların resmî bağımsız sonucu budur.
Uyarı kuralı bültendekiyle aynıdır: P(≤0 °C) ≥ %30 → yüksek (don), değilse P(≤2 °C) ≥ %30 → orta (ayaz).

Çalıştır (depo kökünden): python3 -E -s -B araclar/bagimsiz_test.py   → veri/dogrulama/bagimsiz_test.json
"""
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from erken_uyari import kalibrasyon  # noqa: E402
from erken_uyari.dogrulama import duzeltme_uygula, olay_tablosu  # noqa: E402
from erken_uyari.ortak import KOK, ayar  # noqa: E402

KIS = {"2024-25": ("2024-07-01", "2025-06-30"), "2025-26": ("2025-07-01", "2026-06-30")}
IZGARA_A = (0.5, 1.0, 1.5, 2.0, 2.5, 3.0, 3.5)
IZGARA_S = (0.6, 0.9, 1.2, 1.5, 1.8, 2.1, 2.4, 2.7, 3.0, 3.5)


def yukle():
    yol = os.path.join(KOK, "veri", "dogrulama", "geriye_test_kayitlar.jsonl")
    k = [json.loads(s) for s in open(yol, encoding="utf-8")]
    k = duzeltme_uygula(k)
    return [x for x in k if x["olcum_c"] is not None]


def kis(k, ad):
    b, s = KIS[ad]
    return [x for x in k if b <= x["gece"] <= s]


def brier(kayitlar, a, s, duzeltmeli):
    t = 0.0
    for k in kayitlar:
        mer, sig = kalibrasyon.karisim(k["uyeler"], a, s, k["duzeltme_c"] if duzeltmeli else 0.0)
        o = k["olcum_c"]
        t += (kalibrasyon.olasilik(mer, sig, 0.0) - (o <= 0.0)) ** 2 + (kalibrasyon.olasilik(mer, sig, 2.0) - (o <= 2.0)) ** 2
    return t / (2 * len(kayitlar))


def ayar_sec(egitim, temel):
    """Eğitim kışında, düzeltmeli (sapması olan kayıtlar) ve düzeltmesiz (tüm kayıtlar) için en düşük Brier."""
    a = json.loads(json.dumps(temel))
    for tur, liste, duz in (("duzeltmeli", [k for k in egitim if k["duzeltme_c"] is not None], True),
                            ("duzeltmesiz", egitim, False)):
        en = min(((brier(liste, ga, gs, duz), ga, gs) for ga in IZGARA_A for gs in IZGARA_S))
        a[tur] = dict(a[tur], genisletme=en[1], sigma_c=en[2], egitim_brier=round(en[0], 4))
    return a


def sina(test, ayarlar):
    sonuc = {}
    for oncu in sorted({k["oncu_gun"] for k in test}):
        don, ayaz = [], []
        for k in test:
            if k["oncu_gun"] != oncu:
                continue
            d = kalibrasyon.degerlendir(k["uyeler"], k["duzeltme_c"], ayarlar)
            don.append((d["seviye"] == "yuksek", k["olcum_c"] <= 0.0))
            ayaz.append((d["seviye"] in ("yuksek", "orta"), k["olcum_c"] <= 2.0))
        sonuc[str(oncu)] = {"don_le_0": olay_tablosu(don), "ayaz_le_2": olay_tablosu(ayaz)}
    return sonuc


def main():
    k = yukle()
    yururluk = ayar("kalibrasyon.json")
    katlar = []
    for egitim_ad, test_ad in (("2024-25", "2025-26"), ("2025-26", "2024-25")):
        a = ayar_sec(kis(k, egitim_ad), yururluk)
        katlar.append({"egitim": egitim_ad, "test": test_ad,
                       "secilen": {t: {x: a[t][x] for x in ("genisletme", "sigma_c", "egitim_brier")} for t in ("duzeltmeli", "duzeltmesiz")},
                       "sonuc": sina(kis(k, test_ad), a)})
    cikti = {
        "uretildi": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        "yontem": __doc__.split("Çalıştır")[0].strip(),
        "uyari_olasiligi": yururluk["uyari_olasiligi"],
        "kayit_sayisi": {ad: len(kis(k, ad)) for ad in KIS},
        "istasyonlar": sorted({x["istasyon"] for x in k}),
        "yururlukteki_ayar_2025_26": sina(kis(k, "2025-26"), yururluk),
        "capraz_dogrulama": katlar,
        "sinirlar": ["Ölçüm 4 havaalanı METAR istasyonunda (Adana, İncirlik, Mersin bölgesi); köy ve bahçe ölçümü değildir. "
                     "Çukur ve bahçe noktalarında don daha sık ve şiddetli olabilir; bu noktalar için oranlar TTB istasyonlarının "
                     "canlı kaydı biriktikçe ayrıca raporlanacak.",
                     "Olay sayısı küçük olduğundan güven aralıkları geniştir; oranları aralıkla birlikte okuyun."]}
    yol = os.path.join(KOK, "veri", "dogrulama", "bagimsiz_test.json")
    with open(yol, "w", encoding="utf-8") as f:
        json.dump(cikti, f, ensure_ascii=False, indent=1)
        f.write("\n")

    def satir(ad, t):
        return ("%-22s olay %3d | yakalanan %3d kaçan %3d → kaçırma %%%s %s | uyarı %3d yanlış %3d → yanlış alarm %%%s %s" % (
            ad, t["olay"], t["yakalanan"], t["kacan"], _y(t["kacirma_orani"]), _ga(t["kacirma_ga95"]),
            t["uyari"], t["yanlis_alarm"], _y(t["yanlis_alarm_orani"]), _ga(t["yanlis_alarm_ga95"])))
    print("Yürürlükteki ayar (2024-25'te seçildi), 2025-26'da:")
    for o, r in cikti["yururlukteki_ayar_2025_26"].items():
        print("  öncü %s gün  %s" % (o, satir("don (≤0 °C)", r["don_le_0"])))
        print("  öncü %s gün  %s" % (o, satir("ayaz (≤2 °C)", r["ayaz_le_2"])))
    for kat in katlar:
        print("Kat: ayar %s → test %s, seçilen %s" % (kat["egitim"], kat["test"], kat["secilen"]))
        for o, r in kat["sonuc"].items():
            print("  öncü %s gün  %s" % (o, satir("don (≤0 °C)", r["don_le_0"])))
            print("  öncü %s gün  %s" % (o, satir("ayaz (≤2 °C)", r["ayaz_le_2"])))


def _y(x):
    return "–" if x is None else str(round(100 * x))


def _ga(g):
    return "" if not g else "(%%95: %d–%d)" % (round(100 * g[0]), round(100 * g[1]))


if __name__ == "__main__":
    main()
