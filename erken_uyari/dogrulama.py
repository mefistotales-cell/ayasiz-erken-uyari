"""Tahmin-gerçekleşme ölçümü ve geriye dönük test: ECMWF ENS gece en düşüğü ile METAR ölçümü karşılaştırılır.

Her gece ve istasyon için iki tahmin süresi (öncü süre) sınanır:
- 0 gün: gecenin günü 00 UTC koşusu (yayımı ~08 UTC; gece 18:00'de başlar),
- 2 gün: iki gün önceki 00 UTC koşusu.

Sapma düzeltmesi dürüst sınanır: bir gecenin düzeltmesi yalnız o geceden ÖNCEKİ geceların (aynı istasyon, aynı öncü süre)
hatalarından hesaplanır; gelecekteki bilgi kullanılmaz. Ölçütler:
- sapma (tahmin − ölçüm ortalaması), ortalama mutlak hata (OMH), karekök ortalama hata,
- kapsama: ölçümün %10–%90 aralığına düşme oranı (iyi kalibre edilmiş tahminde ~%80),
- olay ölçütleri (ölçüm ≤ eşik): yakalama oranı (POD), yanlış alarm oranı (FAR), Brier puanı (0 en iyi).
Uyarı kararı: olasılık ≥ %50.
"""
import json
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone

from . import ens, gozlem
from .ortak import KOK, ayar, yaz_json

ONBELLEK = os.path.join(KOK, ".onbellek", "ens")
ESIKLER = (("le_2", 2.0), ("le_0", 0.0))


def _gunler(bas, son):
    g = bas
    while g <= son:
        yield g
        g += timedelta(days=1)


def istasyon_degerleri(kosu, adim, istasyonlar):
    """Önbellekli: {uye: [istasyon değerleri]} (bir koşu-adım için)."""
    yol = os.path.join(ONBELLEK, "%s_%03d.json" % (kosu.strftime("%Y%m%d%H"), adim))
    if os.path.exists(yol):
        with open(yol) as f:
            return {int(k): v for k, v in json.load(f).items()}
    veri = ens.adim_getir(kosu, adim, istasyonlar, [None])
    os.makedirs(ONBELLEK, exist_ok=True)
    with open(yol + ".tmp", "w") as f:
        json.dump(veri, f)
    os.replace(yol + ".tmp", yol)
    return veri


def gece_tahmini(kosu, gece, istasyonlar, pencere):
    """İstasyon başına üye gece en düşükleri: [[uye...] istasyon başına]."""
    uye_min = {}
    for adim in ens.gece_dilimleri(kosu, gece, pencere):
        for uye, d in istasyon_degerleri(kosu, adim, istasyonlar).items():
            uye_min[uye] = d if uye not in uye_min else [min(a, b) for a, b in zip(uye_min[uye], d)]
    return [[uye_min[u][k] for u in sorted(uye_min)] for k in range(len(istasyonlar))]


def kayitlar_uret(donemler, oncu_gunler=(0, 2), is_parcacigi=3, gunluk=print):
    """Geriye dönük kayıtlar: her istasyon × gece × öncü süre için üye değerleri ve ölçüm."""
    e, m = ayar("esikler.json"), ayar("metar.json")
    pencere = e["gece_penceresi"]
    ist = m["istasyonlar"]
    icaolar = [s["icao"] for s in ist]
    gozlemler = {}
    for bas, son in donemler:
        r = gozlem.iem_getir(icaolar, bas, son + timedelta(days=2))
        for icao, g in gozlem.gece_enkucukleri(r, pencere, m["en_az_gozlem"]).items():
            gozlemler.setdefault(icao, {}).update(g)
        gunluk("METAR %s–%s: %d rapor" % (bas, son, len(r)))
    isler = [(g, o) for bas, son in donemler for g in _gunler(bas, son) for o in oncu_gunler]

    def is_yap(go):
        g, o = go
        kosu = datetime(g.year, g.month, g.day, tzinfo=timezone.utc) - timedelta(days=o)
        try:
            return g, o, kosu, gece_tahmini(kosu, g, ist, pencere)
        except Exception as hata:  # eksik arşiv günü: atlanır ve raporlanır
            return g, o, kosu, hata

    kayitlar, atlanan = [], []
    with ThreadPoolExecutor(is_parcacigi) as h:
        for i, (g, o, kosu, sonuc) in enumerate(h.map(is_yap, isler), 1):
            if isinstance(sonuc, Exception):
                atlanan.append({"gece": g.isoformat(), "oncu_gun": o, "hata": str(sonuc)[:200]})
                continue
            for s, uyeler in zip(ist, sonuc):
                gz = gozlemler.get(s["icao"], {}).get(g.isoformat())
                kayitlar.append({"istasyon": s["icao"], "gece": g.isoformat(), "oncu_gun": o,
                                 "kosu": kosu.strftime("%Y-%m-%dT%HZ"), "uyeler": [round(u, 1) for u in uyeler],
                                 "olcum_c": gz["en_dusuk_c"] if gz else None})
            if i % 20 == 0:
                gunluk("ENS %d/%d iş" % (i, len(isler)))
    return kayitlar, atlanan


def _olcutler(satirlar):
    """satirlar: [(uyeler, olcum)] -> ölçütler."""
    from .ens import yuzdelik
    n = len(satirlar)
    if not n:
        return {"n": 0}
    hatalar, kapsanan = [], 0
    olay = {k: {"olay": 0, "yakalanan": 0, "kacan": 0, "yanlis_alarm": 0, "brier": 0.0} for k, _ in ESIKLER}
    for uyeler, olc in satirlar:
        s = sorted(uyeler)
        p10, p50, p90 = (yuzdelik(s, p) for p in (10, 50, 90))
        hatalar.append(p50 - olc)
        kapsanan += p10 <= olc <= p90
        for k, esik in ESIKLER:
            p = sum(1 for u in s if u <= esik) / len(s)
            gercek = olc <= esik
            o = olay[k]
            o["olay"] += gercek
            o["yakalanan"] += gercek and p >= 0.5
            o["kacan"] += gercek and p < 0.5
            o["yanlis_alarm"] += (not gercek) and p >= 0.5
            o["brier"] += (p - gercek) ** 2
    for o in olay.values():
        o["brier"] = round(o["brier"] / n, 3)
        uyari = o["yakalanan"] + o["yanlis_alarm"]
        o["yakalama_orani"] = round(o["yakalanan"] / o["olay"], 2) if o["olay"] else None
        o["yanlis_alarm_orani"] = round(o["yanlis_alarm"] / uyari, 2) if uyari else None
    return {"n": n, "sapma_c": round(sum(hatalar) / n, 2), "omh_c": round(sum(abs(h) for h in hatalar) / n, 2),
            "kok_c": round((sum(h * h for h in hatalar) / n) ** 0.5, 2), "kapsama_yuzde": round(100.0 * kapsanan / n),
            "olaylar": olay}


def _wilson(k, n, z=1.96):
    """Oran için %95 Wilson güven aralığı (küçük örnekte normal yaklaşımdan güvenilir)."""
    if not n:
        return None
    p = k / n
    m = z * z / n
    orta = (p + m / 2) / (1 + m)
    yari = z * ((p * (1 - p) + m / 4) / n) ** 0.5 / (1 + m)
    return [round(max(0.0, orta - yari), 2), round(min(1.0, orta + yari), 2)]


def olay_tablosu(ciftler):
    """ciftler: [(uyari_verildi, olay_gerceklesti)] -> karşılıklı tablo ve oranlar (%95 güven aralığıyla).

    yakalama_orani (POD) = yakalanan / olay; kacirma_orani = kacan / olay = 1 − POD;
    yanlis_alarm_orani (FAR, false alarm ratio) = yanlış alarm / verilen uyarı;
    bos_gece_alarm_orani (POFD) = yanlış alarm / olaysız gece."""
    y = sum(1 for u, g in ciftler if u and g)
    k = sum(1 for u, g in ciftler if not u and g)
    ya = sum(1 for u, g in ciftler if u and not g)
    d = sum(1 for u, g in ciftler if not u and not g)
    oran = lambda a, b: round(a / b, 2) if b else None
    return {"n": len(ciftler), "olay": y + k, "uyari": y + ya, "yakalanan": y, "kacan": k, "yanlis_alarm": ya, "dogru_sessiz": d,
            "yakalama_orani": oran(y, y + k), "yakalama_ga95": _wilson(y, y + k),
            "kacirma_orani": oran(k, y + k), "kacirma_ga95": _wilson(k, y + k),
            "yanlis_alarm_orani": oran(ya, y + ya), "yanlis_alarm_ga95": _wilson(ya, y + ya),
            "bos_gece_alarm_orani": oran(ya, ya + d)}


def duzeltme_uygula(kayitlar, pencere_gece=14, en_az_gece=5):
    """Her kayda, aynı istasyon ve öncü sürede yalnız ÖNCEKİ gecelerin p50 hatalarından kayan ortalama sapma ekler."""
    from .ens import yuzdelik
    gecmis = {}
    for k in sorted(kayitlar, key=lambda x: x["gece"]):
        anahtar = (k["istasyon"], k["oncu_gun"])
        onceki = [h for g, h in gecmis.get(anahtar, []) if g < k["gece"]][-pencere_gece:]
        k["duzeltme_c"] = round(sum(onceki) / len(onceki), 2) if len(onceki) >= en_az_gece else None
        if k["olcum_c"] is not None:
            gecmis.setdefault(anahtar, []).append((k["gece"], yuzdelik(sorted(k["uyeler"]), 50) - k["olcum_c"]))
    return kayitlar


def ozetle(kayitlar):
    """{istasyon: {oncu_gun: {"ham": ölçütler, "duzeltilmis": ölçütler}}} ve 'tumu'."""
    gruplar = {}
    for k in kayitlar:
        if k["olcum_c"] is None:
            continue
        for ist in (k["istasyon"], "tumu"):
            g = gruplar.setdefault(ist, {}).setdefault(str(k["oncu_gun"]), {"ham": [], "duzeltilmis": []})
            g["ham"].append((k["uyeler"], k["olcum_c"]))
            d = k.get("duzeltme_c") or 0.0
            g["duzeltilmis"].append(([u - d for u in k["uyeler"]], k["olcum_c"]))
    return {ist: {o: {t: _olcutler(v) for t, v in g.items()} for o, g in og.items()} for ist, og in gruplar.items()}


def main():
    import argparse
    p = argparse.ArgumentParser(description="Ayaz geriye dönük don testi (ECMWF ENS × METAR)")
    p.add_argument("--donem", action="append", help="BAŞ:SON (YYYY-AA-GG:YYYY-AA-GG), birden çok verilebilir")
    p.add_argument("--cikti", default=os.path.join(KOK, "veri", "dogrulama"))
    a = p.parse_args()
    donemler = [tuple(date.fromisoformat(x) for x in d.split(":")) for d in (a.donem or ["2024-12-01:2025-03-31", "2025-12-01:2026-03-31"])]
    kayitlar, atlanan = kayitlar_uret(donemler)
    duzeltme_uygula(kayitlar)
    ozet = ozetle(kayitlar)
    m = ayar("metar.json")
    yaz_json(os.path.join(a.cikti, "geriye_test_ozet.json"), {
        "uretildi": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        "donemler": [[b.isoformat(), s.isoformat()] for b, s in donemler],
        "kaynaklar": {"tahmin": "ECMWF IFS ENS açık veri (CC BY 4.0), mn2t3, 50 üye",
                      "olcum": "METAR, Iowa Environmental Mesonet arşivi"},
        "duzeltme": {"pencere_gece": m["pencere_gece"], "en_az_gece": m["en_az_gece"]},
        "atlanan": atlanan, "ozet": ozet})
    with open(os.path.join(a.cikti, "geriye_test_kayitlar.jsonl"), "w", encoding="utf-8") as f:
        for k in kayitlar:
            f.write(json.dumps(k, ensure_ascii=False) + "\n")
    print(json.dumps(ozet.get("tumu"), ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
