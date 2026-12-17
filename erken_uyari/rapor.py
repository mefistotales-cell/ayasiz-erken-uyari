"""Çalışma raporu: her veri toplama çalışmasında kaynak sağlığı, veri yaşı, ölçüm sayısı, hata ve doğruluk.

Yalnız veri klasöründeki dosyaları okur (ağ yok). Çıktı:
- dogrulama/calisma_raporu.json ve .md: son çalışmanın raporu (üzerine yazılır);
- dogrulama/rapor_gecmis.jsonl: her çalışmanın kısa özeti (eklenir, silinmez).

Doğruluk yalnız kalite standardından (A/B) geçen istasyonlarla ve gece penceresi başlamadan alınmış tahminlerle
hesaplanır. Kaynaklar (ECMWF ENS, ECMWF AIFS, NOAA GEFS, MET Norway) ayrı ayrı, aynı gecelerde karşılaştırılır.
Eşleşen gece yoksa rakam yazılmaz, "henüz eşleşme yok" yazılır.

Kullanım: python3 -m erken_uyari.rapor --cikti <veri klasörü>
"""
import argparse
import json
import os
from datetime import datetime, timedelta, timezone

from . import kalite
from .ortak import TR, yaz_json

KAYNAK_AD = {"ens": "ECMWF ENS", "aifs": "ECMWF AIFS", "gefs": "NOAA GEFS", "met": "MET Norway"}
OLCUM_DOSYA = {"METAR": "gozlem/metar_gece.json", "SYNOP": "gozlem/synop_gece.json"}


def _oku(cikti, yol):
    yol = os.path.join(cikti, yol)
    if not os.path.exists(yol):
        return None
    with open(yol, encoding="utf-8") as f:
        return json.load(f) if yol.endswith(".json") else [json.loads(s) for s in f if s.strip()]


def _tahmin(k):
    return k.get("tahmin_c") if k["kaynak"] == "met" else k.get("p50_c")


def dogruluk(kayitlar, kullan):
    """Kaynak başına tahmin − ölçüm (°C): n, ortalama sapma, ortalama mutlak hata; ayrıca ortak gecelerde."""
    gecerli = [k for k in kayitlar if k.get("olcum_c") is not None and k.get("pencere_oncesi")
               and k["istasyon"] in kullan and _tahmin(k) is not None]
    # İstasyon × gece × kaynak için gece başlamadan alınmış en yeni tahmin
    son = {}
    for k in gecerli:
        a = (k["istasyon"], k["gece"], k["kaynak"])
        if a not in son or k["kosu"] > son[a]["kosu"]:
            son[a] = k

    def olc(liste):
        f = [_tahmin(k) - k["olcum_c"] for k in liste]
        return {"n": len(f), "sapma_c": round(sum(f) / len(f), 2), "omh_c": round(sum(abs(x) for x in f) / len(f), 2)} if f else {"n": 0}

    kaynaklar = sorted({a[2] for a in son})
    tum = {KAYNAK_AD.get(z, z): olc([k for a, k in son.items() if a[2] == z]) for z in kaynaklar}
    ortak = set.intersection(*[{a[:2] for a in son if a[2] == z} for z in kaynaklar]) if kaynaklar else set()
    ort = {KAYNAK_AD.get(z, z): olc([son[(i, g, z)] for i, g in ortak]) for z in kaynaklar}
    return {"tum_eslesmeler": tum, "ortak_geceler": {"istasyon_gece": len(ortak), "kaynaklar": ort},
            "eslesen_kayit": len(son), "gece_sayisi": len({a[1] for a in son})}


def olcum_ozeti(cikti, simdi):
    """Kaynak türü başına istasyon sayısı, son 7 gecede sayılan gece ve en yeni gecenin yaşı."""
    sonuc = {}
    sinir = (simdi.astimezone(TR) - timedelta(days=7)).date().isoformat()
    for tur, yol in OLCUM_DOSYA.items():
        d = (_oku(cikti, yol) or {}).get("istasyonlar") or {}
        son = max((g for v in d.values() for g in v), default=None)
        sonuc[tur] = {"istasyon": len(d), "son_7_gece_olcum": sum(1 for v in d.values() for g in v if g >= sinir),
                      "en_yeni_gece": son}
    t = _oku(cikti, "gozlem/ttb_gece.json") or {}
    sur = t.get("sureklilik") or {}
    # `sayilir` yalnız sureklilik.<id>.geceler içinde; üst düzey `geceler` yalnız gece en düşüklerini tutar.
    sonuc["TTB"] = {"istasyon": len(t.get("istasyonlar") or {}),
                    "son_7_gece_olcum": sum(1 for s in sur.values() for g, x in (s.get("geceler") or {}).items()
                                            if g >= sinir and x.get("sayilir")),
                    "istasyonlar": {i: {"ad": s.get("ad"), "son_olcum": s.get("son_olcum"),
                                        "veri_yasi_saat": round(s.get("son_olcum_yas_dk", 0) / 60, 1),
                                        "son_24s_saat": s.get("son_24s_saat"), "kesinti_sayisi": s.get("kesinti_sayisi"),
                                        "teshis": ((t.get("cihaz") or {}).get(i) or {}).get("teshis")}
                                    for i, s in sorted(sur.items())}}
    return sonuc


def uret(cikti, simdi=None):
    simdi = simdi or datetime.now(timezone.utc)
    saglik = (_oku(cikti, "dogrulama/saglik.json") or {}).get("kaynaklar") or {}
    siniflar = (_oku(cikti, "dogrulama/istasyon_kalite.json") or {}).get("istasyonlar") or {}
    kullan = {i for i, v in siniflar.items() if v.get("sinif") in kalite.KULLANILIR}
    komsu = set(((_oku(cikti, "dogrulama/ozet.json") or {}).get("istasyon_kalitesi") or {}).get("komsu_il") or [])
    kayitlar = _oku(cikti, "dogrulama/kayit.jsonl") or []
    uzun = _oku(cikti, "dogrulama/uzun_test.json") or {}
    ogr = _oku(cikti, "dogrulama/bilgi.json") or {}
    r = {"uretildi": simdi.strftime("%Y-%m-%dT%H:%MZ"),
         "kaynak_sagligi": {z: {"durum": v.get("durum"), "veri_yasi_saat": v.get("yas_saat"), "son_hata": v.get("son_hata"),
                                "hata_7g": v.get("hata_7g"), "calisma_7g": v.get("calisma_7g")} for z, v in sorted(saglik.items())},
         "hata_toplam_7g": sum(v.get("hata_7g") or 0 for v in saglik.values()),
         "olcum": olcum_ozeti(cikti, simdi),
         "kalite": {"kullanilan": sorted(kullan - komsu), "disarida": {i: v.get("sinif") for i, v in sorted(siniflar.items())
                                                                     if i not in kullan}, "komsu_il": sorted(komsu)},
         "kayit": {"toplam": len(kayitlar), "olcumlu": sum(1 for k in kayitlar if k.get("olcum_c") is not None),
                   "pencere_oncesi_olcumlu": sum(1 for k in kayitlar if k.get("olcum_c") is not None and k.get("pencere_oncesi"))},
         "dogruluk": dogruluk(kayitlar, kullan - komsu),
         "dogruluk_komsu_il": dogruluk(kayitlar, kullan & komsu),
         "canli_test": uzun.get("ilerleme"),
         "ogrenme": ogr.get("sayilar")}
    yaz_json(os.path.join(cikti, "dogrulama", "calisma_raporu.json"), r)
    with open(os.path.join(cikti, "dogrulama", "calisma_raporu.md"), "w", encoding="utf-8") as f:
        f.write(metin(r))
    ozet = {"uretildi": r["uretildi"], "sorunlu_kaynak": sorted(z for z, v in r["kaynak_sagligi"].items() if v["durum"] != "tamam"),
            "hata_7g": r["hata_toplam_7g"], "eslesen_kayit": r["dogruluk"]["eslesen_kayit"],
            "omh_c": {z: v.get("omh_c") for z, v in r["dogruluk"]["tum_eslesmeler"].items()},
            "ttb_olcum_gelmeyen": sorted(i for i, v in r["olcum"]["TTB"]["istasyonlar"].items() if v.get("teshis") not in (None, "tamam"))}
    with open(os.path.join(cikti, "dogrulama", "rapor_gecmis.jsonl"), "a", encoding="utf-8") as f:
        f.write(json.dumps(ozet, ensure_ascii=False, sort_keys=True) + "\n")
    return r


def metin(r):
    s = ["# Ayaz çalışma raporu", "", "Üretildi: %s" % r["uretildi"], "", "## Kaynak sağlığı", "",
         "| Kaynak | Durum | Veri yaşı (sa) | 7 günde çalışma / hata |", "|---|---|---|---|"]
    for z, v in r["kaynak_sagligi"].items():
        s.append("| %s | %s | %s | %s / %s |" % (z, v["durum"], v["veri_yasi_saat"], v["calisma_7g"], v["hata_7g"]))
    s += ["", "## Ölçüm", ""]
    for tur in ("METAR", "SYNOP", "TTB"):
        v = r["olcum"][tur]
        s.append("- %s: %d istasyon, son 7 gecede %d sayılan gece ölçümü" % (tur, v["istasyon"], v["son_7_gece_olcum"]))
    s += ["", "| TTB istasyonu | Son ölçüm | Veri yaşı (sa) | Son 24 saatte saat | Teşhis |", "|---|---|---|---|---|"]
    for v in r["olcum"]["TTB"]["istasyonlar"].values():
        s.append("| %s | %s | %s | %s | %s |" % (v["ad"], v["son_olcum"], v["veri_yasi_saat"], v["son_24s_saat"], v["teshis"] or "–"))
    d = r["dogruluk"]
    s += ["", "## Doğruluk (tahmin − ölçüm, °C)", "",
          "Kalite standardından geçen istasyonlar: %s. Eşleşen istasyon × gece × kaynak: %d." % (", ".join(r["kalite"]["kullanilan"]) or "yok", d["eslesen_kayit"])]
    if not d["eslesen_kayit"]:
        s.append("Henüz eşleşme yok: gece başlamadan alınmış tahmini olan ve ölçümü tamamlanmış gece bulunmuyor.")
    else:
        s += ["", "| Kaynak | Tüm eşleşmeler (n, sapma, OMH) | Ortak geceler (n, sapma, OMH) |", "|---|---|---|"]
        for z, v in d["tum_eslesmeler"].items():
            o = d["ortak_geceler"]["kaynaklar"].get(z, {"n": 0})
            s.append("| %s | %d, %s, %s | %d, %s, %s |" % (z, v["n"], v.get("sapma_c", "–"), v.get("omh_c", "–"),
                                                        o["n"], o.get("sapma_c", "–"), o.get("omh_c", "–")))
    c = r.get("canli_test") or {}
    s += ["", "## Canlı test ve öğrenme", "",
          "- Sınanan gece: %s; don olayı: %s / gereken %s" % (c.get("sinanan_gece"), c.get("don_olayi"), c.get("gereken_don_olayi")),
          "- Öğrenme bulguları: %s (yalnız doğrulanan bulgu bültene uygulanır)" % r.get("ogrenme"), ""]
    return "\n".join(s)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--cikti", required=True)
    a = p.parse_args(argv)
    print(metin(uret(a.cikti)))


if __name__ == "__main__":
    main()
