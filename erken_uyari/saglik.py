"""Veri toplama sağlığı: kaynak başına son başarılı çalışma, son hata, son 7 günün çalışma/hata sayısı ve veri tazeliği.

Her toplayıcı çalışması (`toplayici`, `ttb`) sonucunu `durum_gecmis.jsonl`a ekler (üzerine yazılmaz). Bu modül o
geçmişten `dogrulama/saglik.json` üretir. Bir kaynak beklenen aralıkta başarılı çalışmamışsa `gecikmis` sayılır:
GitHub zamanlanmış çalışmayı atlarsa da (o zaman hiç kayıt düşmez) burada görünür. Her iki iş akışı da bu denetimi
çalıştırır, böylece biri hiç çalışmasa öbürü yakalar.

Kullanım: python3 -m erken_uyari.saglik --cikti <veri klasörü>   (gecikmiş ya da hatası süren kaynak varsa çıkış kodu 1)
"""
import argparse
import json
import os
from datetime import datetime, timedelta, timezone

from .ortak import yaz_json

# Beklenen en uzun aralık (saat): günde iki çalışma (12 saat) + gecikme payı; TTB saatlik.
ESIK_SAAT = {"met": 14, "ens": 14, "aifs": 14, "gefs": 14, "metar": 14, "synop": 14, "bulten": 14, "lst": 14, "kayit": 14, "ttb": 3}
# Model koşusunun kendisi bu kadar eskiyse (başarılı çalışmaya rağmen yeni koşu gelmiyorsa) tazelik sorunu var.
KOSU_ESIK_SAAT = {"ens": 30, "aifs": 30, "gefs": 24}
GECMIS = "durum_gecmis.jsonl"
# TTB saatlik iş akışı kendi dosyasına yazar: iki iş akışı aynı dosyaya eklerse veri dalında birleştirme çakışır.
TTB_GECMIS = os.path.join("gozlem", "ttb_durum.jsonl")


def _zaman(s):
    s = s.replace("Z", "+00:00")
    if len(s) == len("2026-12-15T12+00:00"):  # "2026-12-15T12Z" koşu biçimi
        s = s[:13] + ":00" + s[13:]
    return datetime.fromisoformat(s)


def gecmise_ekle(cikti, durum, dosya=GECMIS):
    """Bir çalışmanın durumunu (durum.json biçimi) geçmişe ekler."""
    yol = os.path.join(cikti, dosya)
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    with open(yol, "a", encoding="utf-8") as f:
        f.write(json.dumps(durum, ensure_ascii=False, sort_keys=True) + "\n")


def _gecmis(cikti):
    satirlar = []
    for dosya in (GECMIS, TTB_GECMIS):
        yol = os.path.join(cikti, dosya)
        if os.path.exists(yol):
            for s in open(yol, encoding="utf-8"):
                try:
                    satirlar.append(json.loads(s))
                except ValueError:
                    continue
    # Geçmiş açılmadan önceki son çalışma durum.json'da
    yol_d = os.path.join(cikti, "durum.json")
    if os.path.exists(yol_d):
        d = json.load(open(yol_d, encoding="utf-8"))
        if not any(x.get("calisma") == d.get("calisma") for x in satirlar):
            satirlar.append(d)
    return sorted(satirlar, key=lambda x: x.get("calisma", ""))


def ozet(cikti, simdi=None):
    simdi = simdi or datetime.now(timezone.utc)
    hafta = simdi - timedelta(days=7)
    kaynaklar = {}
    for c in _gecmis(cikti):
        z = _zaman(c["calisma"])
        for ad, s in (c.get("kaynaklar") or {}).items():
            k = kaynaklar.setdefault(ad, {"son_calisma": None, "son_basarili": None, "son_hata": None,
                                          "calisma_7g": 0, "hata_7g": 0, "kosu": None})
            k["son_calisma"] = c["calisma"]
            if s.get("durum") == "tamam" and not s.get("atlandi"):
                k["son_basarili"] = c["calisma"]
                if s.get("kosu"):
                    k["kosu"] = s["kosu"]
            elif s.get("durum") == "hata":
                k["son_hata"] = {"zaman": c["calisma"], "hata": s.get("hata")}
            if z >= hafta:
                k["calisma_7g"] += 1
                k["hata_7g"] += s.get("durum") == "hata"
    sorunlar = []
    for ad, k in kaynaklar.items():
        esik = ESIK_SAAT.get(ad, 14)
        k["yas_saat"] = round((simdi - _zaman(k["son_basarili"])).total_seconds() / 3600, 1) if k["son_basarili"] else None
        if k["son_basarili"] is None:
            k["durum"] = "hic_basarili_yok"
        elif k["son_hata"] and k["son_hata"]["zaman"] > k["son_basarili"]:
            k["durum"] = "hata_suruyor"
        elif k["yas_saat"] > esik:
            k["durum"] = "gecikmis"
        elif ad in KOSU_ESIK_SAAT and k["kosu"] and (simdi - _zaman(k["kosu"])).total_seconds() / 3600 > KOSU_ESIK_SAAT[ad]:
            k["durum"] = "eski_kosu"
        else:
            k["durum"] = "tamam"
        k["beklenen_en_uzun_aralik_saat"] = esik
        if k["durum"] != "tamam":
            sorunlar.append(ad)
    eksik = [ad for ad in ESIK_SAAT if ad not in kaynaklar]
    # İstasyonların kendisi (bizim toplayıcıdan bağımsız): ölçüm gönderiyor mu, geceler tamam mı
    istasyonlar = {}
    yol_t = os.path.join(cikti, "gozlem", "ttb_gece.json")
    if os.path.exists(yol_t):
        for iid, v in (json.load(open(yol_t, encoding="utf-8")).get("sureklilik") or {}).items():
            gece = list(v.get("geceler", {}).values())
            istasyonlar["TTB:" + iid] = {"ad": v.get("ad"), "durum": v.get("durum"), "son_olcum": v.get("son_olcum"),
                                         "son_24s_saat": v.get("son_24s_saat"), "en_uzun_bosluk_saat": v.get("son_24s_en_uzun_bosluk_saat"),
                                         "sayilan_gece": sum(1 for g in gece if g.get("sayilir")), "gece": len(gece)}
    sonuc = {"denetim": simdi.strftime("%Y-%m-%dT%H:%MZ"), "kaynaklar": dict(sorted(kaynaklar.items())),
             "sorunlu": sorted(sorunlar), "hic_calismamis": eksik, "istasyonlar": istasyonlar,
             "olcum_gelmeyen_istasyon": sorted(i for i, v in istasyonlar.items() if v["durum"] != "tamam"),
             "aciklama": "son_basarili: kaynağın hatasız bittiği son çalışma (UTC). gecikmis: beklenen aralıkta başarılı "
                         "çalışma yok (zamanlanmış çalışma atlanmış olabilir). hata_suruyor: son çalışma hatalı. "
                         "eski_kosu: toplama başarılı ama model koşusu eski."}
    return sonuc


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--cikti", required=True)
    a = p.parse_args(argv)
    s = ozet(a.cikti)
    yaz_json(os.path.join(a.cikti, "dogrulama", "saglik.json"), s)
    for ad, k in s["kaynaklar"].items():
        print("%-6s %-16s son başarılı %s (%s sa önce), 7 günde %d çalışma / %d hata%s" % (
            ad, k["durum"], k["son_basarili"], k["yas_saat"], k["calisma_7g"], k["hata_7g"],
            ("; son hata: %s" % k["son_hata"]["hata"]) if k["son_hata"] else ""))
    for i, v in s["istasyonlar"].items():
        print("%-14s %-15s son ölçüm %s, son 24 saatte %s saat, en uzun boşluk %s sa, sayılan gece %d/%d" % (
            i, v["durum"], v["son_olcum"], v["son_24s_saat"], v["en_uzun_bosluk_saat"], v["sayilan_gece"], v["gece"]))
    return 1 if s["sorunlu"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
