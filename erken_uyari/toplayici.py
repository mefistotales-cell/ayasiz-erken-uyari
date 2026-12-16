"""Ayaz veri toplayıcı: işle ilgili her kaynağı belirli saatlerde toplar ve tahmin-gerçekleşme kaydını günceller.

Kaynaklar birbirinden bağımsızdır: biri hata verirse diğerleri toplanır, hata `durum.json`a yazılır.
- met:   MET Norway Locationforecast (CC BY 4.0), 34 Ayaz noktası ve 4 METAR istasyonu, gece en düşüğü.
- ens:   ECMWF IFS ENS açık veri (CC BY 4.0), aynı noktalar, 50 üye gece en düşüğü.
- aifs:  ECMWF AIFS ENS (yapay zekâ, CC BY 4.0), 6 saatlik anlık değerlerden (sıcak yanlı) gece en düşüğü.
- gefs:  NOAA GEFS (30 üye + kontrol, kamu malı), 6 saatlik en düşük sıcaklıktan gece en düşüğü.
- metar: Gerçekleşen gece en düşüğü (aviationweather.gov canlı + IEM arşivi, son 4 gün).
- kayit: Tahmin-gerçekleşme kaydı (`dogrulama/kayit.jsonl`): istasyonlarda her tahmin, ölçüm gelince sonucuyla.

Çıktı klasörü (iş akışında `veri` dalının çalışma kopyası):
  tahmin/<gün>/<saat>-met.json, tahmin/<gün>/<koşu>-ens.json   (her çalışmanın ham özeti; üzerine yazılmaz)
  gozlem/metar_gece.json                                       (istasyon × gece en düşüğü; birikir)
  dogrulama/kayit.jsonl, dogrulama/ozet.json                    (tahmin-gerçekleşme kaydı ve ölçütler)
  durum.json, durum_gecmis.jsonl                                (son çalışma ve bütün çalışmalar, kaynak başına sonuç)

Kullanım: python3 -m erken_uyari.toplayici --cikti <klasör> [--kaynak met --kaynak ens ...]
"""
import argparse
import json
import os
import time
import traceback
from datetime import date, datetime, timedelta, timezone

from . import budama, ens, gozlem, kalite
from .ortak import TR, ayar, yaz_json

KAYNAKLAR = ("met", "ens", "aifs", "gefs", "metar", "synop", "lst", "kayit", "bulten")


def noktalar():
    """Ayaz noktaları + METAR istasyonları (kimlik ICAO kodu) + SYNOP istasyonları (kimlik SYN:<wmo>), `tur: istasyon`."""
    from ayaz.ortak import ayar as ayaz_ayar
    n = [dict(x) for x in ayaz_ayar("istasyonlar.json")["noktalar"]]
    for s in ayar("metar.json")["istasyonlar"]:
        n.append({"id": s["icao"], "ad": s["ad"], "il": s["il"], "tur": "istasyon", "enlem": s["enlem"],
                  "boylam": s["boylam"], "rakim_m": s["rakim_m"]})
    # SYNOP istasyonları: tahmin istasyonun kendi konumunda toplanır (kimlik "SYN:<wmo>")
    for s in ayar("synop.json")["istasyonlar"]:
        n.append({"id": "SYN:" + s["wmo"], "ad": s["ad"], "il": s["il"], "tur": "istasyon", "enlem": s["enlem"],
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


def _topluluk_yaz(cikti, simdi, gunluk, ad, kaynak, kosu, topla_fn, yontem):
    e = ayar("esikler.json")
    pencere = e["gece_penceresi"]
    yol = _yolla(cikti, "tahmin", kosu.strftime("%Y-%m-%d"), kosu.strftime("%H") + "Z-" + ad + ".json")
    if os.path.exists(yol):
        gunluk("%s: %s koşusu zaten toplandı" % (ad, kosu.strftime("%Y-%m-%d %HZ")))
        return {"kosu": kosu.strftime("%Y-%m-%dT%HZ"), "yeni": False}
    n = noktalar()
    geceler = ens.tam_geceler(kosu, pencere)
    veri = topla_fn(kosu, n, geceler, pencere)
    cikis = {}
    for gece, liste in veri.items():
        for nokta, uyeler in zip(n, liste):
            o = ens.ozet(uyeler, e)
            o["uyeler"] = [round(u, 1) for u in uyeler]
            cikis.setdefault(nokta["id"], {})[gece] = o
    yaz_json(yol, {"kaynak": kaynak, "yontem": yontem, "kosu": kosu.strftime("%Y-%m-%dT%HZ"),
                   "alindi": simdi.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "noktalar": cikis})
    gunluk("%s: %s, %d gece × %d nokta" % (ad, kosu.strftime("%Y-%m-%d %HZ"), len(veri), len(n)))
    return {"kosu": kosu.strftime("%Y-%m-%dT%HZ"), "yeni": True, "gece": len(veri)}


def topla_aifs(cikti, simdi, gunluk):
    from . import modeller
    kosu = ens.son_kosu(simdi, var=lambda u: ens.var_mi(u.replace("/ifs/", "/aifs-ens/").replace("-enfo-ef", "-enfo-pf")))
    return _topluluk_yaz(cikti, simdi, gunluk, "aifs", "ECMWF AIFS ENS açık veri (CC BY 4.0), 2t", kosu,
                         modeller.aifs_topla, "6 saatlik anlık değerlerin en küçüğü (18, 00, 06 UTC); sıcak yanlı")


def topla_gefs(cikti, simdi, gunluk):
    from . import modeller
    kosu = modeller.gefs_son_kosu(simdi)
    return _topluluk_yaz(cikti, simdi, gunluk, "gefs", "NOAA GEFS 0,25° (kamu malı), TMIN 2 m", kosu,
                         modeller.gefs_topla, "6 saatlik en düşük sıcaklık dilimleri (18–00, 00–06 UTC)")


def topla_metar(cikti, simdi, gunluk):
    m, e = ayar("metar.json"), ayar("esikler.json")
    icao = [s["icao"] for s in m["istasyonlar"]]
    bugun = simdi.astimezone(timezone.utc).date()
    raporlar = gozlem.iem_getir(icao, bugun - timedelta(days=4), bugun + timedelta(days=1))
    try:
        raporlar += gozlem.metar_getir(icao)
    except Exception as hata:  # canlı API yedektir; arşiv yeterli
        gunluk("metar: canlı API alınamadı (%s)" % str(hata)[:100])
    # İstasyon kalite standardı, okuma denetimi (erken_uyari.kalite): aralık ve sıçrama işaretli rapor gece en düşüğüne girmez
    raporlar, isaretli = kalite.metar_denetle(raporlar)
    if isaretli:
        gunluk("metar: kalite denetiminde işaretlenen rapor: %s" % isaretli)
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


def topla_synop(cikti, simdi, gunluk):
    """MGM SYNOP (OGIMET): son 60 saatin saatlik raporlarından gece en düşükleri; gozlem/synop_gece.json'a birikir."""
    from . import synop
    m, e = ayar("synop.json"), ayar("esikler.json")
    raporlar = synop.getir([s["wmo"] for s in m["istasyonlar"]], simdi)
    raporlar, isaretli = kalite.metar_denetle(raporlar)
    if isaretli:
        gunluk("synop: kalite denetiminde işaretlenen rapor: %s" % isaretli)
    yeni = gozlem.gece_enkucukleri(raporlar, e["gece_penceresi"], m["en_az_gozlem"])
    yol = _yolla(cikti, "gozlem", "synop_gece.json")
    eski = json.load(open(yol, encoding="utf-8")) if os.path.exists(yol) else {"kaynak": m["kaynak"], "istasyonlar": {}}
    sayi = 0
    for i, geceler in yeni.items():
        hedef = eski["istasyonlar"].setdefault(i, {})
        for g, v in geceler.items():
            sayi += g not in hedef
            hedef[g] = v
    yaz_json(yol, eski)
    gunluk("synop: %d rapor, %d yeni gece" % (len(raporlar), sayi))
    return {"rapor": len(raporlar), "yeni_gece": sayi}


def topla_bulten(cikti, simdi, gunluk):
    """Yayımlanan Ayaz bülteninin sayılarını arşive ekler (arsiv/bulten.jsonl): nokta × gece seviye, olasılık, aralık.
    Site'den paylasim.json sözleşmesiyle salt okunur çekilir; sayılar değişmediyse yeni satır yazılmaz. Böylece yalnız
    istasyonlar değil, yayımlanan her nokta tahmini sonradan ölçüm ve uyduyla sınanabilir."""
    import hashlib
    from . import paylasim
    s = paylasim.cek("site", "yayin/site/ayaz/gunluk.json", simdi=simdi)
    if s["durum"] not in ("tamam", "eski"):
        raise RuntimeError("bülten çekilemedi: %s %s" % (s["durum"], s.get("not", "")))
    b = s["veri"]
    satirlar = []
    for il in b.get("iller", []):
        for n in il.get("noktalar", []):
            for g in (n.get("don") or {}).get("geceler", []):
                e = g.get("ens") or {}
                satirlar.append({"nokta": n["id"], "gece": g["gece"], "seviye": g.get("seviye"),
                                 "kaynak": g.get("seviye_kaynagi"), "met_c": g.get("en_dusuk_c"),
                                 "don_yuzde": e.get("don_olasilik_yuzde"), "ayaz_yuzde": e.get("ayaz_olasilik_yuzde"),
                                 "p10_c": e.get("p10_c"), "p50_c": e.get("p50_c"), "p90_c": e.get("p90_c"),
                                 "yontem": e.get("yontem"), "kosu": e.get("kosu"), "acik_sakin": g.get("acik_sakin"),
                                 "turler": g.get("turler")})
    oz = hashlib.sha256(json.dumps(satirlar, sort_keys=True).encode()).hexdigest()[:16]
    yol = _yolla(cikti, "arsiv", "bulten.jsonl")
    son = None
    if os.path.exists(yol):
        with open(yol, "rb") as f:
            f.seek(max(0, os.path.getsize(yol) - 400000))
            kuyruk = [l for l in f.read().decode("utf-8", "ignore").splitlines() if l.startswith("{")]
        son = json.loads(kuyruk[-1]).get("ozet") if kuyruk else None
    if oz == son:
        gunluk("bulten: sayılar değişmedi, arşive eklenmedi")
        return {"yeni": False}
    with open(yol, "a", encoding="utf-8") as f:
        f.write(json.dumps({"uretildi": b.get("uretildi"), "alindi": simdi.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
                            "ozet": oz, "satirlar": satirlar}, ensure_ascii=False, separators=(",", ":")) + "\n")
    gunluk("bulten: %d satır arşive eklendi (%s)" % (len(satirlar), b.get("uretildi")))
    return {"yeni": True, "satir": len(satirlar)}


def kayit_guncelle(cikti, simdi, gunluk):
    """Her istasyon × gece × kaynak × koşu için tahmini ve (varsa) ölçümü kayda yazar; ölçütleri yeniden hesaplar."""
    from . import dogrulama
    pencere = ayar("esikler.json")["gece_penceresi"]
    gozlemler = {}
    yol_g = os.path.join(cikti, "gozlem", "metar_gece.json")
    if os.path.exists(yol_g):
        gozlemler = json.load(open(yol_g, encoding="utf-8"))["istasyonlar"]
    # (kayıt adı, tahmin anahtarı): METAR istasyonları kendi adıyla; Tarsus TB istasyonları en yakın bülten noktasının
    # tahminiyle (5 km içindekiler), kayıtta "TTB:<kimlik>" adıyla.
    eslesme = [(s["icao"], s["icao"]) for s in ayar("metar.json")["istasyonlar"]]
    yol_s = os.path.join(cikti, "gozlem", "synop_gece.json")
    if os.path.exists(yol_s):
        gozlemler.update(json.load(open(yol_s, encoding="utf-8"))["istasyonlar"])
    eslesme += [("SYN:" + s["wmo"], "SYN:" + s["wmo"]) for s in ayar("synop.json")["istasyonlar"]]
    yol_t = os.path.join(cikti, "gozlem", "ttb_gece.json")
    if os.path.exists(yol_t):
        t = json.load(open(yol_t, encoding="utf-8"))
        for iid, ist in t.get("istasyonlar", {}).items():
            if ist.get("uzaklik_km", 99) <= 5.0:
                eslesme.append(("TTB:" + iid, ist["en_yakin_nokta"]))
                gozlemler["TTB:" + iid] = t.get("geceler", {}).get(iid, {})
    kayitlar = {}
    yol_k = _yolla(cikti, "dogrulama", "kayit.jsonl")
    if os.path.exists(yol_k):
        for satir in open(yol_k, encoding="utf-8"):
            k = json.loads(satir)
            kayitlar[(k["istasyon"], k["gece"], k["kaynak"], k["kosu"])] = k
    # İstasyon kalite standardı (erken_uyari.kalite): ölçütlere yalnız A/B sınıfı istasyonların ölçümü girer.
    # Kayıttaki olcum_c değişmez; sınıf her çalışmada yeniden hesaplanır (istasyon düzelirse kendiliğinden girer).
    siniflar = istasyon_kalitesi(cikti, simdi, gozlemler, t if os.path.exists(yol_t) else None)
    from . import uzun_test
    from . import bilgi as bilgi_bankasi
    yururluk = bilgi_bankasi.kural_oku(cikti)  # doğrulanmış bulgulardan bültenin uyguladığı kural
    izi = uzun_test.kural_izi(bulgular=yururluk["bulgular"])  # kayıt ilk yazıldığında yürürlükteki kural; sonradan değişmez
    tahmin_kok = os.path.join(cikti, "tahmin")
    for gun in sorted(os.listdir(tahmin_kok)) if os.path.isdir(tahmin_kok) else []:
        for ad in sorted(os.listdir(os.path.join(tahmin_kok, gun))):
            d = json.load(open(os.path.join(tahmin_kok, gun, ad), encoding="utf-8"))
            kaynak = ad.rsplit("-", 1)[1][:-5]  # 2124-met.json -> met, 12Z-gefs.json -> gefs
            kosu = d.get("kosu") or d.get("alindi")
            for icao, tkey in eslesme:
                for gece, v in (d["noktalar"].get(tkey) or {}).items() if kaynak != "met" else \
                        ((x["gece"], x) for x in d["noktalar"].get(tkey) or []):
                    anahtar = (icao, gece, kaynak, kosu)
                    k = kayitlar.get(anahtar)
                    if k is None:
                        k = {"istasyon": icao, "gece": gece, "kaynak": kaynak, "kosu": kosu, "kural_izi": izi}
                        if yururluk["bulgular"]:
                            k["kural"] = yururluk
                    if kaynak != "met":
                        k.update({"uyeler": v["uyeler"], "p50_c": v["p50_c"], "olasilik_yuzde": v["olasilik_yuzde"]})
                    else:
                        k.update({"tahmin_c": v["en_dusuk_c"]})
                    bas = datetime.fromisoformat(kosu.replace("Z", "+00:00")) if "T" in kosu else None
                    if bas:
                        k["oncu_gun"] = (date.fromisoformat(gece) - bas.astimezone(TR).date()).days
                    # Aynı zaman aralığı kuralı: tahmin, ölçülen gece penceresi (yerel 18:00) başlamadan ELDE olmalı.
                    # Pencere içinde alınan tahmin (ör. 00:35 TSİ çalışması o gecenin tahmini) ölçütlere girmez.
                    alindi = d.get("alindi")
                    if alindi:
                        k["alindi"] = alindi
                        k["pencere_oncesi"] = datetime.fromisoformat(alindi.replace("Z", "+00:00")) < _pencere_bas(gece, pencere)
                    olc = (gozlemler.get(icao) or {}).get(gece)
                    k["olcum_c"] = olc["en_dusuk_c"] if olc else None
                    kayitlar[anahtar] = k
    # Ölçüm, ham tahmin dosyası budanmış eski kayıtlara da işlenir
    for k in kayitlar.values():
        if k.get("olcum_c") is None:
            olc = (gozlemler.get(k["istasyon"]) or {}).get(k["gece"])
            if olc:
                k["olcum_c"] = olc["en_dusuk_c"]
    kayitlar, silinen = budama.kayit_buda(kayitlar, simdi)
    if silinen:
        gunluk("budama: ölçümü artık gelmeyecek %d kayıt silindi" % silinen)
    with open(yol_k + ".tmp", "w", encoding="utf-8") as f:
        for anahtar in sorted(kayitlar):
            f.write(json.dumps(kayitlar[anahtar], ensure_ascii=False) + "\n")
    os.replace(yol_k + ".tmp", yol_k)
    # Ölçütler: ENS (üyelerden) ve MET (tek değer) ayrı, öncü süre başına; yalnız pencere başlamadan alınmış tahminler.
    kullan = {i for i, v in siniflar.items() if v["sinif"] in kalite.KULLANILIR}
    # Komşu il istasyonları (synop.json kapsam "komsu"): yalnız ayrı sınav; bölge ölçütlerine ve öğrenmeye girmez
    komsu = {"SYN:" + s["wmo"] for s in ayar("synop.json")["istasyonlar"] if s.get("kapsam") == "komsu"}
    kullan_komsu, kullan = kullan & komsu, kullan - komsu
    gecerli = [k for k in kayitlar.values() if k.get("olcum_c") is not None and k.get("pencere_oncesi") and k["istasyon"] in kullan]
    topluluk = {}
    for k in gecerli:
        if k["kaynak"] != "met":
            topluluk.setdefault(k["kaynak"], []).append(dict(k, oncu_gun=k.get("oncu_gun", 0)))
    met_k = [k for k in gecerli if k["kaynak"] == "met"]
    met_ozet = {}
    for k in met_k:
        g = met_ozet.setdefault(str(k.get("oncu_gun")), [])
        g.append(k["tahmin_c"] - k["olcum_c"])
    yaz_json(_yolla(cikti, "dogrulama", "ozet.json"), {
        "guncellendi": simdi.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        "topluluk": {ad: dogrulama.ozetle(liste) for ad, liste in topluluk.items()},
        "met": {o: {"n": len(h), "sapma_c": round(sum(h) / len(h), 2), "omh_c": round(sum(abs(x) for x in h) / len(h), 2)}
                for o, h in met_ozet.items()},
        "yayin_kurali": yayin_kurali_olc([k for k in kayitlar.values() if k["istasyon"] in kullan]),
        "istasyon_kalitesi": {"kullanilan": sorted(kullan), "disarida": {i: v["sinif"] for i, v in sorted(siniflar.items()) if i not in kullan and i not in komsu},
                              "komsu_il": sorted(komsu),
                              "ayrinti": "dogrulama/istasyon_kalite.json"},
        "ortak_geceler": ortak_gece_karsilastir(gecerli),
        "pencere": {"olcum": "yerel 18:00 – ertesi 09:00; dört dilimin (18–22, 22–02, 02–06, 06–09) her birinde ölçüm şart",
                    "met": "18:00–09:00 saatlik", "ens": "18:00–09:00, 3 saatlik en düşük (mn2t3)",
                    "gefs": "21:00–09:00, 6 saatlik en düşük (18–21 arası yok; en düşük çoğunlukla sabaha karşı)",
                    "aifs": "21:00, 03:00, 09:00 anlık değerler (sıcak yanlı)",
                    "kural": "yalnız gece penceresi başlamadan alınmış tahmin (pencere_oncesi) ölçülür"},
        "dislanan_pencere_ici": sum(1 for k in kayitlar.values() if k.get("olcum_c") is not None and k.get("pencere_oncesi") is False)})
    # Mikroklima raporu (erken_uyari.mikroklima): yalnız kalite standardından geçen istasyonlar, pencere öncesi ENS
    bilgi = {x["icao"]: {"ad": x["ad"], "il": x["il"]} for x in ayar("metar.json")["istasyonlar"]}
    bilgi.update({"SYN:" + x["wmo"]: {"ad": x["ad"] + " (MGM)", "il": x["il"]} for x in ayar("synop.json")["istasyonlar"]})
    if os.path.exists(yol_t):
        for iid, ist in t.get("istasyonlar", {}).items():
            bilgi["TTB:" + iid] = {"ad": ist.get("ad"), "il": "Mersin", "ilce": "Tarsus"}
    from . import mikroklima
    yaz_json(_yolla(cikti, "dogrulama", "mikroklima.json"), dict(
        mikroklima.hesapla([k for k in gecerli if k["kaynak"] == "ens"], bilgi),
        guncellendi=simdi.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        geriye_donuk="veri/dogrulama/mikroklima.json (main dalı; iki kış, havalimanları)"))
    yaz_json(_yolla(cikti, "dogrulama", "uzun_test.json"), dict(
        uzun_test.hesapla(list(kayitlar.values()), kullan, izi),
        komsu_il=dict(uzun_test.hesapla(list(kayitlar.values()), kullan_komsu, izi),
                      aciklama="Bölge dışındaki komşu il istasyonları (Karaman, Ereğli; yayla). Aynı kural ayrı sınanır; "
                               "sonuçlar Çukurova sayımına eklenmez.", istasyonlar=sorted(komsu)),
        guncellendi=simdi.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")))
    # Sürekli öğrenme (gölge mod): yayındaki tahmine uygulanmaz, yalnız sınanır ve birikir
    from . import ogrenme
    try:
        og = ogrenme.yaz(cikti, gecerli, simdi.astimezone(timezone.utc))
        gunluk("ogrenme: %d çift; karar %s" % (og["cift_sayisi"], {a: v.get("karar") for a, v in og["adaylar"].items() if "karar" in v}))
        bb = bilgi_bankasi.yaz(cikti, gecerli, og, simdi.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"))
        gunluk("bilgi: %s" % bb["sayilar"])
    except Exception as e:  # öğrenme hatası kaydı düşürmez
        gunluk("ogrenme: hata %s" % e)
    eslesen = {ad: len(v) for ad, v in topluluk.items()}
    eslesen["met"] = len(met_k)
    gunluk("kayit: %d kayıt, ölçümle eşleşen: %s" % (len(kayitlar), eslesen))
    return {"kayit": len(kayitlar), "eslesen": eslesen}


def istasyon_kalitesi(cikti, simdi, gozlemler, ttb_gece=None):
    """İstasyon sınıflarını hesaplar ve dogrulama/istasyon_kalite.json'a yazar (standart metniyle birlikte)."""
    metar = {i: v for i, v in gozlemler.items() if not i.startswith("TTB:")}
    konum = {s["icao"]: (s["enlem"], s["boylam"]) for s in ayar("metar.json")["istasyonlar"]}
    konum.update({"SYN:" + s["wmo"]: (s["enlem"], s["boylam"]) for s in ayar("synop.json")["istasyonlar"]})
    for iid, ist in (ttb_gece or {}).get("istasyonlar", {}).items():
        if ist.get("enlem") is not None:
            konum["TTB:" + iid] = (ist["enlem"], ist["boylam"])
    siniflar = kalite.istasyon_siniflari(simdi, metar_gece=metar, ttb_sureklilik=(ttb_gece or {}).get("sureklilik"))
    degerler = {i: {g: v["en_dusuk_c"] for g, v in gz.items() if isinstance(v, dict) and "en_dusuk_c" in v}
                for i, gz in gozlemler.items()}
    yaz_json(_yolla(cikti, "dogrulama", "istasyon_kalite.json"), {
        "guncellendi": simdi.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"),
        "standart": kalite.STANDART, "istasyonlar": siniflar,
        "komsu_farki": kalite.komsu_farki(degerler, konum)[-50:]})
    return siniflar


def _pencere_bas(gece, pencere):
    g = date.fromisoformat(gece)
    return datetime(g.year, g.month, g.day, pencere["baslangic_saat"], tzinfo=TR)


def yayin_kurali_olc(kayitlar):
    """Bültende yayımlanan kuralın kendisi: kalibre ENS olasılığı ≥ %30 → uyarı (yüksek: don ≤ 0 °C, orta: ayaz ≤ 2 °C).
    İstasyon sapması yalnız o geceden önceki ölçümlerden. Her istasyon × gece için pencere öncesi en yeni ENS koşusu."""
    from . import dogrulama, kalibrasyon
    secili = {}
    for k in kayitlar:
        if k["kaynak"] == "ens" and k.get("olcum_c") is not None and k.get("pencere_oncesi"):
            a = (k["istasyon"], k["gece"])
            if a not in secili or k["kosu"] > secili[a]["kosu"]:
                secili[a] = k
    don, ayaz = [], []
    for (ist, gece), k in sorted(secili.items()):
        sapma, _ = kalibrasyon.sapma_bilgiyle(kayitlar, ist, gece, k["uyeler"], k.get("kural"))
        d = kalibrasyon.degerlendir(k["uyeler"], sapma)
        don.append((d["seviye"] == "yuksek", k["olcum_c"] <= 0.0))
        ayaz.append((d["seviye"] in ("yuksek", "orta"), k["olcum_c"] <= 2.0))
    return {"aciklama": "Canlı (ileriye dönük) doğrulama: yayımlanan uyarı ile ertesi sabah ölçülen gece en düşüğü.",
            "don_yuksek_le_0": dogrulama.olay_tablosu(don), "ayaz_orta_ustu_le_2": dogrulama.olay_tablosu(ayaz)}


def ortak_gece_karsilastir(gecerli):
    """Kaynakları aynı istasyon × gece kümesinde karşılaştırır (her kaynağın pencere öncesi en yeni tahmini)."""
    en_yeni = {}
    for k in gecerli:
        a = (k["istasyon"], k["gece"], k["kaynak"])
        if a not in en_yeni or k["kosu"] > en_yeni[a]["kosu"]:
            en_yeni[a] = k
    kaynaklar = sorted({a[2] for a in en_yeni})
    ortak = [(i, g) for (i, g) in {(a[0], a[1]) for a in en_yeni} if all((i, g, s) in en_yeni for s in kaynaklar)]
    sonuc = {"kaynaklar": kaynaklar, "gece_sayisi": len(ortak), "kaynak": {}}
    for s in kaynaklar:
        h = []
        for i, g in ortak:
            k = en_yeni[(i, g, s)]
            h.append((k["tahmin_c"] if s == "met" else k["p50_c"]) - k["olcum_c"])
        if h:
            sonuc["kaynak"][s] = {"sapma_c": round(sum(h) / len(h), 2), "omh_c": round(sum(abs(x) for x in h) / len(h), 2)}
    return sonuc


def topla_lst(cikti, simdi, gunluk):
    """MODIS gece yüzey sıcaklığı: son 8 gün (ürün 1-3 gün gecikmeli), toplanmış geceler atlanır. EARTHDATA_TOKEN gerekir
    (bulut oturumunda ağ vekili ekliyorsa AYAZ_EARTHDATA_VEKIL=1)."""
    from .uydu import lst
    tok = os.environ.get("EARTHDATA_TOKEN")
    if not tok and not os.environ.get("AYAZ_EARTHDATA_VEKIL"):
        gunluk("lst: EARTHDATA_TOKEN yok, atlandı")
        return {"atlandi": "anahtar yok"}
    yol = _yolla(cikti, "uydu", "lst_gece.jsonl")
    onceki = sum(1 for _ in open(yol, encoding="utf-8")) if os.path.exists(yol) else 0
    son = simdi.date() - timedelta(days=1)
    lst.calistir(noktalar(), son - timedelta(days=7), son, yol, gunluk=gunluk,
                 basliklar={"Authorization": "Bearer " + tok} if tok else None)
    yeni = sum(1 for _ in open(yol, encoding="utf-8")) - onceki
    return {"yeni_kayit": yeni}


ISLEV = {"met": topla_met, "lst": topla_lst, "ens": topla_ens, "aifs": topla_aifs, "gefs": topla_gefs, "metar": topla_metar, "synop": topla_synop, "bulten": topla_bulten,
         "kayit": kayit_guncelle}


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
    # Bilgi kirliliğini önle: işini bitirmiş ham tahmin özetleri çalışma dalından silinir (git geçmişinde kalır)
    silinen = budama.tahmin_buda(cikti, simdi)
    if silinen:
        durum["budama"] = {"silinen_tahmin_gunleri": silinen}
        gunluk("budama: %d günlük ham tahmin özeti silindi" % len(silinen))
    yaz_json(_yolla(cikti, "durum.json"), durum)
    from . import saglik
    saglik.gecmise_ekle(cikti, durum)  # durum.json her çalışmada değişir; geçmiş birikir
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
