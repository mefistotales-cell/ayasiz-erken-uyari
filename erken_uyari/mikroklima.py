"""İlçe/istasyon mikroklima farkları: ölçülen gece en düşüğünün model (ECMWF ENS ortancası) değerinden ve komşu
istasyonlardan sistematik farkı.

Bu bir rapordur; tahmin sayılarını değiştirmez. Bültende kullanılan istasyon sapması (kalibrasyon.istasyon_sapmasi)
ayrı ve önceden doğrulanmıştır; buradaki sayılar hangi ilçenin modele göre daha soğuk/ılık kaldığını gösterir.

- fark_c = ölçüm − ENS ortancası (negatif: istasyon modelden soğuk). Aynı gece için en kısa öncülü koşu kullanılır.
- "soguk_geceler": modelin ortancası ≤ 4 °C olan geceler (don riskli geceler; koşul tahmin tarafında, ölçüme bakılarak
  seçilmez, böylece seçim yanlılığı olmaz).
- "cift_farki": aynı gecede iki istasyonun ölçüm farkı (A − B); model hatasından bağımsız, gerçek yerel fark.
- %95 aralık normal yaklaşımla (ortalama ± 1,96·s/√n); n < 10 ise aralık verilmez.
"""
import math

SOGUK_ORTANCA_C = 4.0
EN_AZ_N = 10


def _ozet(h):
    n = len(h)
    if not n:
        return {"n": 0}
    o = sum(h) / n
    s = {"n": n, "ortalama_c": round(o, 2)}
    if n >= EN_AZ_N:
        sd = math.sqrt(sum((x - o) ** 2 for x in h) / (n - 1))
        y = 1.96 * sd / math.sqrt(n)
        s.update({"ss_c": round(sd, 2), "ga95_c": [round(o - y, 2), round(o + y, 2)]})
    return s


def _ortanca(u):
    m = sorted(u)
    n = len(m)
    return m[n // 2] if n % 2 else (m[n // 2 - 1] + m[n // 2]) / 2


def hesapla(kayitlar, istasyon_bilgi=None, kullan=None):
    """kayitlar: ENS kayıtları ({"istasyon", "gece", "kosu", "uyeler", "olcum_c"}). kullan: yalnız bu istasyonlar (kalite
    standardından A/B); None → hepsi. istasyon_bilgi: {istasyon: {"ad", "il", "ilce"}}."""
    secili = {}
    for k in kayitlar:
        if k.get("olcum_c") is None or not k.get("uyeler") or k.get("kaynak", "ens") != "ens":
            continue
        if kullan is not None and k["istasyon"] not in kullan:
            continue
        a = (k["istasyon"], k["gece"])
        if a not in secili or k["kosu"] > secili[a]["kosu"]:
            secili[a] = k
    ist = {}
    olcum = {}
    for (i, g), k in secili.items():
        orta = _ortanca(k["uyeler"])
        d = ist.setdefault(i, {"tum": [], "soguk": []})
        d["tum"].append(k["olcum_c"] - orta)
        if orta <= SOGUK_ORTANCA_C:
            d["soguk"].append(k["olcum_c"] - orta)
        olcum.setdefault(g, {})[i] = k["olcum_c"]
    sonuc = {"aciklama": "fark_c = ölçülen gece en düşüğü − ECMWF ENS ortancası (negatif: istasyon modelden soğuk). "
                         "Rapor amaçlıdır; tahmin sayılarını değiştirmez.",
             "soguk_gece_kosulu": f"ENS ortancası ≤ {SOGUK_ORTANCA_C:g} °C", "istasyonlar": {}, "cift_farki": {}}
    for i, d in sorted(ist.items()):
        b = (istasyon_bilgi or {}).get(i, {})
        sonuc["istasyonlar"][i] = dict({x: b[x] for x in ("ad", "il", "ilce") if b.get(x)},
                                       tum_geceler=_ozet(d["tum"]), soguk_geceler=_ozet(d["soguk"]))
    adlar = sorted(ist)
    for x in range(len(adlar)):
        for y in range(x + 1, len(adlar)):
            a, b = adlar[x], adlar[y]
            h = [o[a] - o[b] for o in olcum.values() if a in o and b in o]
            if len(h) >= EN_AZ_N:
                sonuc["cift_farki"][a + "−" + b] = _ozet(h)
    return sonuc
