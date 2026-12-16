"""Tarsus Ticaret Borsası akıllı tarım istasyonları (iMetos 3.3, Pessl Instruments / FieldClimate).

Borsanın herkese açık sayfası https://www.tarsustb.org.tr/akilli_tarim.php her istasyonun son ölçümünü sayfanın içinde
(`let allStations = [...]`) yayınlar. Bu modül yalnız o sayfayı okur: saatte iki istek (:04 ve :34), başka uç nokta çağrılmaz.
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
from . import kalite as kalite_std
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
        cikti.append({a: v for a, v in k.items() if v is not None})  # boş (null) alan kayda yazılmaz
    return cikti


def cihaz_bilgisi(html):
    """Sayfadaki her istasyonun cihaz bilgisi (sıcaklığı boş olsa da): son veri, son haberleşme, pil ve panel gerilimi."""
    m = re.search(r"let\s+allStations\s*=\s*(\[.*?\]);", html, re.S)
    cikti = {}
    for s in json.loads(m.group(1)) if m else []:
        if not s.get("id"):
            continue
        k = {}
        for alan, ad in (("max_date", "son_veri"), ("last_communication", "son_haberlesme")):
            try:
                k[ad] = datetime.strptime(s[alan], "%Y-%m-%d %H:%M:%S").replace(tzinfo=TR).isoformat()
            except (KeyError, TypeError, ValueError):
                pass
        for alan, ad in (("battery", "pil_mv"), ("solar_panel", "panel_mv")):
            if _sayi(s.get(alan)) is not None:
                k[ad] = s[alan]
        cikti[s["id"]] = k
    return cikti


def teshis(cihaz, simdi):
    """Kesinti türü: cihaz hâlâ haberleşiyorsa sorun algılayıcı ya da kayıttadır; haberleşme de kesikse enerji ya da
    bağlantı. Kaynak sayfanın verdiği zamanlardan çıkarılır; kesin neden ancak yerinde bakımla anlaşılır."""
    def yas(k):
        return (simdi - datetime.fromisoformat(cihaz[k])).total_seconds() / 3600 if cihaz.get(k) else None
    v, h = yas("son_veri"), yas("son_haberlesme")
    if v is not None and v <= KESINTI_SAAT:
        return "tamam"
    if h is not None and h <= KESINTI_SAAT:
        return "cihaz haberleşiyor, ölçüm gelmiyor: algılayıcı ya da kayıt sorunu olası"
    return "cihaz haberleşmiyor: enerji (pil, panel) ya da bağlantı kesintisi olası, yerinde bakım gerekir"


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
    okundu = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    yeni = [dict(s, okundu=okundu) for s in yeni]
    with open(yol, "a", encoding="utf-8") as f:
        for s in yeni:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")
    return yol, len(yeni)


def okumalar(yol):
    """Kayıttaki okumalar, istasyon başına zamana göre sıralı: {id: [kayıt, ...]}."""
    g = {}
    with open(yol, encoding="utf-8") as f:
        for satir in f:
            try:
                r = json.loads(satir)
                r["_z"] = datetime.fromisoformat(r["zaman"])
            except (ValueError, KeyError):
                continue
            g.setdefault(r["id"], []).append(r)
    for v in g.values():
        v.sort(key=lambda r: r["_z"])
    return g


def kalite(liste):
    """Her okumaya kalite işareti koyar (yerinde, `_kalite` listesi). Okuma denetimi bütün istasyonlar için ortaktır
    (erken_uyari.kalite: aralik, sicrama, takili); iMetos'a özgü ek denetim:
    - saat_min: saatlik en düşük, anlık sıcaklıktan 5 °C'den fazla düşük (tek okuma hatası).
    İşaretli okuma gece en düşüğüne girmez; kayıttan silinmez."""
    kalite_std.okuma_denetle(liste)
    for r in liste:
        m, t = r.get("saat_en_dusuk_c"), r.get("sicaklik_c")
        if m is not None and t is not None and t - m > 5:
            r["_kalite"].append("saat_min")
    return liste


def gece_enkucukleri(yol, pencere):
    """Saatlik kayıtlardan istasyon başına gece en düşüğü (METAR ile aynı gece tanımı ve eksik gece kuralı).
    Kalite denetiminden geçemeyen okumalar kullanılmaz; saatlik en düşük yalnız kendi işareti yoksa kullanılır."""
    raporlar = []
    for liste in okumalar(yol).values():
        for r in kalite(liste):
            if {"aralik", "sicrama", "takili"} & set(r["_kalite"]):
                continue
            t = [r["sicaklik_c"]] + ([r["saat_en_dusuk_c"]] if r.get("saat_en_dusuk_c") is not None and "saat_min" not in r["_kalite"] else [])
            raporlar.append({"icaoId": r["id"], "obsTime": r["_z"].timestamp(), "temp": min(t)})
    return gozlem.gece_enkucukleri(raporlar, pencere, EN_AZ_GOZLEM)


KESINTI_SAAT = 3  # bu kadar saatten uzun ölçümsüz aralık kesinti sayılır (durum "ölçüm gelmiyor" eşiğiyle aynı)


def sureklilik(yol, pencere, simdi, gece_sayisi=7):
    """İstasyon başına ölçüm devamlılığı: son ölçümün yaşı, son 24 saatte kaç ayrı saatten ölçüm geldiği, en uzun boşluk
    ve son gecelerde pencere kapsaması (16 saatlik pencerede kaç saat, dört dilimin kaçı, gece sayılır mı)."""
    from datetime import timedelta
    sonuc = {}
    for iid, liste in okumalar(yol).items():
        kalite(liste)
        son = liste[-1]
        gun24 = [r for r in liste if r["_z"] >= simdi - timedelta(hours=24)]
        saatler24 = {r["_z"].astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0) for r in gun24}
        bosluk = 0.0
        onceki = max(simdi - timedelta(hours=24), liste[0]["_z"])  # kayıt başlamadan önceki süre boşluk sayılmaz
        for r in gun24 + [{"_z": simdi}]:
            bosluk = max(bosluk, (r["_z"] - onceki).total_seconds() / 3600)
            onceki = r["_z"]
        geceler = {}
        bugun = simdi.astimezone(TR).date()
        for gun in range(1, gece_sayisi + 1):
            g = bugun - timedelta(days=gun)
            bas = datetime(g.year, g.month, g.day, pencere["baslangic_saat"], tzinfo=TR)
            bit = bas + timedelta(hours=24 - pencere["baslangic_saat"] + pencere["bitis_saat"])
            ic = [r for r in liste if bas <= r["_z"] <= bit and not ({"aralik", "sicrama", "takili"} & set(r["_kalite"]))]
            if not ic and g < liste[0]["_z"].astimezone(TR).date() - timedelta(days=1):
                continue  # kayıt başlamadan önceki geceler
            dilim = {min(3, int((r["_z"] - bas).total_seconds() // (4 * 3600))) for r in ic}
            geceler[g.isoformat()] = {"okuma": len(ic), "saat": len({r["_z"].replace(minute=0, second=0) for r in ic}),
                                      "beklenen_saat": int((bit - bas).total_seconds() // 3600) + 1,
                                      "dilim": len(dilim), "sayilir": len(ic) >= EN_AZ_GOZLEM and len(dilim) == 4}
        # Kesinti: iki ölçüm arasında (ya da son ölçümden bu yana) KESINTI_SAAT'ten uzun boşluk. Kayıt başından beri.
        kesinti = []
        for a, b in zip(liste, liste[1:] + [None]):
            bit = b["_z"] if b else simdi
            saat = (bit - a["_z"]).total_seconds() / 3600
            if saat > KESINTI_SAAT:
                kesinti.append({"baslangic": a["zaman"], "bitis": b["zaman"] if b else None, "saat": round(saat, 1)})
        sonuc[iid] = {"ad": son.get("ad"), "son_olcum": son["zaman"], "kesintiler": kesinti[-10:],
                      "kesinti_sayisi": len(kesinti), "ilk_kayit": liste[0]["zaman"],
                      "son_olcum_yas_dk": round((simdi - son["_z"]).total_seconds() / 60),
                      "son_24s_saat": len(saatler24), "son_24s_en_uzun_bosluk_saat": round(bosluk, 1),
                      "kalite_isaretli_24s": sum(1 for r in gun24 if r["_kalite"]),
                      "geceler": geceler,
                      "durum": "tamam" if (simdi - son["_z"]).total_seconds() <= KESINTI_SAAT * 3600 else "ölçüm gelmiyor"}
    return sonuc


YENIDEN_DENE, BEKLE_SN = 2, 90


def sayfa_oku(bekle=time.sleep):
    """Sayfa istasyonların sıcaklığını geçici olarak null verebilir (saat başı yükleme anı). Hiç ölçüm yoksa
    BEKLE_SN saniye arayla YENIDEN_DENE kez daha okunur; ölçümü olan okuma yoksa en son okuma döner."""
    html = sayfa_getir()
    istasyonlar = ayikla(html)
    for _ in range(YENIDEN_DENE):
        if istasyonlar:
            break
        bekle(BEKLE_SN)
        html = sayfa_getir()
        istasyonlar = ayikla(html)
    return istasyonlar, html


def calistir(cikti, html=None, simdi=None):
    simdi = simdi or datetime.now(timezone.utc)
    if html is None:
        istasyonlar, html = sayfa_oku()
    else:
        istasyonlar = ayikla(html)
    cihaz = cihaz_bilgisi(html)
    for iid, c in cihaz.items():
        c["teshis"] = teshis(c, simdi)
    yol, yeni = kaydet(cikti, istasyonlar)
    noktalar = ayar_noktalar()
    # Sayfa bir istasyonu o an boş (sıcaklık null) verirse istasyon listeden düşmesin: kayıttaki son okuması kullanılır.
    # Yoksa eşleştirme o çalışmada TTB istasyonunu hiç görmez.
    son = {i: {k: v for k, v in r[-1].items() if k != "_z"} for i, r in okumalar(yol).items()} if os.path.exists(yol) else {}
    son.update({s["id"]: s for s in istasyonlar})
    ozet = {}
    for s in son.values():
        nid, km = en_yakin_nokta(s["enlem"], s["boylam"], noktalar)
        ozet[s["id"]] = {"ad": s.get("ad"), "enlem": s["enlem"], "boylam": s["boylam"], "rakim_m": s.get("rakim_m"),
                         "en_yakin_nokta": nid, "uzaklik_km": km}
    pencere = ayar("esikler.json")["gece_penceresi"]
    geceler = gece_enkucukleri(yol, pencere)
    sure = sureklilik(yol, pencere, simdi)
    yaz_json(os.path.join(cikti, "gozlem", "ttb_gece.json"),
             {"kaynak": KAYNAK, "guncelleme": simdi.strftime("%Y-%m-%dT%H:%MZ"), "istasyonlar": ozet,
              "geceler": geceler, "son_olcum": son, "sureklilik": sure, "cihaz": cihaz,
              "kalite_kurali": "aralik −20…50 °C, 90 dk'da 6 °C'den büyük sıçrama, 6 okuma takılı değer: gece en düşüğüne girmez"})
    return {"istasyon": len(son), "sayfada_olcumlu": len(istasyonlar), "yeni_kayit": yeni, "gece": sum(len(v) for v in geceler.values()),
            "olcum_gelmeyen": sorted(i for i, v in sure.items() if v["durum"] != "tamam")}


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
    saglik.gecmise_ekle(a.cikti, {"calisma": simdi.strftime("%Y-%m-%dT%H:%MZ"), "kaynaklar": {"ttb": durum}}, saglik.TTB_GECMIS)
    print(json.dumps(durum, ensure_ascii=False))
    return 0 if sonuc is not None else 1


if __name__ == "__main__":
    raise SystemExit(main())
