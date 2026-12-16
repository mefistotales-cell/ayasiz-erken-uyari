"""Tarsus Ticaret Borsası akıllı tarım istasyonları (iMetos 3.3, Pessl Instruments / FieldClimate).

Borsanın herkese açık sayfası https://www.tarsustb.org.tr/akilli_tarim.php her istasyonun son ölçümünü sayfanın içinde
(`let allStations = [...]`) yayınlar. Bu modül yalnız o sayfayı okur: saatte bir istek, başka uç nokta çağrılmaz.
Sayfanın robots.txt kuralı genel toplayıcılara izin verir (use=reference, ai-train=no); veri yapay zekâ eğitiminde
kullanılmaz, yalnız don tahmininin doğrulanmasında ve kaynak gösterilerek bültende kullanılır.

Kayıt: <cikti>/gozlem/ttb.jsonl (istasyon + ölçüm zamanı tekrarlanmaz), gece en düşükleri: <cikti>/gozlem/ttb_gece.json.

Kullanım: python3 -m erken_uyari.ttb --cikti <veri dalı dizini>
"""
import argparse
import json
import math
import os
import re
import time
import urllib.request
from datetime import datetime, timezone

from . import gozlem
from .ortak import TR, UA, ayar, yaz_json

URL = "https://www.tarsustb.org.tr/akilli_tarim.php"
KAYNAK = {"ad": "Tarsus Ticaret Borsası akıllı tarım istasyonları (iMetos 3.3, FieldClimate)", "url": URL,
          "kaynak_turu": "olcum", "kullanim": "istasyonun ölçtüğü hava sıcaklığı, nem, yağış, rüzgâr, yaprak ıslaklığı, toprak nemi"}
EN_AZ_GOZLEM = 10  # saatlik okumayla bir gecede 16 okuma olur; Actions zamanlaması kaçırabilir
ALANLAR = {"temp": "sicaklik_c", "temp_min": "saat_en_dusuk_c", "humidity": "nem_yuzde", "wind": "ruzgar_kmsa",
           "rain1h": "yagis_1s_mm", "rain_today": "yagis_bugun_mm", "rain48h": "yagis_48s_mm", "rain7d": "yagis_7g_mm",
           "leaf_wetness": "yaprak_islakligi_dk", "soil_moisture": "toprak_kpa", "solar": "gunes_wm2"}


def sayfa_getir(zaman_asimi=60):
    istek = urllib.request.Request(URL, headers={"User-Agent": UA, "Accept": "text/html"})
    with urllib.request.urlopen(istek, timeout=zaman_asimi) as y:
        return y.read().decode("utf-8", errors="replace")


def _sayi(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


def ayikla(html):
    """Sayfadaki istasyon listesi → [{id, ad, enlem, boylam, rakim_m, zaman (TSİ ISO), ölçümler…}]. Boş yuvalar atlanır."""
    m = re.search(r"let\s+allStations\s*=\s*(\[.*?\]);", html, re.S)
    if not m:
        raise ValueError("sayfada istasyon listesi (allStations) bulunamadı")
    cikti = []
    for s in json.loads(m.group(1)):
        if not s.get("id") or s.get("lat") is None or not s.get("max_date"):
            continue
        z = datetime.strptime(s["max_date"], "%Y-%m-%d %H:%M:%S").replace(tzinfo=TR)  # sayfa saatleri TSİ
        k = {"id": s["id"], "ad": s.get("name"), "enlem": s["lat"], "boylam": s["lon"], "rakim_m": s.get("altitude"),
             "zaman": z.isoformat(), "cihaz": s.get("device_name")}
        for a, b in ALANLAR.items():
            k[b] = _sayi(s.get(a))
        if k["sicaklik_c"] is None or not -30 <= k["sicaklik_c"] <= 50:
            continue
        cikti.append(k)
    return cikti


def _km(a, b, c, d):
    return 6371 * 2 * math.asin(math.sqrt(math.sin(math.radians(c - a) / 2) ** 2 + math.cos(math.radians(a)) *
                                          math.cos(math.radians(c)) * math.sin(math.radians(d - b) / 2) ** 2))


def en_yakin_nokta(enlem, boylam, noktalar):
    n = min(noktalar, key=lambda n: _km(enlem, boylam, n["enlem"], n["boylam"]))
    return n["id"], round(_km(enlem, boylam, n["enlem"], n["boylam"]), 1)


def kaydet(cikti, istasyonlar):
    yol = os.path.join(cikti, "gozlem", "ttb.jsonl")
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    gorulen = set()
    if os.path.exists(yol):
        with open(yol, encoding="utf-8") as f:
            for satir in f:
                try:
                    r = json.loads(satir)
                    gorulen.add((r["id"], r["zaman"]))
                except (ValueError, KeyError):
                    continue
    yeni = [s for s in istasyonlar if (s["id"], s["zaman"]) not in gorulen]
    with open(yol, "a", encoding="utf-8") as f:
        for s in yeni:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")
    return yol, len(yeni)


def gece_enkucukleri(yol, pencere):
    """Saatlik kayıtlardan istasyon başına gece en düşüğü (METAR ile aynı gece tanımı ve eksik gece kuralı)."""
    raporlar = []
    with open(yol, encoding="utf-8") as f:
        for satir in f:
            try:
                r = json.loads(satir)
            except ValueError:
                continue
            t = [v for v in (r.get("sicaklik_c"), r.get("saat_en_dusuk_c")) if v is not None]
            if t:
                raporlar.append({"icaoId": r["id"], "obsTime": datetime.fromisoformat(r["zaman"]).timestamp(), "temp": min(t)})
    return gozlem.gece_enkucukleri(raporlar, pencere, EN_AZ_GOZLEM)


def calistir(cikti, html=None, simdi=None):
    simdi = simdi or datetime.now(timezone.utc)
    istasyonlar = ayikla(html if html is not None else sayfa_getir())
    yol, yeni = kaydet(cikti, istasyonlar)
    noktalar = ayar_noktalar()
    ozet = {}
    for s in istasyonlar:
        nid, km = en_yakin_nokta(s["enlem"], s["boylam"], noktalar)
        ozet[s["id"]] = {"ad": s["ad"], "enlem": s["enlem"], "boylam": s["boylam"], "rakim_m": s["rakim_m"],
                         "en_yakin_nokta": nid, "uzaklik_km": km}
    geceler = gece_enkucukleri(yol, ayar("esikler.json")["gece_penceresi"])
    yaz_json(os.path.join(cikti, "gozlem", "ttb_gece.json"),
             {"kaynak": KAYNAK, "guncelleme": simdi.strftime("%Y-%m-%dT%H:%MZ"), "istasyonlar": ozet,
              "geceler": geceler, "son_olcum": {s["id"]: s for s in istasyonlar}})
    return {"istasyon": len(istasyonlar), "yeni_kayit": yeni, "gece": sum(len(v) for v in geceler.values())}


def ayar_noktalar():
    """Bültenin noktaları (ilçe ve köyler) ayaz/config/istasyonlar.json'dadır."""
    kok = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(kok, "ayaz", "config", "istasyonlar.json"), encoding="utf-8") as f:
        return json.load(f)["noktalar"]


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--cikti", required=True)
    a = p.parse_args(argv)
    from . import saglik
    simdi = datetime.now(timezone.utc)
    bas = time.time()
    try:
        sonuc = calistir(a.cikti, simdi=simdi)
        durum = {"durum": "tamam", **sonuc}
    except Exception as e:
        sonuc, durum = None, {"durum": "hata", "hata": ("%s: %s" % (type(e).__name__, e))[:300]}
    durum["sure_sn"] = round(time.time() - bas)
    saglik.gecmise_ekle(a.cikti, {"calisma": simdi.strftime("%Y-%m-%dT%H:%MZ"), "kaynaklar": {"ttb": durum}})
    print(json.dumps(durum, ensure_ascii=False))
    return 0 if sonuc is not None else 1


if __name__ == "__main__":
    raise SystemExit(main())
