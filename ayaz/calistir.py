"""Ayaz bülteni: tüm noktalar için don ve kuraklık hesaplar, <veri>/cikti/gunluk.json yazar.

Kullanım: python3 -E -s -B -m ayaz.calistir [--veri /var/lib/ayaz] [--topluluk <veri dalı dizini>]

--topluluk verilirse (ya da AYAZ_TOPLULUK) don seviyesi kalibre ECMWF ENS olasılığına göre verilir (ayaz/topluluk.py).
"""
import argparse
import json
import os
import sys
from datetime import date, datetime, timedelta, timezone

from . import don, kuraklik, topluluk
from .ortak import TR, ayar, yaz_json

SEVIYE_SIRA = {"yuksek": 3, "orta": 2, "dusuk": 1, "veri_yok": 0}
KAYNAKLAR = [
    {"ad": "MET Norway Locationforecast 2.0", "url": "https://api.met.no/", "lisans": "CC BY 4.0",
     "kullanim": "sıcaklık, bağıl nem, bulut, rüzgâr ve 7 günlük yağış tahmini"},
    {"ad": "NASA LaRC POWER Project (günlük, AG topluluğu)", "url": "https://power.larc.nasa.gov/",
     "lisans": "kamuya açık, atıf ile", "kullanim": "günlük en yüksek/en düşük sıcaklık ve yağış, 2001–2025 iklim dağılımı"},
    {"ad": "FAO-56 (Allen ve ark. 1998), Hargreaves denklemi", "url": "https://www.fao.org/4/x0490e/x0490e00.htm",
     "lisans": "yöntem", "kullanim": "referans evapotranspirasyon"},
]
ENS_KAYNAK = {"ad": "ECMWF IFS topluluk tahmini (ENS, açık veri)", "url": "https://www.ecmwf.int/en/forecasts/datasets/open-data",
              "lisans": "CC BY 4.0", "kullanim": "gece en düşük sıcaklığın 50 senaryosu; kalibre don olasılığı (2 kış geriye dönük testle ayarlandı)"}
METAR_KAYNAK = {"ad": "Havalimanı gözlemleri (METAR; Iowa Environmental Mesonet ve aviationweather.gov)",
                "url": "https://mesonet.agron.iastate.edu/", "lisans": "kamuya açık",
                "kullanim": "gerçekleşen gece en düşük sıcaklığı; tahmin sapmasının ölçümü"}
UYARI_NOTU = ("Bu bülten model tahminine ve uydu/yeniden analiz verisine dayanır; tarladaki ölçümün yerini tutmaz. "
              "Don seviyesi 2 metredeki hava sıcaklığı içindir, bitki seviyesi daha soğuk olabilir. Topluluk verisi varken seviye "
              "olasılığa göredir: 0 °C altı olasılığı %30 ve üstü yüksek, 2 °C altı olasılığı %30 ve üstü orta. Bu kural iki kışlık "
              "geriye dönük testte donların yaklaşık 10'da 7'sini yakaladı; uyarıların yaklaşık 10'da 4'ü boş çıktı. "
              "Kuraklık seviyesi son 30 günün su açığının 2001–2025 aynı dönemine göre yüzdeliğidir (75 ve 90 sınırları "
              "modelleme seçimidir); resmî kuraklık ilanı değildir. NASA POWER yaklaşık 50 km'lik ızgara kullanır; "
              "yakın ilçeler (örneğin Adana ile Ceyhan) aynı kuraklık değerini alabilir.")


def nokta_hesapla(ist, esikler, simdi, iklim_dizini, hatalar, hucre_onbellek=None):
    hucre_onbellek = {} if hucre_onbellek is None else hucre_onbellek
    sonuc = {k: ist.get(k) for k in ("id", "ad", "il", "ilce", "tur", "enlem", "boylam")}
    try:
        met = don.met_getir(ist)
        geceler = don.geceler(met, esikler, simdi=simdi)
        sonuc["don"] = {"geceler": geceler,
                        "en_kotu": min(geceler, key=lambda g: g["en_dusuk_c"]) if geceler else None}
        sonuc["yagis_7g_mm"] = don.yagis_toplami(met)
        sonuc["anlik"] = don.anlik(met)
        sonuc["gunler"] = don.gunler(met)
    except Exception as e:  # bir noktanın hatası bülteni durdurmaz
        hatalar.append({"nokta": ist["id"], "modul": "don", "hata": f"{type(e).__name__}: {e}"[:300]})
        sonuc["don"] = None
    h = kuraklik.hucre(ist["enlem"], ist["boylam"])
    sonuc["kuraklik_hucre"] = h["id"]
    if h["id"] not in hucre_onbellek:  # kuraklık hücre başına bir kez, hücre merkezinde hesaplanır
        try:
            bugun = simdi.date()
            guncel = kuraklik.gunluk_tablo(kuraklik.power_getir(h, bugun - timedelta(days=45), bugun))
            iklim = kuraklik.iklim_tablosu(h, iklim_dizini)
            hucre_onbellek[h["id"]] = kuraklik.degerlendir(guncel, iklim, h["enlem"])
        except Exception as e:
            hatalar.append({"nokta": ist["id"], "modul": "kuraklik", "hata": f"{type(e).__name__}: {e}"[:300]})
            hucre_onbellek[h["id"]] = None
    k = hucre_onbellek[h["id"]]
    sonuc["kuraklik"] = dict(k, bolge=h["id"]) if k else None
    return sonuc


def _c(v):
    """Türkçe ondalık: -1.3 → −1,3"""
    return f"{v:.1f}".replace(".", ",").replace("-", "−")


def _gun_adi(iso):
    gunler = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
    aylar = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
    g = date.fromisoformat(iso)
    return f"{g.day} {aylar[g.month - 1]} {gunler[g.weekday()]}"


KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _oku(yol):
    try:
        with open(os.path.join(KOK, yol), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None


def yerel_baglam(noktalar):
    """Uydu katmanları (DEM, WorldCover, MODIS gece yüzey sıcaklığı) noktaya yalnız BİLGİ olarak eklenir.
    Testte uydu yerel farkı model hatasını açıklamadı (|r| ≤ 0,25), bu yüzden don sayılarını değiştirmez."""
    statik = (_oku("config/statik/noktalar.json") or {}).get("noktalar") or {}
    lst = (_oku("veri/uydu/lst_ozet.json") or {}).get("noktalar") or {}
    for n in noktalar:
        st, l = statik.get(n["id"]), lst.get(n["id"])
        if not st and not l:
            continue
        b = {"kaynak_turu": "uydu", "etki": "bilgi; tahmini değiştirmez"}
        if st:
            b.update(rakim_m=st["arazi"]["rakim_m"], cukur_m=st["arazi"]["tpi_2km_m"], ortu=st["ortu"]["noktada"])
        if l and l.get("soguk_gece", 0) >= 20:
            b.update(soguk_gece_yuzey_farki_c=l["soguk_gece_yerel_fark_ort_c"], soguk_gece_sayisi=l["soguk_gece"])
        n["yerel_baglam"] = b


TTB_KAYNAK = {"ad": "Tarsus Ticaret Borsası akıllı tarım istasyonları (iMetos 3.3)",
              "url": "https://www.tarsustb.org.tr/akilli_tarim.php", "lisans": "kaynak gösterilerek",
              "kullanim": "Tarsus'taki 6 istasyonun ölçtüğü sıcaklık, nem, yağış ve rüzgâr; tahmini doğrulamak için gece en düşüğü"}
OLCUM_UZAKLIK_KM = 5.0  # istasyon bu mesafeden yakın noktaya "yakındaki ölçüm" olarak bağlanır


def yerel_olcum(noktalar, topluluk_dizini, simdi):
    """Tarsus TB istasyonlarının son ölçümünü ve son gece en düşüğünü en yakın noktaya ekler (kaynak_turu: olcum).
    Tahmin sayılarını değiştirmez; yan yana gösterilir."""
    if not topluluk_dizini:
        return 0
    yol = os.path.join(topluluk_dizini, "gozlem", "ttb_gece.json")
    if not os.path.exists(yol):
        return 0
    with open(yol, encoding="utf-8") as f:
        d = json.load(f)
    nokta = {n["id"]: n for n in noktalar}
    sayi = 0
    for iid, ist in d.get("istasyonlar", {}).items():
        n = nokta.get(ist.get("en_yakin_nokta"))
        son = d.get("son_olcum", {}).get(iid)
        if not n or not son or ist.get("uzaklik_km", 99) > OLCUM_UZAKLIK_KM:
            continue
        yas = (simdi - datetime.fromisoformat(son["zaman"])).total_seconds() / 3600
        geceler = d.get("geceler", {}).get(iid, {})
        gece = max(geceler) if geceler else None
        o = {"kaynak_turu": "olcum", "istasyon": ist.get("ad"), "uzaklik_km": ist["uzaklik_km"], "rakim_m": ist.get("rakim_m"),
             "son_zaman": son["zaman"], "olcum_geliyor": yas <= 3,
             "son": ({k: son[k] for k in ("zaman", "sicaklik_c", "nem_yuzde", "ruzgar_kmsa", "yagis_bugun_mm",
                                         "yaprak_islakligi_dk", "toprak_kpa") if son.get(k) is not None} if yas <= 3 else None),
             "son_gece": dict(geceler[gece], gece=gece) if gece else None}
        # Boş (null) alan bültene yazılmaz: sayfa eksik alanı "yok" sayar
        n.setdefault("olcum", []).append({k: v for k, v in o.items() if v is not None})
        sayi += 1
    return sayi


def istasyon_durumu(topluluk_dizini, simdi):
    """Tarsus TB istasyonlarının her biri için son ölçüm zamanı, yaşı ve süreklilik (bültende ayrı liste).
    Veri gozlem/ttb_gece.json'daki "sureklilik" bölümünden gelir; istasyon kesintisi burada görünür, gizlenmez."""
    if not topluluk_dizini:
        return None
    yol = os.path.join(topluluk_dizini, "gozlem", "ttb_gece.json")
    if not os.path.exists(yol):
        return None
    with open(yol, encoding="utf-8") as f:
        d = json.load(f)
    liste = []
    for iid, s in sorted((d.get("sureklilik") or {}).items(), key=lambda x: x[1].get("ad") or x[0]):
        yas = (simdi - datetime.fromisoformat(s["son_olcum"])).total_seconds() / 3600
        k = [x for x in s.get("kesintiler", []) if x.get("bitis") is None]
        liste.append({"id": iid, "ad": s.get("ad"), "son_olcum": s["son_olcum"], "yas_saat": round(yas, 1),
                      "durum": "tamam" if yas <= 3 else "ölçüm gelmiyor",
                      "son_24s_saat": s.get("son_24s_saat"), "en_uzun_bosluk_saat": s.get("son_24s_en_uzun_bosluk_saat"),
                      "kesinti_sayisi": s.get("kesinti_sayisi", 0), "suren_kesinti_baslangic": k[0]["baslangic"] if k else None})
        c = (d.get("cihaz") or {}).get(iid) or {}
        liste[-1].update({a: c[a] for a in ("teshis", "son_haberlesme", "pil_mv") if c.get(a) is not None})
        liste[-1] = {a: v for a, v in liste[-1].items() if v is not None}
    return {"kaynak": TTB_KAYNAK["url"], "guncelleme": d.get("guncelleme"), "istasyonlar": liste}


def kuraklik_bolgeleri(noktalar):
    """Kuraklık bölgesi = NASA POWER hücresi (~50 km). Köy ve ilçeler kendi kuraklık değerini almaz, hücreye bağlanır."""
    gruplar = {}
    for n in noktalar:
        if n.get("kuraklik_hucre"):
            gruplar.setdefault(n["kuraklik_hucre"], []).append(n)
    bolgeler = []
    for hid, uyeler in gruplar.items():
        k = next((n["kuraklik"] for n in uyeler if n.get("kuraklik")), None)
        h = kuraklik.hucre(uyeler[0]["enlem"], uyeler[0]["boylam"])
        bolgeler.append({"id": hid, "enlem": h["enlem"], "boylam": h["boylam"], "cozunurluk": kuraklik.COZUNURLUK,
                         "iller": list(dict.fromkeys(n["il"] for n in uyeler)),
                         "ilceler": list(dict.fromkeys(n.get("ilce") or n["ad"] for n in uyeler)),
                         "noktalar": [n["id"] for n in uyeler],
                         "kuraklik": {x: v for x, v in k.items() if x != "bolge"} if k else None})
    return sorted(bolgeler, key=lambda b: (-SEVIYE_SIRA.get((b["kuraklik"] or {}).get("seviye", "veri_yok"), 0), b["iller"][0]))


def _risk(n):
    k = n["don"]["en_kotu"]
    return (topluluk.SIRA.get(k["seviye"], 0), (k.get("ens") or {}).get("don_olasilik_yuzde", -1), -k["en_dusuk_c"])


def ozet(noktalar):
    """Yalnız hesaplanmış değerlerden kısa özet cümleleri kurar."""
    donlu = [n for n in noktalar if n.get("don") and n["don"]["en_kotu"]]
    # Aynı ilçedeki köyler tek satırda: ilçenin en soğuk noktası yazılır.
    ilce_en = {}
    for n in donlu:
        anahtar = (n.get("il"), n.get("ilce") or n["ad"])
        if anahtar not in ilce_en or _risk(n) > _risk(ilce_en[anahtar]):
            ilce_en[anahtar] = n

    def etiket(n):
        return f"{n['ilce']} ({n['ad']})" if n.get("tur") == "koy" and n.get("ilce") else n["ad"]

    def risk_anahtar(n):
        k = n["don"]["en_kotu"]
        return (-topluluk.SIRA.get(k["seviye"], 0), -(k.get("ens") or {}).get("don_olasilik_yuzde", -1), k["en_dusuk_c"])

    riskli = sorted((n for n in ilce_en.values() if n["don"]["en_kotu"]["seviye"] != "dusuk"), key=risk_anahtar)
    if not donlu:
        don_cumle = "Don tahmini bu çalışmada alınamadı."
    elif not riskli:
        en_soguk = min(donlu, key=lambda n: n["don"]["en_kotu"]["en_dusuk_c"])
        k = en_soguk["don"]["en_kotu"]
        don_cumle = (f"Önümüzdeki 5 gecede bölgede don beklenmiyor. En soğuk gece {etiket(en_soguk)}: "
                     f"{_gun_adi(k['gece'])} gecesi {_c(k['en_dusuk_c'])} °C.")
    else:
        def parca(n):
            k = n["don"]["en_kotu"]
            if k.get("ens"):
                return f"{etiket(n)} don ihtimali %{k['ens']['don_olasilik_yuzde']} ({_gun_adi(k['gece'])} gecesi)"
            return f"{etiket(n)} {_c(k['en_dusuk_c'])} °C ({_gun_adi(k['gece'])} gecesi)"
        parcalar = [parca(n) for n in riskli[:5]]
        don_cumle = "Don riski olan yerler: " + ", ".join(parcalar) + "."
    kur = [n for n in noktalar if n.get("kuraklik") and n["kuraklik"].get("seviye") not in (None, "veri_yok")]
    if not kur:
        kur_cumle = "Kuraklık göstergesi bu çalışmada hesaplanamadı."
    else:
        yuksek = list(dict.fromkeys(n.get("ilce") or n["ad"] for n in kur if n["kuraklik"]["seviye"] == "yuksek"))
        orta = [a for a in dict.fromkeys(n.get("ilce") or n["ad"] for n in kur if n["kuraklik"]["seviye"] == "orta") if a not in yuksek]
        if not yuksek and not orta:
            kur_cumle = "Son 30 günün su açığı bütün noktalarda 2001–2025 aynı dönemin olağan aralığında."
        else:
            kur_cumle = "Son 30 günde su açığı olağanın üstünde: " + ", ".join(
                [f"{a} (yüksek)" for a in yuksek] + [f"{a} (orta)" for a in orta]) + "."
    return {"don": don_cumle, "kuraklik": kur_cumle}


MIKROKLIMA = os.path.join(os.path.dirname(__file__), "..", "veri", "dogrulama", "mikroklima.json")


def mikroklima_ozet(yol=MIKROKLIMA):
    """Geriye dönük ölçüm-model farkı (rapor; tahmin sayısını değiştirmez). Yalnız güven aralığı olan istasyonlar."""
    if not os.path.exists(yol):
        return None
    with open(yol, encoding="utf-8") as f:
        m = json.load(f)
    ist = []
    for i, v in m.get("istasyonlar", {}).items():
        t, s = v.get("tum_geceler", {}), v.get("soguk_geceler", {})
        if "ga95_c" not in t:
            continue
        ist.append({"istasyon": i, "ad": v.get("ad"), "il": v.get("il"), "fark_c": t["ortalama_c"], "ga95_c": t["ga95_c"], "n": t["n"],
                    "soguk_fark_c": s.get("ortalama_c") if "ga95_c" in s else None, "soguk_ga95_c": s.get("ga95_c"), "soguk_n": s.get("n")})
    return {"aciklama": m.get("aciklama"), "soguk_gece_kosulu": m.get("soguk_gece_kosulu"), "donem": m.get("donem"),
            "istasyonlar": sorted(ist, key=lambda x: x["fark_c"])} if ist else None


def bilgi_ozet(dizin):
    """Ayaz'ın bilgi bankası (erken_uyari.bilgi): bulgular ve durumları; sayfada "Ayaz'ın öğrendikleri"."""
    y = os.path.join(dizin, "dogrulama", "bilgi.json") if dizin else None
    if not y or not os.path.exists(y):
        return None
    from erken_uyari import bilgi
    with open(y, encoding="utf-8") as f:
        d = json.load(f)
    return {"guncellendi": d.get("guncellendi"), "sayilar": d.get("sayilar"), "gereken_gece": bilgi.EN_AZ_SINAMA,
            "bulgular": [{"id": b["id"], "ifade": b["ifade"], "durum": b["durum"], "kesif_n": b["kesif"]["n"],
                          "sinama_n": (b.get("sinama") or {}).get("n", 0), "sinama_etki_c": (b.get("sinama") or {}).get("etki_c")}
                         for b in d.get("bulgular", [])]}


def uyari_turleri(noktalar, esikler):
    """Her geceye üç ayrı uyarı yazar (g["turler"]); seviye ve tahmin sayıları değişmez.
    don: 0 °C altı, ayaz: 2 °C altı (açık-sakin işaretiyle), bitki: kaynaklı ürün eşiği ve süresi (config urun_esikleri)."""
    esik = esikler.get("uyari_turleri", {}).get("ihtimal_esigi_yuzde", 30)
    urunler = esikler.get("urun_esikleri", [])
    for n in noktalar:
        for g in (n.get("don") or {}).get("geceler", []):
            en = g.get("ens")
            if en:
                don = {"ihtimal_yuzde": en["don_olasilik_yuzde"], "uyari": en["don_olasilik_yuzde"] >= esik, "kaynak": "ens_kalibre"}
                ayaz = {"ihtimal_yuzde": en["ayaz_olasilik_yuzde"], "uyari": en["ayaz_olasilik_yuzde"] >= esik, "kaynak": "ens_kalibre"}
            else:
                don = {"ihtimal_yuzde": None, "uyari": g["en_dusuk_c"] <= 0.0, "kaynak": "met"}
                ayaz = {"ihtimal_yuzde": None, "uyari": g["en_dusuk_c"] <= 2.0, "kaynak": "met"}
            ayaz["acik_sakin"] = bool(g.get("acik_sakin"))
            bitki = []
            for u in urunler:
                saat = (g.get("urun_saat") or {}).get(u["id"])
                if saat:
                    bitki.append({"id": u["id"], "ad": u["ad"], "esik_c": u["sicaklik_c"], "sure_saat": u["sure_saat"],
                                  "tahmin_saat": saat, "uyari": saat >= u["sure_saat"], "kaynak": "met_saatlik", "dayanak": u["kaynak"]})
            g["turler"] = {"don": don, "ayaz": ayaz, "bitki": bitki}


def kaynak_yasi(tv, simdi):
    """Bültene giren topluluk koşusunun yaşı (saat). Eşik aşılırsa topluluk hiç kullanılmaz (topluluk.EN_ESKI_SAAT)."""
    if not tv:
        return {"ens": None, "esik_saat": topluluk.EN_ESKI_SAAT, "not": "ENS kullanılmadı (veri yok ya da eşikten eski); seviye MET Norway"}
    kosu = datetime.strptime(tv["kosu"], "%Y-%m-%dT%HZ").replace(tzinfo=timezone.utc)
    return {"ens": round((simdi.astimezone(timezone.utc) - kosu).total_seconds() / 3600, 1), "esik_saat": topluluk.EN_ESKI_SAAT}


def bulten(simdi=None, veri_dizini="cikti", topluluk_dizini=None):
    simdi = simdi or datetime.now(TR)
    esikler = ayar("esikler.json")
    istasyonlar = ayar("istasyonlar.json")["noktalar"]
    hatalar = []
    hucre_onbellek = {}
    noktalar = [nokta_hesapla(i, esikler, simdi, os.path.join(veri_dizini, "iklim"), hatalar, hucre_onbellek)
                for i in istasyonlar]
    try:
        tv = topluluk.yukle(topluluk_dizini, simdi)
        tsay = topluluk.uygula(noktalar, tv) if tv else 0
    except Exception as e:  # topluluk verisi bozuksa bülten MET Norway ile sürer
        hatalar.append({"nokta": "*", "modul": "topluluk", "hata": f"{type(e).__name__}: {e}"[:300]})
        tv, tsay = None, 0
    uyari_turleri(noktalar, esikler)
    kaynaklar = KAYNAKLAR + ([ENS_KAYNAK, METAR_KAYNAK] if tsay else [])
    if any(g.get("turler", {}).get("bitki") for n in noktalar for g in (n.get("don") or {}).get("geceler", [])):
        kaynaklar.append({"ad": "UF/IFAS EDIS CH182: narenciyede don hasarı", "url": "https://edis.ifas.ufl.edu/publication/CH182",
                          "lisans": "kamu yayını, atıfla", "kullanim": "narenciye meyvesi için −2,2 °C / 4 saat eşiği (bitki stresi)"})
    bolgeler = kuraklik_bolgeleri(noktalar)
    yerel_baglam(noktalar)
    try:
        if yerel_olcum(noktalar, topluluk_dizini, simdi):
            kaynaklar.append(TTB_KAYNAK)
    except Exception as e:
        hatalar.append({"nokta": "*", "modul": "ttb", "hata": f"{type(e).__name__}: {e}"[:300]})
    iller = []
    for il in dict.fromkeys(n["il"] for n in noktalar):
        ilnokta = [n for n in noktalar if n["il"] == il]
        en = max((n["don"]["en_kotu"]["seviye"] for n in ilnokta if n.get("don") and n["don"]["en_kotu"]),
                 key=SEVIYE_SIRA.get, default="veri_yok")
        ek = max((n["kuraklik"]["seviye"] for n in ilnokta if n.get("kuraklik")), key=SEVIYE_SIRA.get, default="veri_yok")
        iller.append({"il": il, "don_seviye": en, "kuraklik_seviye": ek, "noktalar": ilnokta})
    return {
        "ad": "Ayaz: Don ve Kuraklık Bülteni",
        "surum": 1,
        "tarih": simdi.date().isoformat(),
        "uretildi": simdi.isoformat(timespec="seconds"),
        "ozet": ozet(noktalar),
        "iller": iller,
        "seviyeler": {"don": esikler["seviyeler"],
                      "kuraklik": {"yuksek": "≥ 90. yüzdelik", "orta": "75–90. yüzdelik", "dusuk": "< 75. yüzdelik"}},
        "kaynaklar": kaynaklar,
        "kuraklik_bolgeleri": bolgeler,
        "cozunurluk": {
            "don": "ECMWF ENS 0,25° (~25 km) ızgaradan noktaya aradeğer + MET Norway nokta tahmini; köyler arasındaki fark "
                   "esas olarak yükseklikten gelir, köye özgü ölçüm yoktur",
            "kuraklik": "NASA POWER yaklaşık 0,5° × 0,625° (~50 km) hücre: aynı hücredeki ilçe ve köyler aynı değeri alır, "
                        "bu yüzden kuraklık köy değil bölge göstergesidir (kuraklik_bolgeleri)"},
        "kaynak_yasi": kaynak_yasi(tv, simdi),
        "mikroklima": mikroklima_ozet(),
        # Ayaz'ın kendi verisiyle bağımsız sınanıp doğrulanan, bu bültene uygulanan bilgiler (erken_uyari.bilgi)
        "dogrulanmis_bilgi": (tv or {}).get("kural") if tv and (tv.get("kural") or {}).get("bulgular") else None,
        "bilgi_bankasi": bilgi_ozet(topluluk_dizini),
        "istasyon_durumu": istasyon_durumu(topluluk_dizini, simdi),
        "topluluk": ({"kosu": tv["kosu"], "gece": tsay, "kural": "0 °C altı olasılığı ≥ %30 yüksek; 2 °C altı olasılığı ≥ %30 orta"}
                     if tsay else None),
        "uyari_notu": UYARI_NOTU,
        "hatalar": hatalar,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--veri", default=os.environ.get("AYAZ_VERI", "cikti"))
    ap.add_argument("--topluluk", default=os.environ.get("AYAZ_TOPLULUK"))
    a = ap.parse_args(argv)
    b = bulten(veri_dizini=a.veri, topluluk_dizini=a.topluluk)
    yaz_json(os.path.join(a.veri, "cikti", "gunluk.json"), b)
    yaz_json(os.path.join(a.veri, "cikti", "arsiv", b["tarih"] + ".json"), b)
    print(b["ozet"]["don"])
    print(b["ozet"]["kuraklik"])
    print(f"hata: {len(b['hatalar'])}")
    # Noktaların yarısından fazlası hatalıysa başarısız say (systemd ve iş akışı görsün).
    return 1 if len(b["hatalar"]) > len(b["iller"]) and len(b["hatalar"]) > 8 else 0


if __name__ == "__main__":
    sys.exit(main())
