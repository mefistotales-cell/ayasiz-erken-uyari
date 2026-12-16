"""Kuraklık göstergesi: son 30 günün su açığı (FAO-56 Hargreaves ET0 eksi yağış), aynı dönemin 2001–2025
iklim dağılımına göre yüzdelik.

Kaynak: NASA POWER günlük nokta verisi (T2M_MAX, T2M_MIN, PRECTOTCORR), https://power.larc.nasa.gov/
NASA POWER verisi kamuya açıktır; atıf: "NASA Langley Research Center (LaRC) POWER Project".
Yöntem: Allen ve ark. 1998, FAO Irrigation and Drainage Paper 56, denklem 21 (Ra) ve 52 (Hargreaves).
Seviye sınırları (75. ve 90. yüzdelik) bir modelleme seçimidir; resmî kuraklık ilanı değildir.
"""
import json
import math
import os
from datetime import date, timedelta

from .ortak import json_getir

POWER_URL = ("https://power.larc.nasa.gov/api/temporal/daily/point?parameters=T2M_MAX,T2M_MIN,PRECTOTCORR"
             "&community=AG&longitude={lon:.4f}&latitude={lat:.4f}&start={bas}&end={bit}&format=JSON")
PARAMETRELER = ("T2M_MAX", "T2M_MIN", "PRECTOTCORR")
IKLIM_YILLARI = (2001, 2025)
PENCERE_GUN = 30
EN_AZ_GECERLI = 27
SEVIYE_SINIRLARI = {"yuksek": 90.0, "orta": 75.0}  # modelleme seçimi


def ra_mj(enlem, gun_no):
    """Atmosfer üstü güneş ışınımı Ra (MJ m-2 gün-1), FAO-56 denklem 21."""
    phi = math.radians(enlem)
    dr = 1 + 0.033 * math.cos(2 * math.pi * gun_no / 365)
    delta = 0.409 * math.sin(2 * math.pi * gun_no / 365 - 1.39)
    ws = math.acos(max(-1.0, min(1.0, -math.tan(phi) * math.tan(delta))))
    return 24 * 60 / math.pi * 0.0820 * dr * (
        ws * math.sin(phi) * math.sin(delta) + math.cos(phi) * math.cos(delta) * math.sin(ws))


def et0_hargreaves(tmaks, tmin, enlem, gun):
    """Referans evapotranspirasyon (mm/gün), FAO-56 denklem 52."""
    if tmaks < tmin:
        tmaks, tmin = tmin, tmaks
    tort = (tmaks + tmin) / 2
    return 0.0023 * (tort + 17.8) * math.sqrt(tmaks - tmin) * 0.408 * ra_mj(enlem, gun.timetuple().tm_yday)


def gecerli(v):
    return v is not None and v > -900  # NASA POWER eksik değeri -999 ile doldurur


def gunluk_tablo(power):
    """POWER yanıtını {tarih: (tmaks, tmin, yagis)} sözlüğüne çevirir; eksik günleri atlar."""
    p = power["properties"]["parameter"]
    tablo = {}
    for anahtar in p["T2M_MAX"]:
        degerler = tuple(p[k].get(anahtar) for k in PARAMETRELER)
        if all(gecerli(v) for v in degerler):
            tablo[date(int(anahtar[:4]), int(anahtar[4:6]), int(anahtar[6:]))] = degerler
    return tablo


def acik_hesapla(tablo, bitis, enlem):
    """`bitis` dahil son 30 günün ET0, yağış ve su açığı. Geçerli gün azsa None."""
    et0 = yagis = 0.0
    sayi = 0
    for k in range(PENCERE_GUN):
        g = bitis - timedelta(days=k)
        if g in tablo:
            tmaks, tmin, p = tablo[g]
            et0 += et0_hargreaves(tmaks, tmin, enlem, g)
            yagis += p
            sayi += 1
    if sayi < EN_AZ_GECERLI:
        return None
    # Eksik günler ortalamayla tamamlanır ki toplamlar 30 güne denk olsun.
    olcek = PENCERE_GUN / sayi
    return {"et0_mm": round(et0 * olcek, 1), "yagis_mm": round(yagis * olcek, 1),
            "acik_mm": round((et0 - yagis) * olcek, 1), "gecerli_gun": sayi}


def _ayni_gun(yil, g):
    try:
        return g.replace(year=yil)
    except ValueError:  # 29 Şubat
        return date(yil, 2, 28)


def yuzdelik(deger, dagilim):
    if not dagilim:
        return None
    alt = sum(1 for d in dagilim if d < deger)
    esit = sum(1 for d in dagilim if d == deger)
    return round(100.0 * (alt + 0.5 * esit) / len(dagilim), 1)


def seviye(yuzde):
    if yuzde is None:
        return "veri_yok"
    if yuzde >= SEVIYE_SINIRLARI["yuksek"]:
        return "yuksek"
    if yuzde >= SEVIYE_SINIRLARI["orta"]:
        return "orta"
    return "dusuk"


def degerlendir(guncel_tablo, iklim_tablo, enlem):
    """Son geçerli günle biten 30 günlük açığı iklim dağılımıyla karşılaştırır."""
    if not guncel_tablo:
        return {"seviye": "veri_yok"}
    bitis = max(guncel_tablo)
    simdi = acik_hesapla(guncel_tablo, bitis, enlem)
    if simdi is None:
        return {"seviye": "veri_yok", "son_veri_gunu": bitis.isoformat()}
    aciklar, yagislar = [], []
    for yil in range(IKLIM_YILLARI[0], IKLIM_YILLARI[1] + 1):
        r = acik_hesapla(iklim_tablo, _ayni_gun(yil, bitis), enlem)
        if r:
            aciklar.append(r["acik_mm"])
            yagislar.append(r["yagis_mm"])
    yagislar.sort()
    yz = yuzdelik(simdi["acik_mm"], aciklar)
    return dict(simdi, son_veri_gunu=bitis.isoformat(), donem_baslangic=(bitis - timedelta(days=PENCERE_GUN - 1)).isoformat(),
                iklim_yil_sayisi=len(aciklar), yuzdelik=yz, seviye=seviye(yz) if len(aciklar) >= 15 else "veri_yok",
                iklim_yagis_medyan_mm=round(yagislar[len(yagislar) // 2], 1) if yagislar else None)


HUCRE = (0.5, 0.625)  # NASA POWER meteoroloji ızgarası (MERRA-2): enlem × boylam derece
COZUNURLUK = "NASA POWER 0,5° × 0,625° hücre (~50 km)"


def hucre(enlem, boylam):
    """Noktanın düştüğü POWER hücresi: kimlik ve hücre merkezi. Aynı hücredeki noktalar aynı veriyi alır."""
    he, hb = round(round(enlem / HUCRE[0]) * HUCRE[0], 3), round(round(boylam / HUCRE[1]) * HUCRE[1], 3)
    return {"id": f"p{he:.3f}_{hb:.3f}".replace("-", "m"), "enlem": he, "boylam": hb}


def power_getir(ist, bas, bit):
    return json_getir(POWER_URL.format(lat=ist["enlem"], lon=ist["boylam"], bas=bas.strftime("%Y%m%d"),
                                       bit=bit.strftime("%Y%m%d")), zaman_asimi=180)


def iklim_tablosu(ist, onbellek_dizini):
    """2001–2025 günlük verisi bir kez indirilir ve diske yazılır; sonraki çalışmalar diskten okur."""
    yol = os.path.join(onbellek_dizini, f"{ist['id']}.json")
    if os.path.exists(yol):
        with open(yol, encoding="utf-8") as f:
            return gunluk_tablo(json.load(f))
    veri = power_getir(ist, date(IKLIM_YILLARI[0], 1, 1), date(IKLIM_YILLARI[1], 12, 31))
    os.makedirs(onbellek_dizini, exist_ok=True)
    with open(yol + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"properties": {"parameter": veri["properties"]["parameter"]}}, f)
    os.replace(yol + ".tmp", yol)
    return gunluk_tablo(veri)
