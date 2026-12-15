"""Ayaz veri toplayıcı: işle ilgili her kaynağı belirli saatlerde toplar ve tahmin-gerçekleşme kaydını günceller.

Kaynaklar birbirinden bağımsızdır: biri hata verirse diğerleri toplanır, hata `durum.json`a yazılır.
- met:   MET Norway Locationforecast (CC BY 4.0), 34 Ayaz noktası ve 4 METAR istasyonu, gece en düşüğü.
- ens:   ECMWF IFS ENS açık veri (CC BY 4.0), aynı noktalar, 50 üye gece en düşüğü.
- metar: Gerçekleşen gece en düşüğü (aviationweather.gov canlı + IEM arşivi, son 4 gün).
- kayit: Tahmin-gerçekleşme kaydı (`dogrulama/kayit.jsonl`): istasyonlarda her tahmin, ölçüm gelince sonucuyla.

Çıktı klasörü (iş akışında `veri` dalının çalışma kopyası):
  tahmin/<gün>/<saat>-met.json, tahmin/<gün>/<koşu>-ens.json   (her çalışmanın ham özeti; üzerine yazılmaz)
  gozlem/metar_gece.json                                       (istasyon × gece en düşüğü; birikir)
  dogrulama/kayit.jsonl, dogrulama/ozet.json                    (tahmin-gerçekleşme kaydı ve ölçütler)
  durum.json                                                    (son çalışma, kaynak başına sonuç)

Kullanım: python3 -m erken_uyari.toplayici --cikti <klasör> [--kaynak met --kaynak ens ...]
"""
import argparse
import json
import os
import time
import traceback
from datetime import date, datetime, timedelta, timezone

from . import ens, gozlem
from .ortak import TR, ayar, yaz_json

KAYNAKLAR = ("met", "ens", "metar", "kayit")


def noktalar():
    """34 Ayaz noktası + 4 METAR istasyonu (istasyonlar `tur: istasyon`, kimlik ICAO kodu)."""
    from ayaz.ortak import ayar as ayaz_ayar
    n = [dict(x) for x in ayaz_ayar("istasyonlar.json")["noktalar"]]
    for s in ayar("metar.json")["istasyonlar"]:
        n.append({"id": s["icao"], "ad": s["ad"], "il": s["il"], "tur": "istasyon", "enlem": s["enlem"],
                  "boylam": s["boylam"], "rakim_m": s["rakim_m"]})
    return n


def _yolla(cikti, *parca):
    yol = os.path.join(cikti, *parca)
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    return yol


def topla_met(cikti, simdi, gunluk):
    from ayaz import don
    from ayaz.ortak import ayar as ayaz_ayar
    esikler = ayaz_ayar("esikler.json")
    sonuc, hatalar = {}, []
    for n in noktalar():
        try:
            g = don.geceler(don.met_getir(n), esikler, simdi=simdi)
            sonuc[n["id"]] = [{"gece": x["gece"], "en_dusuk_c": x["en_dusuk_c"], "saat": x["saat"],
                               "acik_sakin": x["acik_sakin"]} for x in g]
        except Exception as e:
            hatalar.append({"nokta": n["id"], "hata": str(e)[:200]})
    zaman = simdi.astimezone(timezone.utc)
    yaz_json(_yolla(cikti, "tahmin", zaman.strftime("%Y-%m-%d"), zaman.strftime("%H%M") + "-met.json"),
             {"kaynak": "MET Norway Locationforecast 2.0 (CC BY 4.0)", "alindi": zaman.strftime("%Y-%m-%dT%H:%MZ"),
              "noktalar": sonuc, "hatalar": hatalar})
    gunluk("met: %d nokta, %d hata" % (len(sonuc), len(hatalar)))
    if len(hatalar) > len(sonuc):
        raise RuntimeError("MET: noktaların çoğu alınamadı")
    return {"nokta": len(sonuc), "hata": len(hatalar)}


def topla_ens(cikti, simdi, gunluk):
    e = ayar("esikler.json")
    pencere = e["gece_penceresi"]
    kosu = ens.son_kosu(simdi)
    yol = _yolla(cikti, "tahmin", kosu.strftime("%Y-%m-%d"), kosu.strftime("%H") + "Z-ens.json")
    if os.path.exists(yol):
        gunluk("ens: %s koşusu zaten toplandı" % kosu.strftime("%Y-%m-%d %HZ"))
        return {"kosu": kosu.strftime("%Y-%m-%dT%HZ"), "yeni": False}
    n = noktalar()
    geceler = ens.tam_geceler(kosu, pencere)
    veri = ens.topla(kosu, n, geceler, pencere)
    cikis = {}
    for gece, liste in veri.items():
        for nokta, uyeler in zip(n, liste):
            o = ens.ozet(uyeler, e)
            o["uyeler"] = [round(u, 1) for u in uyeler]
            cikis.setdefault(nokta["id"], {})[gece] = o
    yaz_json(yol, {"kaynak": "ECMWF IFS ENS açık veri (CC BY 4.0), mn2t3", "kosu": kosu.strftime("%Y-%m-%dT%HZ"),
                   "alindi": simdi.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "noktalar": cikis})
    gunluk("ens: %s, %d gece × %d nokta" % (kosu.strftime("%Y-%m-%d %HZ"), len(geceler), len(n)))
    return {"kosu": kosu.strftime("%Y-%m-%dT%HZ"), "yeni": True, "gece": len(geceler)}


def topla_metar(cikti, simdi, gunluk):
    m, e = ayar("metar.json"), ayar("esikler.json")
    icao = [s["icao"] for s in m["istasyonlar"]]
    bugun = simdi.astimezone(timezone.utc).date()
    raporlar = gozlem.iem_getir(icao, bugun - timedelta(days=4), bugun + timedelta(days=1))
    try:
        raporlar += gozlem.metar_getir(icao)
    except Exception as hata:  # canlı API yedektir; arşiv yeterli
        gunluk("metar: canlı API alınamadı (%s)" % str(hata)[:100])
    yeni = gozlem.gece_enkucukleri(raporlar, e["gece_penceresi"], m["en_az_gozlem"])
    yol = _yolla(cikti, "gozlem", "metar_gece.json")
    eski = json.load(open(yol, encoding="utf-8")) if os.path.exists(yol) else {"kaynak": "METAR (IEM arşivi ve aviationweather.gov); köken havalimanı meteoroloji istasyonu", "istasyonlar": {}}
    sayi = 0
    for i, geceler in yeni.items():
        hedef = eski["istasyonlar"].setdefault(i, {})
        for g, v in geceler.items():
            sayi += g not in hedef
            hedef[g] = v
    yaz_json(yol, eski)
    gunluk("metar: %d yeni gece" % sayi)
    return {"yeni_gece": sayi}


def kayit_guncelle(cikti, simdi, gunluk):
    """Her istasyon × gece × kaynak × koşu için tahmini ve (varsa) ölçümü kayda yazar; ölçütleri yeniden hesaplar."""
    from . import dogrulama
    gozlemler = {}
    yol_g = os.path.join(cikti, "gozlem", "metar_gece.json")
    if os.path.exists(yol_g):
        gozlemler = json.load(open(yol_g, encoding="utf-8"))["istasyonlar"]
    istasyonlar = {s["icao"] for s in ayar("metar.json")["istasyonlar"]}
    kayitlar = {}
    yol_k = _yolla(cikti, "dogrulama", "kayit.jsonl")
    if os.path.exists(yol_k):
        for satir in open(yol_k, encoding="utf-8"):
            k = json.loads(satir)
            kayitlar[(k["istasyon"], k["gece"], k["kaynak"], k["kosu"])] = k
    tahmin_kok = os.path.join(cikti, "tahmin")
    for gun in sorted(os.listdir(tahmin_kok)) if os.path.isdir(tahmin_kok) else []:
        for ad in sorted(os.listdir(os.path.join(tahmin_kok, gun))):
            d = json.load(open(os.path.join(tahmin_kok, gun, ad), encoding="utf-8"))
            kaynak = "ens" if ad.endswith("-ens.json") else "met"
            kosu = d.get("kosu") or d.get("alindi")
            for icao in istasyonlar:
                for gece, v in (d["noktalar"].get(icao) or {}).items() if kaynak == "ens" else \
                        ((x["gece"], x) for x in d["noktalar"].get(icao) or []):
                    anahtar = (icao, gece, kaynak, kosu)
                    k = kayitlar.get(anahtar) or {"istasyon": icao, "gece": gece, "kaynak": kaynak, "kosu": kosu}
                    if kaynak == "ens":
                        k.update({"uyeler": v["uyeler"], "p50_c": v["p50_c"], "olasilik_yuzde": v["olasilik_yuzde"]})
                    else:
                        k.update({"tahmin_c": v["en_dusuk_c"]})
                    bas = datetime.fromisoformat(kosu.replace("Z", "+00:00")) if "T" in kosu else None
                    if bas:
                        k["oncu_gun"] = (date.fromisoformat(gece) - bas.astimezone(TR).date()).days
                    olc = (gozlemler.get(icao) or {}).get(gece)
                    k["olcum_c"] = olc["en_dusuk_c"] if olc else None
                    kayitlar[anahtar] = k
    with open(yol_k + ".tmp", "w", encoding="utf-8") as f:
        for anahtar in sorted(kayitlar):
            f.write(json.dumps(kayitlar[anahtar], ensure_ascii=False) + "\n")
    os.replace(yol_k + ".tmp", yol_k)
    # Ölçütler: ENS (üyelerden) ve MET (tek değer) ayrı, öncü süre başına
    ens_k = [dict(k, oncu_gun=k.get("oncu_gun", 0)) for k in kayitlar.values() if k["kaynak"] == "ens" and k.get("olcum_c") is not None]
    met_k = [k for k in kayitlar.values() if k["kaynak"] == "met" and k.get("olcum_c") is not None]
    met_ozet = {}
    for k in met_k:
        g = met_ozet.setdefault(str(k.get("oncu_gun")), [])
        g.append(k["tahmin_c"] - k["olcum_c"])
    yaz_json(_yolla(cikti, "dogrulama", "ozet.json"), {
        "guncellendi": simdi.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        "ens": dogrulama.ozetle(ens_k),
        "met": {o: {"n": len(h), "sapma_c": round(sum(h) / len(h), 2), "omh_c": round(sum(abs(x) for x in h) / len(h), 2)}
                for o, h in met_ozet.items()}})
    gunluk("kayit: %d kayıt, %d ENS ve %d MET ölçümle eşleşti" % (len(kayitlar), len(ens_k), len(met_k)))
    return {"kayit": len(kayitlar), "eslesen_ens": len(ens_k), "eslesen_met": len(met_k)}


ISLEV = {"met": topla_met, "ens": topla_ens, "metar": topla_metar, "kayit": kayit_guncelle}


def calistir(cikti, kaynaklar=KAYNAKLAR, simdi=None, gunluk=print):
    simdi = simdi or datetime.now(timezone.utc)
    durum = {"calisma": simdi.strftime("%Y-%m-%dT%H:%MZ"), "kaynaklar": {}}
    for ad in kaynaklar:
        bas = time.time()
        try:
            sonuc = ISLEV[ad](cikti, simdi, gunluk)
            durum["kaynaklar"][ad] = {"durum": "tamam", "sure_sn": round(time.time() - bas), **sonuc}
        except Exception as e:
            durum["kaynaklar"][ad] = {"durum": "hata", "sure_sn": round(time.time() - bas), "hata": ("%s: %s" % (type(e).__name__, e))[:300]}
            gunluk("%s HATA: %s" % (ad, traceback.format_exc(limit=2)))
    yaz_json(_yolla(cikti, "durum.json"), durum)
    return durum


def main(argv=None):
    p = argparse.ArgumentParser(description="Ayaz veri toplayıcı")
    p.add_argument("--cikti", required=True)
    p.add_argument("--kaynak", action="append", choices=KAYNAKLAR)
    a = p.parse_args(argv)
    d = calistir(a.cikti, a.kaynak or KAYNAKLAR)
    print(json.dumps(d, ensure_ascii=False, indent=1))
    # Tüm kaynaklar hatalıysa iş akışı kırmızı olsun; tek kaynak hatası sarı (durum.json'da) kalır.
    return 1 if all(v["durum"] == "hata" for v in d["kaynaklar"].values()) else 0


if __name__ == "__main__":
    raise SystemExit(main())
