"""Ayaz'ın bilgi bankası: kendi verisinden bulgu üretir, bulguyu YENİ ve BAĞIMSIZ veriyle sınar, tutmayanı siler.

Bir bulgu, keşfedildiği verinin bittiği geceden (kesim) SONRA gelen ölçümlerle sınanır; keşif verisi sınamaya girmez.
  aday        kesimden sonra henüz yeterli gece yok (< EN_AZ_SINAMA)
  dogrulandi  yeni veride etki aynı yönde ve %95 güven aralığı sıfırı dışlıyor
  curudu      yeni veride etki ters yönde anlamlı, ya da EN_AZ_CURUME gece sonra hâlâ anlamsız → bilgi bankasından
              silinir (yalnız sayacı ve git geçmişi kalır)
Bilgi bankası yalnız bulgu tutar, ham veri tutmaz. Dosya: dogrulama/bilgi.json.

Uygulama (kullanıcı kararı, 16 Aralık 2026: "uygulansın"): `dogrulandi` olan bulgu bültene kendiliğinden uygulanır
(`kural()`): doğrulanmış düzeltme adayı sapma kuralını değiştirir (birden çoksa bağımsız veride en çok kazandıran);
doğrulanmış istasyon sapması, kayan sapma için yeterli ölçüm yokken (sezon başı) yedek olarak kullanılır. Bulgu
`aday`a düşer ya da çürürse uygulama kendiliğinden kalkar. Uygulanan bulgular kural izine girer: kural değişince uzun
test yeni döneme geçer, eski ve yeni kuralın sonuçları karışmaz.

Bulgu türleri:
  istasyon_sapmasi   "<istasyon> gece en düşüğü ENS ortancasından X °C farklı" (keşif: iki kışlık mikroklima)
  duzeltme_adayi     "<aday> düzeltmesi soğuk gecelerde yayındaki kuraldan iyi" (keşif: sürekli öğrenme, gölge)
"""
import json
import math
import os

from . import ogrenme
from .ortak import KOK

EN_AZ_SINAMA = 30
EN_AZ_CURUME = 90


def _ga(d):
    n = len(d)
    if n < 2:
        return None, None
    m = sum(d) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in d) / (n - 1))
    y = 1.96 * sd / math.sqrt(n)
    return round(m, 3), [round(m - y, 3), round(m + y, 3)]


def _durum(etki, d):
    """Keşifteki etkinin yönü (etki) ile yeni veri d'yi karşılaştırır."""
    n = len(d)
    m, ga = _ga(d)
    if n < EN_AZ_SINAMA or ga is None:
        return "aday", n, m, ga
    isaret = 1 if etki > 0 else -1
    if (ga[0] > 0 and isaret > 0) or (ga[1] < 0 and isaret < 0):
        return "dogrulandi", n, m, ga
    if (ga[1] < 0 and isaret > 0) or (ga[0] > 0 and isaret < 0) or n >= EN_AZ_CURUME:
        return "curudu", n, m, ga
    return "aday", n, m, ga


ADAY_AD = {"pencere_30": "son 30 gecenin farkıyla düzeltme", "soguk_ayri": "soğuk ve ılık geceleri ayrı düzeltme"}


def _c(x):
    return ("%.2f" % abs(x)).replace(".", ",")


def kesifler(mikroklima_geriye, ogrenme_sonuc):
    """Keşif verisinden anlamlı bulgular (güven aralığı sıfırı dışlayanlar)."""
    b = []
    son = (mikroklima_geriye.get("donem") or {}).get("son_gece")
    for i, v in (mikroklima_geriye.get("istasyonlar") or {}).items():
        t = v.get("tum_geceler") or {}
        ga = t.get("ga95_c")
        if ga and (ga[0] > 0 or ga[1] < 0):
            b.append({"id": "istasyon_sapmasi:" + i, "tur": "istasyon_sapmasi", "istasyon": i, "kesim": son,
                      "ifade": "%s: gece en düşük sıcaklık, ECMWF modelinin tahmininden ortalama %s °C daha %s ölçülüyor."
                               % (v.get("ad", i), _c(t["ortalama_c"]), "soğuk" if t["ortalama_c"] < 0 else "sıcak"),
                      "kesif": {"n": t["n"], "etki_c": t["ortalama_c"], "ga95": ga}})
    for a, v in (ogrenme_sonuc.get("adaylar") or {}).items():
        if v.get("soguk_karar") == "yararli_aday":
            b.append({"id": "duzeltme_adayi:" + a, "tur": "duzeltme_adayi", "aday": a, "kesim": ogrenme_sonuc.get("son_gece"),
                      "ifade": "Yöntem: %s. Soğuk gecelerde (2 °C ve altı) şu anki yöntemden ortalama %s °C daha az yanılıyor."
                               % (ADAY_AD.get(a, a), _c(v["soguk_mevcuda_gore_fark_c"])),
                      "kesif": {"n": v["soguk_geceler"]["n"], "etki_c": v["soguk_mevcuda_gore_fark_c"], "ga95": v["soguk_ga95"]}})
    return b


def sinama_verisi(bulgu, cift, hata, soguk):
    """Kesimden sonraki gecelerden bulgunun sınama dizisi."""
    k = bulgu.get("kesim") or "0000"
    if bulgu["tur"] == "istasyon_sapmasi":
        return [o - p for (i, g, p, o) in cift if i == bulgu["istasyon"] and g > k]
    if bulgu["tur"] == "duzeltme_adayi":
        a = bulgu["aday"]
        return [abs(x) - abs(y) for (i, g, p, o), x, y, s in zip(cift, hata[a], hata["mevcut"], soguk) if s and g > k]
    return []


def guncelle(eski, yeni_kesifler, cift, simdi):
    hata, soguk = ogrenme.degerlendir(cift)
    bulgular = {b["id"]: b for b in (eski.get("bulgular") or [])}
    for b in yeni_kesifler:  # yeni keşif eklenir; var olanın kesimi ve keşif sayıları değişmez (sınama verisi sızmasın)
        if b["id"] in bulgular:
            bulgular[b["id"]]["ifade"] = b["ifade"]  # yalnız metin; kesim ve keşif sayıları korunur
        else:
            bulgular[b["id"]] = dict(b, ilk_goruldu=simdi)
    elenen = list(eski.get("elenen") or [])
    kalan = []
    for b in bulgular.values():
        d = sinama_verisi(b, cift, hata, soguk)
        durum, n, m, ga = _durum(b["kesif"]["etki_c"], d)
        b.update(durum=durum, sinama={"n": n, "etki_c": m, "ga95": ga}, son_sinama=simdi)
        if durum == "curudu":
            elenen.append({"id": b["id"], "silindi": simdi, "sinama": b["sinama"]})
        else:
            kalan.append(b)
    return {
        "aciklama": "Ayaz'ın kendi verisinden ürettiği ve yeni, bağımsız veriyle sınadığı bulgular. Tutmayan silinir. "
                    "Yayındaki tahmine kendiliğinden uygulanmaz.",
        "guncellendi": simdi,
        "sayilar": {"dogrulandi": sum(b["durum"] == "dogrulandi" for b in kalan),
                    "aday": sum(b["durum"] == "aday" for b in kalan), "silinen_toplam": len(elenen)},
        "bulgular": sorted(kalan, key=lambda b: b["id"]),
        "elenen": elenen[-50:],
    }


def yaz(cikti, canli_gecerli, ogrenme_sonuc, simdi_s):
    from .ortak import yaz_json
    ym = os.path.join(KOK, "veri", "dogrulama", "mikroklima.json")
    mk = json.load(open(ym, encoding="utf-8")) if os.path.exists(ym) else {}
    yol = os.path.join(cikti, "dogrulama", "bilgi.json")
    eski = json.load(open(yol, encoding="utf-8")) if os.path.exists(yol) else {}
    cift = ogrenme.ciftler(canli_gecerli, ogrenme.geriye_kayitlar())
    o = guncelle(eski, kesifler(mk, ogrenme_sonuc), cift, simdi_s)
    yaz_json(yol, o)
    return o


def kural(bilgi_json):
    """Doğrulanmış bulgulardan bültenin uygulayacağı kural: {"sapma_kurali", "sapma_bulgusu", "sabit_sapma", "bulgular"}."""
    dog = [b for b in (bilgi_json or {}).get("bulgular", []) if b.get("durum") == "dogrulandi"]
    k = {"sapma_kurali": "mevcut", "sapma_bulgusu": None, "sabit_sapma": {}, "bulgular": []}
    aday = [b for b in dog if b["tur"] == "duzeltme_adayi" and b.get("aday") in ("pencere_30", "soguk_ayri")]
    if aday:
        en = min(aday, key=lambda b: b["sinama"]["etki_c"])  # en negatif: en çok hata azaltan
        k.update(sapma_kurali=en["aday"], sapma_bulgusu=en["id"])
        k["bulgular"].append(en["id"])
    for b in dog:
        if b["tur"] == "istasyon_sapmasi":
            # bulgu etkisi ölçüm − ortanca; kalibrasyon sapması ortanca − ölçüm (bağımsız sınama verisinden)
            k["sabit_sapma"][b["istasyon"]] = round(-b["sinama"]["etki_c"], 2)
            k["bulgular"].append(b["id"])
    k["bulgular"].sort()
    return k


def kural_oku(dizin):
    y = os.path.join(dizin, "dogrulama", "bilgi.json") if dizin else None
    if not y or not os.path.exists(y):
        return kural(None)
    return kural(json.load(open(y, encoding="utf-8")))
