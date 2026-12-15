"""Bülten için kalibre topluluk (ECMWF ENS) don olasılığı.

Veri `erken_uyari.toplayici`nın yazdığı dizinden (GitHub'da `veri` dalı) okunur: en son `tahmin/<gün>/<HH>Z-ens.json`
ve istasyon sapması için `dogrulama/kayit.jsonl`. Seviye kuralı (config/kalibrasyon.json): 0 °C altı olasılığı ≥ %30
→ yüksek; 2 °C altı olasılığı ≥ %30 → orta; değilse düşük. Veri yoksa ya da 48 saatten eskiyse bülten MET Norway
sıcaklığına göre seviye vermeyi sürdürür (`seviye_kaynagi: "met"`).
"""
import glob
import json
import os
from datetime import datetime, timezone

from erken_uyari import kalibrasyon
from erken_uyari.ortak import ayar as eu_ayar

EN_ESKI_SAAT = 48


def yukle(dizin, simdi):
    """{"kosu", "noktalar", "kayitlar"} ya da None (dosya yok / eski)."""
    if not dizin or not os.path.isdir(dizin):
        return None
    dosyalar = sorted(glob.glob(os.path.join(dizin, "tahmin", "*", "*Z-ens.json")))
    if not dosyalar:
        return None
    with open(dosyalar[-1], encoding="utf-8") as f:
        d = json.load(f)
    kosu = datetime.strptime(d["kosu"], "%Y-%m-%dT%HZ").replace(tzinfo=timezone.utc)
    if (simdi.astimezone(timezone.utc) - kosu).total_seconds() / 3600 > EN_ESKI_SAAT:
        return None
    kayitlar = []
    yol = os.path.join(dizin, "dogrulama", "kayit.jsonl")
    if os.path.exists(yol):
        with open(yol, encoding="utf-8") as f:
            kayitlar = [json.loads(s) for s in f if s.strip()]
    return {"kosu": d["kosu"], "noktalar": d["noktalar"], "kayitlar": kayitlar}


def nokta_istasyon():
    """Ayaz nokta kimliği → bağlı METAR istasyonu (config/metar.json `noktalar`)."""
    return {n: s["icao"] for s in eu_ayar("metar.json")["istasyonlar"] for n in s.get("noktalar", [])}


def uygula(noktalar, veri, ayarlar=None):
    """Her noktanın don gecelerine `ens` alanı ekler ve seviyeyi kalibre kurala göre verir. Eklenen gece sayısı döner."""
    a = ayarlar or eu_ayar("kalibrasyon.json")
    bag = nokta_istasyon()
    sayi = 0
    for n in noktalar:
        don = n.get("don")
        if not don or not veri:
            continue
        en = veri["noktalar"].get(n["id"], {})
        for g in don["geceler"]:
            e = en.get(g["gece"])
            g["seviye_met"] = g["seviye"]
            if not e or not e.get("uyeler"):
                g["seviye_kaynagi"] = "met"
                continue
            ist = bag.get(n["id"])
            sapma = kalibrasyon.istasyon_sapmasi(veri["kayitlar"], ist, g["gece"], a) if ist else None
            k = kalibrasyon.degerlendir(e["uyeler"], sapma, a)
            k.update({"kosu": veri["kosu"], "uye_sayisi": len(e["uyeler"]), "istasyon": ist})
            g["ens"] = k
            g["seviye"] = k["seviye"]
            g["seviye_kaynagi"] = "ens_kalibre"
            sayi += 1
        don["en_kotu"] = en_kotu(don["geceler"])
    return sayi


SIRA = {"yuksek": 3, "orta": 2, "dusuk": 1, "veri_yok": 0}


def en_kotu(geceler):
    """En riskli gece: önce seviye, sonra don olasılığı, sonra en düşük sıcaklık."""
    if not geceler:
        return None
    return max(geceler, key=lambda g: (SIRA.get(g["seviye"], 0), (g.get("ens") or {}).get("don_olasilik_yuzde", -1),
                                        -g["en_dusuk_c"]))
