"""Sürekli öğrenme (gölge mod): Ayaz her veri toplamada biriken tahmin-ölçüm çiftlerinden yeniden öğrenir.

Öğrenilenler yayındaki tahmin rakamını DEĞİŞTİRMEZ. Her aday düzeltme yalnız o geceden ÖNCE bilinen ölçümlerle
kurulur ve o gecede sınanır (ileriye dönük, sızıntısız değerlendirme); sonuç `dogrulama/ogrenme.json`a, günlük özet
`dogrulama/ogrenme_gecmisi.jsonl`e yazılır. "yararli_aday" doğrudan uygulanmaz: bilgi bankasına (erken_uyari.bilgi)
bulgu olarak girer, keşifte kullanılmamış yeni gecelerle doğrulanırsa bültene uygulanır.

Veri: iki kışlık geriye dönük ENS kaydı (veri/dogrulama/geriye_test_kayitlar.jsonl, öncü gün 0) + canlı kayıt
(dogrulama/kayit.jsonl). Adaylar (ENS ortancası, öncü gün 0):
  yok         düzeltme yok
  mevcut      yayındaki kural: son 14 ölçümlü gecenin ortalama sapması (en az 5 gece)
  pencere_30  aynı, son 30 gece (en az 10)
  soguk_ayri  soğuk (ortanca ≤ 4 °C) ve ılık geceler için ayrı sapma, son 30 gece (en az 5); yoksa `mevcut`
Karar: eşleşmiş gece < 60 → kanit_yetersiz; |hata| farkının (aday − mevcut) %95 aralığı tamamen sıfırın altında →
yararli_aday; tamamen üstünde → kotu; arada → fark_yok. Aynı karar ayrıca soğuk gecelerde (ölçüm ≤ 2 °C) verilir. Ayrıca kaynak (ENS, GEFS, AIFS, MET) × öncü gün hata tablosu.
"""
import json
import math
import os
from collections import defaultdict

from .ortak import KOK

SOGUK_C = 4.0
EN_AZ_KARAR = 60
ADAYLAR = ("yok", "mevcut", "pencere_30", "soguk_ayri")


def _orta(x):
    m = sorted(x)
    n = len(m)
    return m[n // 2] if n % 2 else (m[n // 2 - 1] + m[n // 2]) / 2


def _deger(r):
    if r.get("uyeler"):
        return _orta(r["uyeler"])
    return r.get("p50_c", r.get("tahmin_c"))


def _sapma(gecmis, pencere, en_az, kosul=None):
    s = [d for (p, d) in gecmis if kosul is None or kosul(p)][-pencere:]
    return sum(s) / len(s) if len(s) >= en_az else None


def ciftler(canli, geriye):
    """(istasyon, gece) başına tek ENS öncü gün 0 çifti: [(istasyon, gece, ortanca, ölçüm)] gece sırasıyla."""
    c = {}
    for r in list(geriye) + list(canli):
        if r.get("olcum_c") is None or r.get("oncu_gun") != 0:
            continue
        if r.get("kaynak", "ens") != "ens" or not r.get("uyeler"):
            continue
        c[(r["istasyon"], r["gece"])] = (_orta(r["uyeler"]), r["olcum_c"])
    return sorted(((i, g, p, o) for (i, g), (p, o) in c.items()), key=lambda x: (x[1], x[0]))


def degerlendir(cift):
    """İleriye dönük: her gece yalnız önceki gecelerin ölçümüyle düzeltilir. Aday başına hata listesi."""
    gecmis = defaultdict(list)  # istasyon -> [(ortanca, ortanca-ölçüm)]
    hata = {a: [] for a in ADAYLAR}
    soguk = []
    for i, g, p, o in cift:
        G = gecmis[i]
        mevcut = _sapma(G, 14, 5)
        uzun = _sapma(G, 30, 10)
        sg = p <= SOGUK_C
        ayri = _sapma(G, 30, 5, (lambda x: x <= SOGUK_C) if sg else (lambda x: x > SOGUK_C))
        tahmin = {"yok": p, "mevcut": p - (mevcut or 0), "pencere_30": p - (uzun or 0),
                  "soguk_ayri": p - (ayri if ayri is not None else (mevcut or 0))}
        for a in ADAYLAR:
            hata[a].append(tahmin[a] - o)
        soguk.append(o <= 2.0)
        G.append((p, p - o))
    return hata, soguk


def _ozet(e):
    n = len(e)
    if not n:
        return {"n": 0}
    return {"n": n, "ort_mutlak_hata_c": round(sum(abs(x) for x in e) / n, 3), "sapma_c": round(sum(e) / n, 3)}


def _fark(a, b):
    d = [abs(x) - abs(y) for x, y in zip(a, b)]
    n = len(d)
    if n < 2:
        return None, None, n
    m = sum(d) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in d) / (n - 1))
    yari = 1.96 * sd / math.sqrt(n)
    return round(m, 3), [round(m - yari, 3), round(m + yari, 3)], n


def karar(ga, n):
    if n < EN_AZ_KARAR or ga is None:
        return "kanit_yetersiz"
    if ga[1] < 0:
        return "yararli_aday"
    if ga[0] > 0:
        return "kotu"
    return "fark_yok"


def kaynak_tablosu(canli):
    t = defaultdict(list)
    for r in canli:
        v = _deger(r)
        if r.get("olcum_c") is None or v is None:
            continue
        t[(r["kaynak"], r["oncu_gun"])].append(v - r["olcum_c"])
    return {"%s/%d" % k: _ozet(e) for k, e in sorted(t.items())}


def hesapla(canli, geriye):
    cift = ciftler(canli, geriye)
    hata, soguk = degerlendir(cift)
    adaylar = {}
    for a in ADAYLAR:
        hs = [x for x, s in zip(hata[a], soguk) if s]
        d = {"tum": _ozet(hata[a]), "soguk_geceler": _ozet(hs)}
        if a != "mevcut":
            m, ga, n = _fark(hata[a], hata["mevcut"])
            d["mevcuda_gore_fark_c"] = m
            d["ga95"] = ga
            d["karar"] = karar(ga, n)
            # Don için asıl önemli olan soğuk geceler (ölçüm ≤ 2 °C): ayrıca karar
            hm = [x for x, s in zip(hata["mevcut"], soguk) if s]
            ms, gs, ns = _fark(hs, hm)
            d["soguk_mevcuda_gore_fark_c"] = ms
            d["soguk_ga95"] = gs
            d["soguk_karar"] = karar(gs, ns)
        adaylar[a] = d
    return {
        "yontem": "ileriye dönük gölge değerlendirme; aday ancak bilgi bankasında bağımsız veriyle doğrulanınca uygulanır",
        "uygulanan": "mevcut",
        "cift_sayisi": len(cift),
        "ilk_gece": cift[0][1] if cift else None,
        "son_gece": cift[-1][1] if cift else None,
        "canli_cift": sum(1 for r in canli if r.get("olcum_c") is not None and r.get("kaynak") == "ens" and r.get("oncu_gun") == 0),
        "adaylar": adaylar,
        "kaynak_oncu": kaynak_tablosu(canli),
    }


def geriye_kayitlar():
    y = os.path.join(KOK, "veri", "dogrulama", "geriye_test_kayitlar.jsonl")
    if not os.path.exists(y):
        return []
    return [json.loads(l) for l in open(y, encoding="utf-8") if l.strip()]


def yaz(cikti, canli, simdi):
    from .ortak import yaz_json
    o = hesapla(canli, geriye_kayitlar())
    o["hesaplandi"] = simdi.strftime("%Y-%m-%dT%H:%MZ")
    yaz_json(os.path.join(cikti, "dogrulama", "ogrenme.json"), o)
    yg = os.path.join(cikti, "dogrulama", "ogrenme_gecmisi.jsonl")
    gun = simdi.strftime("%Y-%m-%d")
    son = None
    if os.path.exists(yg):
        satirlar = [l for l in open(yg, encoding="utf-8") if l.strip()]
        son = json.loads(satirlar[-1])["gun"] if satirlar else None
    if son != gun:  # günde bir satır: öğrenmenin zaman içindeki seyri
        satir = {"gun": gun, "cift": o["cift_sayisi"], "canli_cift": o["canli_cift"],
                 "mutlak_hata": {a: v["tum"].get("ort_mutlak_hata_c") for a, v in o["adaylar"].items()},
                 "karar": {a: v.get("karar") for a, v in o["adaylar"].items() if a != "mevcut"},
                 "soguk_karar": {a: v.get("soguk_karar") for a, v in o["adaylar"].items() if a != "mevcut"}}
        with open(yg, "a", encoding="utf-8") as f:
            f.write(json.dumps(satir, ensure_ascii=False) + "\n")
    return o
