"""Tarsus Ticaret Borsası akıllı tarım istasyonları (iMetos 3.3, Pessl Instruments / FieldClimate).

Borsanın herkese açık sayfası https://www.tarsustb.org.tr/akilli_tarim.php her istasyonun son ölçümünü sayfanın içinde
(`let allStations = [...]`) yayınlar. Aynı sayfa `?station=<kimlik>` ile açıldığında o istasyonun son 24 saatlik saatlik
serisini de (`let initialHourlyData = {...}`: saatlik ortalama, en düşük, en yüksek hava sıcaklığı) sayfanın içinde verir.
Bu modül yalnız bu sayfayı okur: çalışma başına bir genel okuma ve en çok SERI_ISTEK istasyon sayfası (serisi SERI_SAAT
saatten eskiyse). Sayfanın arka plandaki API uç noktası (akilli_tarim_api.php) çağrılmaz.

Neden seri: genel sayfa yalnız son ölçümü gösterir ve istasyonlar veriyi toplu yükleyebildiği için bazı saatler hiç
görünmeden geçer (16 Aralık 2026: Ali Efendioğlu için 09, 11, 12, 16 saatleri). Seri her saati verir; saatlik en düşük,
saat içindeki ölçümlerin en düşüğü olduğundan gece en düşüğü için anlık değerden daha doğrudur.

`temp_min` alanı saatlik değil, günün en düşüğüdür (16 Aralık'ta 13:00–19:00 arası hep 8,7 °C; serinin 09:00 saatlik en
düşüğü 8,68 °C). Önceki gecenin değerini taşıyabileceği için `gun_en_dusuk_c` adıyla saklanır, gece en düşüğüne girmez.
Sayfanın robots.txt kuralı genel toplayıcılara izin verir (use=reference, ai-train=no); veri yapay zekâ eğitiminde
kullanılmaz, yalnız don tahmininin doğrulanmasında ve kaynak gösterilerek bültende kullanılır.

Kayıt: <cikti>/gozlem/ttb.jsonl (istasyon + ölçüm zamanı tekrarlanmaz), saatlik seri: <cikti>/gozlem/ttb_saatlik.jsonl
(istasyon + saat tekrarlanmaz, ilk okunan değer kalır), gece en düşükleri: <cikti>/gozlem/ttb_gece.json.

Kullanım: python3 -m erken_uyari.ttb --cikti <veri dalı dizini>
"""
import argparse
import json
import math
import os
import re
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone

from . import gozlem
from . import kalite as kalite_std
from .ortak import TR, UA, ayar, yaz_json

URL = "https://www.tarsustb.org.tr/akilli_tarim.php"
KAYNAK = {"ad": "Tarsus Ticaret Borsası akıllı tarım istasyonları (iMetos 3.3, FieldClimate)", "url": URL,
          "kaynak_turu": "olcum", "kullanim": "istasyonun ölçtüğü hava sıcaklığı, nem, yağış, rüzgâr, yaprak ıslaklığı, toprak nemi"}
EN_AZ_GOZLEM = 10  # saatlik okumayla bir gecede 16 okuma olur; Actions zamanlaması kaçırabilir
SERI_ISTEK = 2   # bir çalışmada en çok bu kadar istasyon sayfası; ortalama yük istasyon başına SERI_SAAT'te bir istek
SERI_SAAT = 4    # serinin son saati bundan eskiyse ve istasyon o saatten sonra veri verdiyse yeniden okunur
ALANLAR = {"temp": "sicaklik_c", "temp_min": "gun_en_dusuk_c", "humidity": "nem_yuzde", "wind": "ruzgar_kmsa",
           "rain1h": "yagis_1s_mm", "rain_today": "yagis_bugun_mm", "rain48h": "yagis_48s_mm", "rain7d": "yagis_7g_mm",
           "leaf_wetness": "yaprak_islakligi_dk", "soil_moisture": "toprak_kpa", "solar": "gunes_wm2"}


def sayfa_getir(zaman_asimi=60, istasyon=None):
    url = URL + ("?station=" + urllib.parse.quote(istasyon) if istasyon else "")
    istek = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html"})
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


def saatlik_seri(html, istasyon):
    """İstasyon sayfasındaki saatlik seri → [{id, zaman (TSİ ISO, FieldClimate saat etiketi), sicaklik_ort_c, en_dusuk_c,
    en_yuksek_c}]. Sayfa başka istasyonun serisini verirse ya da seri yoksa boş liste."""
    i = html.find("let initialHourlyData")
    if i < 0:
        return []
    try:
        d, _ = json.JSONDecoder().raw_decode(html[html.index("=", i) + 1:].lstrip())
    except ValueError:
        return []
    if not isinstance(d, dict) or not d.get("success") or d.get("station_id") != istasyon:
        return []
    sicaklik = next((s for s in d.get("sensors") or [] if s.get("name_original") == "HC Air temperature"), None)
    if not sicaklik:
        return []
    v = sicaklik.get("all_values") or {}
    cikti = []
    for j, z in enumerate(d.get("dates") or []):
        try:
            zaman = datetime.strptime(z, "%Y-%m-%d %H:%M:%S").replace(tzinfo=TR)  # sayfa saatleri TSİ
        except (TypeError, ValueError):
            continue
        k = {"id": istasyon, "zaman": zaman.isoformat()}
        for alan, ad in (("avg", "sicaklik_ort_c"), ("min", "en_dusuk_c"), ("max", "en_yuksek_c")):
            dizi = v.get(alan) or []
            if j < len(dizi) and _sayi(dizi[j]) is not None:
                k[ad] = float(dizi[j])
        if k.get("en_dusuk_c") is not None and -30 <= k["en_dusuk_c"] <= 50:
            cikti.append(k)
    return cikti


def seri_kaydet(cikti, satirlar):
    yol = os.path.join(cikti, "gozlem", "ttb_saatlik.jsonl")
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    gorulen = {(r["id"], r["zaman"]) for r in _jsonl(yol)}
    okundu = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
    yeni = [dict(s, okundu=okundu) for s in satirlar if (s["id"], s["zaman"]) not in gorulen]
    with open(yol, "a", encoding="utf-8") as f:
        for s in yeni:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")
    return yol, len(yeni)


def _jsonl(yol):
    if not os.path.exists(yol):
        return []
    cikti = []
    with open(yol, encoding="utf-8") as f:
        for satir in f:
            try:
                r = json.loads(satir)
                r["_z"] = datetime.fromisoformat(r["zaman"])
                cikti.append(r)
            except (ValueError, KeyError):
                continue
    return cikti


def seriler(yol):
    """Saatlik seri kaydı, istasyon başına zamana göre sıralı: {id: [kayıt, ...]}."""
    g = {}
    for r in _jsonl(yol):
        g.setdefault(r["id"], []).append(r)
    for v in g.values():
        v.sort(key=lambda r: r["_z"])
    return g


def seri_sirasi(cihaz, seri_son, simdi, gece_sonu=None):
    """Serisi okunacak istasyonlar, en eskiden başlayarak en çok SERI_ISTEK tane. Bir istasyon, kayıttaki son seri saati
    SERI_SAAT'ten eskiyse ve cihaz o saatten sonra en az SERI_SAAT saatlik yeni veri verdiyse (ya da hiç serisi yoksa)
    okunur; ölçüm vermeyen cihaz için boşuna istek yapılmaz. Gece penceresi bittikten (gece_sonu) sonra serisi o andan
    eski kalan ve o andan sonra veri vermiş istasyon da okunur: sabah doğrulaması tam geceyle yapılsın."""
    from datetime import timedelta
    adaylar = []
    for iid, c in cihaz.items():
        if not c.get("son_veri"):
            continue
        son_veri = datetime.fromisoformat(c["son_veri"])
        son = seri_son.get(iid)
        sabah = gece_sonu is not None and son is not None and son < gece_sonu <= son_veri
        if sabah or son is None or (simdi - son >= timedelta(hours=SERI_SAAT) and son_veri - son >= timedelta(hours=SERI_SAAT)):
            adaylar.append((son or datetime.min.replace(tzinfo=timezone.utc), iid))
    return [iid for _, iid in sorted(adaylar)[:SERI_ISTEK]]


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
    for r in _jsonl(yol):
        g.setdefault(r["id"], []).append(r)
    for v in g.values():
        v.sort(key=lambda r: r["_z"])
    return g


def kalite(liste):
    """Her okumaya kalite işareti koyar (yerinde, `_kalite` listesi): bütün istasyonlar için ortak okuma denetimi
    (erken_uyari.kalite: aralik, sicrama, takili). İşaretli okuma gece en düşüğüne girmez; kayıttan silinmez.
    Günün en düşüğü (gun_en_dusuk_c, eski kayıtlarda saat_en_dusuk_c) denetlenmez, çünkü hiçbir hesapta kullanılmaz."""
    kalite_std.okuma_denetle(liste)
    return liste


def seri_kalite(liste):
    """Saatlik seriye ortak okuma denetimi: saatlik en düşük sıcaklık üzerinden aralık ve sıçrama (serinin nemi yok,
    takılı değer denetimi nemli kaynaklar içindir)."""
    kalite_std.okuma_denetle(liste, sicaklik="en_dusuk_c")
    return liste


KALITE_RED = {"aralik", "sicrama", "takili"}


def gece_okumalari(yol, seri_yol=None):
    """Kalite denetiminden geçen gece okumaları, istasyon başına: anlık okumalar ve saatlik serinin saatlik en
    düşükleri. {id: [(zaman, sıcaklık), ...]}"""
    g = {}
    for iid, liste in okumalar(yol).items() if os.path.exists(yol) else []:
        g.setdefault(iid, []).extend((r["_z"], r["sicaklik_c"]) for r in kalite(liste) if not KALITE_RED & set(r["_kalite"]))
    for iid, liste in seriler(seri_yol).items() if seri_yol else []:
        g.setdefault(iid, []).extend((r["_z"], r["en_dusuk_c"]) for r in seri_kalite(liste) if not KALITE_RED & set(r["_kalite"]))
    return g


def gece_enkucukleri(yol, pencere, seri_yol=None):
    """Kayıtlardan istasyon başına gece en düşüğü (METAR ile aynı gece tanımı ve eksik gece kuralı). Kalite
    denetiminden geçemeyen okumalar kullanılmaz; günün en düşüğü alanı kullanılmaz (önceki geceyi taşıyabilir)."""
    raporlar = [{"icaoId": iid, "obsTime": z.timestamp(), "temp": t}
                for iid, liste in gece_okumalari(yol, seri_yol).items() for z, t in liste]
    return gozlem.gece_enkucukleri(raporlar, pencere, EN_AZ_GOZLEM)


KESINTI_SAAT = 3  # bu kadar saatten uzun ölçümsüz aralık kesinti sayılır (durum "ölçüm gelmiyor" eşiğiyle aynı)


def sureklilik(yol, pencere, simdi, gece_sayisi=7, seri_yol=None):
    """İstasyon başına ölçüm devamlılığı: son ölçümün yaşı, son 24 saatte kaç ayrı saatten ölçüm geldiği (anlık okuma
    ya da saatlik seri), en uzun boşluk ve son gecelerde pencere kapsaması (16 saatlik pencerede kaç saat, dört dilimin
    kaçı, gece sayılır mı). Kesinti ve kapsama, anlık okumalarla saatlik serinin birleşiminden hesaplanır: genel sayfada
    görünmeden geçen saat, seride varsa kesinti sayılmaz."""
    from datetime import timedelta
    sonuc = {}
    gece_ok = gece_okumalari(yol, seri_yol)
    seri = seriler(seri_yol) if seri_yol else {}
    for iid, liste in okumalar(yol).items():
        kalite(liste)
        son = liste[-1]
        birlesik = sorted({z for z, _ in gece_ok.get(iid, [])} | {r["_z"] for r in liste})
        gun24 = [r for r in liste if r["_z"] >= simdi - timedelta(hours=24)]
        zaman24 = [z for z in birlesik if z >= simdi - timedelta(hours=24)]
        saatler24 = {z.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0) for z in zaman24}
        bosluk = 0.0
        onceki = max(simdi - timedelta(hours=24), birlesik[0])  # kayıt başlamadan önceki süre boşluk sayılmaz
        for z in zaman24 + [simdi]:
            bosluk = max(bosluk, (z - onceki).total_seconds() / 3600)
            onceki = z
        geceler = {}
        bugun = simdi.astimezone(TR).date()
        for gun in range(1, gece_sayisi + 1):
            g = bugun - timedelta(days=gun)
            bas = datetime(g.year, g.month, g.day, pencere["baslangic_saat"], tzinfo=TR)
            bit = bas + timedelta(hours=24 - pencere["baslangic_saat"] + pencere["bitis_saat"])
            ic = sorted({z for z, _ in gece_ok.get(iid, []) if bas <= z <= bit})
            if not ic and g < birlesik[0].astimezone(TR).date() - timedelta(days=1):
                continue  # kayıt başlamadan önceki geceler
            dilim = {min(3, int((z - bas).total_seconds() // (4 * 3600))) for z in ic}
            geceler[g.isoformat()] = {"okuma": len(ic), "saat": len({z.replace(minute=0, second=0) for z in ic}),
                                      "beklenen_saat": int((bit - bas).total_seconds() // 3600) + 1,
                                      "dilim": len(dilim), "sayilir": len(ic) >= EN_AZ_GOZLEM and len(dilim) == 4}
        # Kesinti: iki ölçüm arasında (ya da son ölçümden bu yana) KESINTI_SAAT'ten uzun boşluk. Kayıt başından beri.
        kesinti = []
        for a, b in zip(birlesik, birlesik[1:] + [None]):
            saat = ((b or simdi) - a).total_seconds() / 3600
            if saat > KESINTI_SAAT:
                kesinti.append({"baslangic": a.astimezone(TR).isoformat(), "bitis": b.astimezone(TR).isoformat() if b else None,
                                "saat": round(saat, 1)})
        sonuc[iid] = {"ad": son.get("ad"), "son_olcum": son["zaman"], "kesintiler": kesinti[-10:],
                      "kesinti_sayisi": len(kesinti), "ilk_kayit": birlesik[0].astimezone(TR).isoformat(),
                      "seri_son_saat": seri[iid][-1]["zaman"] if seri.get(iid) else None,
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


def calistir(cikti, html=None, simdi=None, seri_getir=None):
    """Bir okuma. html verilmezse sayfa ağdan okunur; seri_getir (istasyon kimliği → istasyon sayfası) verilmezse
    yalnız ağdan okunan çalışmada istasyon sayfaları ağdan alınır (testler ağa çıkmaz)."""
    simdi = simdi or datetime.now(timezone.utc)
    if seri_getir is None and html is None:
        seri_getir = lambda iid: sayfa_getir(istasyon=iid)
    if html is None:
        istasyonlar, html = sayfa_oku()
    else:
        istasyonlar = ayikla(html)
    cihaz = cihaz_bilgisi(html)
    for iid, c in cihaz.items():
        c["teshis"] = teshis(c, simdi)
    yol, yeni = kaydet(cikti, istasyonlar)
    # Saatlik seri: genel sayfada görünmeden geçen saatleri tamamlar. Hata çalışmayı durdurmaz, sonuçta raporlanır.
    seri_yol = os.path.join(cikti, "gozlem", "ttb_saatlik.jsonl")
    seri_son = {i: v[-1]["_z"] for i, v in seriler(seri_yol).items()}
    seri_durum = {"okunan": [], "yeni_saat": 0, "hata": []}
    pencere = ayar("esikler.json")["gece_penceresi"]
    yerel = simdi.astimezone(TR)
    gece_sonu = yerel.replace(hour=pencere["bitis_saat"], minute=0, second=0, microsecond=0)
    if gece_sonu > yerel:
        gece_sonu -= timedelta(days=1)
    for iid in seri_sirasi(cihaz, seri_son, simdi, gece_sonu) if seri_getir else []:
        try:
            satirlar = saatlik_seri(seri_getir(iid), iid)
            _, n = seri_kaydet(cikti, satirlar)
            seri_durum["okunan"].append(iid)
            seri_durum["yeni_saat"] += n
        except Exception as e:  # ağ ya da sayfa yapısı: bir sonraki çalışmada yeniden denenir
            seri_durum["hata"].append("%s: %s" % (iid, ("%s: %s" % (type(e).__name__, e))[:150]))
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
    geceler = gece_enkucukleri(yol, pencere, seri_yol)
    sure = sureklilik(yol, pencere, simdi, seri_yol=seri_yol)
    yaz_json(os.path.join(cikti, "gozlem", "ttb_gece.json"),
             {"kaynak": KAYNAK, "guncelleme": simdi.strftime("%Y-%m-%dT%H:%MZ"), "istasyonlar": ozet,
              "geceler": geceler, "son_olcum": son, "sureklilik": sure, "cihaz": cihaz,
              "olcum_kaynagi": "anlık okumalar (genel sayfa) ve istasyon sayfasının saatlik serisindeki saatlik en düşükler; "
                               "günün en düşüğü alanı (temp_min) kullanılmaz",
              "kalite_kurali": "aralik −20…50 °C, 90 dk'da 6 °C'den büyük sıçrama, 6 okuma takılı değer: gece en düşüğüne girmez"})
    return {"istasyon": len(son), "sayfada_olcumlu": len(istasyonlar), "yeni_kayit": yeni, "seri": seri_durum,
            "gece": sum(len(v) for v in geceler.values()),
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
