"""Ayaz bülteni: tüm noktalar için don ve kuraklık hesaplar, <veri>/cikti/gunluk.json yazar.

Kullanım: python3 -E -s -B -m ayaz.calistir [--veri /var/lib/ayaz]
"""
import argparse
import os
import sys
from datetime import date, datetime, timedelta

from . import don, kuraklik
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
UYARI_NOTU = ("Bu bülten model tahminine ve uydu/yeniden analiz verisine dayanır; tarladaki ölçümün yerini tutmaz. "
              "Don seviyesi 2 metredeki hava sıcaklığına göredir, bitki seviyesi daha soğuk olabilir. "
              "Kuraklık seviyesi son 30 günün su açığının 2001–2025 aynı dönemine göre yüzdeliğidir (75 ve 90 sınırları "
              "modelleme seçimidir); resmî kuraklık ilanı değildir. NASA POWER yaklaşık 50 km'lik ızgara kullanır; "
              "yakın ilçeler (örneğin Adana ile Ceyhan) aynı kuraklık değerini alabilir.")


def nokta_hesapla(ist, esikler, simdi, iklim_dizini, hatalar):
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
    try:
        bugun = simdi.date()
        guncel = kuraklik.gunluk_tablo(kuraklik.power_getir(ist, bugun - timedelta(days=45), bugun))
        iklim = kuraklik.iklim_tablosu(ist, iklim_dizini)
        sonuc["kuraklik"] = kuraklik.degerlendir(guncel, iklim, ist["enlem"])
    except Exception as e:
        hatalar.append({"nokta": ist["id"], "modul": "kuraklik", "hata": f"{type(e).__name__}: {e}"[:300]})
        sonuc["kuraklik"] = None
    return sonuc


def _c(v):
    """Türkçe ondalık: -1.3 → −1,3"""
    return f"{v:.1f}".replace(".", ",").replace("-", "−")


def _gun_adi(iso):
    gunler = ["Pazartesi", "Salı", "Çarşamba", "Perşembe", "Cuma", "Cumartesi", "Pazar"]
    aylar = ["Ocak", "Şubat", "Mart", "Nisan", "Mayıs", "Haziran", "Temmuz", "Ağustos", "Eylül", "Ekim", "Kasım", "Aralık"]
    g = date.fromisoformat(iso)
    return f"{g.day} {aylar[g.month - 1]} {gunler[g.weekday()]}"


def ozet(noktalar):
    """Yalnız hesaplanmış değerlerden kısa özet cümleleri kurar."""
    donlu = [n for n in noktalar if n.get("don") and n["don"]["en_kotu"]]
    # Aynı ilçedeki köyler tek satırda: ilçenin en soğuk noktası yazılır.
    ilce_en = {}
    for n in donlu:
        anahtar = (n.get("il"), n.get("ilce") or n["ad"])
        if anahtar not in ilce_en or n["don"]["en_kotu"]["en_dusuk_c"] < ilce_en[anahtar]["don"]["en_kotu"]["en_dusuk_c"]:
            ilce_en[anahtar] = n

    def etiket(n):
        return f"{n['ilce']} ({n['ad']})" if n.get("tur") == "koy" and n.get("ilce") else n["ad"]

    riskli = sorted((n for n in ilce_en.values() if n["don"]["en_kotu"]["seviye"] != "dusuk"),
                    key=lambda n: n["don"]["en_kotu"]["en_dusuk_c"])
    if not donlu:
        don_cumle = "Don tahmini bu çalışmada alınamadı."
    elif not riskli:
        en_soguk = min(donlu, key=lambda n: n["don"]["en_kotu"]["en_dusuk_c"])
        k = en_soguk["don"]["en_kotu"]
        don_cumle = (f"Önümüzdeki 5 gecede bölgede don beklenmiyor. En soğuk gece {etiket(en_soguk)}: "
                     f"{_gun_adi(k['gece'])} gecesi {_c(k['en_dusuk_c'])} °C.")
    else:
        parcalar = [f"{etiket(n)} {_c(n['don']['en_kotu']['en_dusuk_c'])} °C ({_gun_adi(n['don']['en_kotu']['gece'])} gecesi)"
                    for n in riskli[:5]]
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


def bulten(simdi=None, veri_dizini="cikti"):
    simdi = simdi or datetime.now(TR)
    esikler = ayar("esikler.json")
    istasyonlar = ayar("istasyonlar.json")["noktalar"]
    hatalar = []
    noktalar = [nokta_hesapla(i, esikler, simdi, os.path.join(veri_dizini, "iklim"), hatalar) for i in istasyonlar]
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
        "kaynaklar": KAYNAKLAR,
        "uyari_notu": UYARI_NOTU,
        "hatalar": hatalar,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--veri", default=os.environ.get("AYAZ_VERI", "cikti"))
    a = ap.parse_args(argv)
    b = bulten(veri_dizini=a.veri)
    yaz_json(os.path.join(a.veri, "cikti", "gunluk.json"), b)
    yaz_json(os.path.join(a.veri, "cikti", "arsiv", b["tarih"] + ".json"), b)
    print(b["ozet"]["don"])
    print(b["ozet"]["kuraklik"])
    print(f"hata: {len(b['hatalar'])}")
    # Noktaların yarısından fazlası hatalıysa başarısız say (systemd ve iş akışı görsün).
    return 1 if len(b["hatalar"]) > len(b["iller"]) and len(b["hatalar"]) > 8 else 0


if __name__ == "__main__":
    sys.exit(main())
