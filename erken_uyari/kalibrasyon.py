"""Kalibre don olasılığı: ECMWF ENS üyeleri + istasyon sapması → P(≤0 °C), P(≤2 °C), aralık ve seviye.

Yöntem (config/kalibrasyon.json): üyeler ortanca etrafında `genisletme` katıyla açılır, her üyeye `sigma_c` standart
sapmalı normal belirsizlik eklenir; olasılık bu karışımın dağılım fonksiyonudur. Ayarlar bir kışta seçilip öbür kışta
bağımsız test edildi. Bağımlılık yok (eccodes gerekmez).
"""
import math

from .ortak import ayar


def _phi(z):
    return 0.5 * (1.0 + math.erf(z / math.sqrt(2.0)))


def karisim(uyeler, genisletme, sigma_c, kaydir=0.0):
    m = sorted(u - kaydir for u in uyeler)
    n = len(m)
    orta = m[n // 2] if n % 2 else (m[n // 2 - 1] + m[n // 2]) / 2
    return [orta + genisletme * (x - orta) for x in m], sigma_c


def olasilik(merkezler, sigma, esik):
    return sum(_phi((esik - x) / sigma) for x in merkezler) / len(merkezler)


def yuzdelik(merkezler, sigma, q):
    lo, hi = min(merkezler) - 6 * sigma, max(merkezler) + 6 * sigma
    for _ in range(50):
        orta = (lo + hi) / 2
        if olasilik(merkezler, sigma, orta) < q:
            lo = orta
        else:
            hi = orta
    return (lo + hi) / 2


# Doğrulanmış bilgiyle seçilebilen sapma kuralları (erken_uyari.ogrenme adaylarıyla aynı tanım)
KURALLAR = {"mevcut": (None, None, False), "pencere_30": (30, 10, False), "soguk_ayri": (30, 5, True)}
SOGUK_C = 4.0


def istasyon_sapmasi(kayitlar, istasyon, gece, ayarlar=None, kural="mevcut", orta=None):
    """Bu geceden ÖNCEKİ, ölçümü olan son `pencere_gece` ENS kaydında (ortanca − ölçüm) ortalaması; az veri → None.
    kural: "mevcut" (config), "pencere_30" ya da "soguk_ayri" (bu gecenin ortancası `orta` ile aynı rejimdeki geceler;
    yetmezse "mevcut")."""
    s = dict((ayarlar or ayar("kalibrasyon.json"))["sapma"])
    pen, az, ayri = KURALLAR.get(kural, KURALLAR["mevcut"])
    if pen:
        s["pencere_gece"], s["en_az_gece"] = pen, az
    gecmis = {}
    for k in kayitlar:
        if k.get("kaynak") == "ens" and k.get("istasyon") == istasyon and k.get("olcum_c") is not None and k["gece"] < gece:
            m = sorted(k["uyeler"])
            km = m[len(m) // 2]
            # aynı gece için en kısa öncülü (en yeni koşu) tut
            if k["gece"] not in gecmis or k["kosu"] > gecmis[k["gece"]][0]:
                gecmis[k["gece"]] = (k["kosu"], km - k["olcum_c"], km)
    sirali = [v for _, v in sorted(gecmis.items())]
    if ayri and orta is not None:
        soguk = orta <= SOGUK_C
        ayni = [h for (_, h, o) in sirali if (o <= SOGUK_C) == soguk][-s["pencere_gece"]:]
        if len(ayni) >= s["en_az_gece"]:
            return round(sum(ayni) / len(ayni), 2)
        return istasyon_sapmasi(kayitlar, istasyon, gece, ayarlar)
    son = [h for (_, h, _) in sirali][-s["pencere_gece"]:]
    if len(son) < s["en_az_gece"]:
        return None
    return round(sum(son) / len(son), 2)


def degerlendir(uyeler, sapma=None, ayarlar=None):
    """{"don_olasilik_yuzde", "ayaz_olasilik_yuzde", "p10_c", "p50_c", "p90_c", "seviye", "yontem", "sapma_c"}"""
    a = ayarlar or ayar("kalibrasyon.json")
    p = a["duzeltmeli"] if sapma is not None else a["duzeltmesiz"]
    mer, sig = karisim(uyeler, p["genisletme"], p["sigma_c"], sapma or 0.0)
    pd = olasilik(mer, sig, a["esikler_c"]["don"])
    pa = olasilik(mer, sig, a["esikler_c"]["ayaz"])
    u = a["uyari_olasiligi"]
    seviye = "yuksek" if pd >= u else "orta" if pa >= u else "dusuk"
    return {"don_olasilik_yuzde": round(100 * pd), "ayaz_olasilik_yuzde": round(100 * pa),
            "p10_c": round(yuzdelik(mer, sig, 0.1), 1), "p50_c": round(yuzdelik(mer, sig, 0.5), 1),
            "p90_c": round(yuzdelik(mer, sig, 0.9), 1), "seviye": seviye,
            "yontem": "duzeltmeli" if sapma is not None else "duzeltmesiz", "sapma_c": sapma}


def sapma_bilgiyle(kayitlar, istasyon, gece, uyeler, kural=None, ayarlar=None):
    """Bültende kullanılan sapma: doğrulanmış bilgi (erken_uyari.bilgi.kural) varsa onun seçtiği sapma kuralı; kayan
    sapma için yeterli gece yoksa, istasyonun doğrulanmış sabit sapması. (sapma, kullanılan bulgu kimlikleri) döner."""
    kural = kural or {}
    ad = kural.get("sapma_kurali") or "mevcut"
    m = sorted(uyeler)
    sapma = istasyon_sapmasi(kayitlar, istasyon, gece, ayarlar, ad, m[len(m) // 2]) if istasyon else None
    kullanilan = [kural["sapma_bulgusu"]] if ad != "mevcut" and kural.get("sapma_bulgusu") else []
    if sapma is None and istasyon and istasyon in (kural.get("sabit_sapma") or {}):
        sapma = kural["sabit_sapma"][istasyon]
        kullanilan = ["istasyon_sapmasi:" + istasyon]
    return sapma, kullanilan
