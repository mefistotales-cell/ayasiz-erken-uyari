"""Gece donu riski: MET Norway locationforecast/2.0 compact tahmininden gece en düşük sıcaklığı.

Kaynak: https://api.met.no/weatherapi/locationforecast/2.0/ (CC BY 4.0, MET Norway).
"""
import math
from datetime import datetime, timedelta

from .ortak import TR, json_getir

MET_URL = "https://api.met.no/weatherapi/locationforecast/2.0/compact?lat={lat:.4f}&lon={lon:.4f}"


def met_getir(ist):
    # MET koordinatları 4 ondalıkla ister; daha fazlası 403 döndürür.
    url = MET_URL.format(lat=ist["enlem"], lon=ist["boylam"])
    if ist.get("rakim_m") is not None:  # rakım yoksa MET kendi yükseklik modelini kullanır
        url += f"&altitude={int(ist['rakim_m'])}"
    return json_getir(url)


def _satirlar(met):
    for t in met["properties"]["timeseries"]:
        zaman = datetime.fromisoformat(t["time"].replace("Z", "+00:00")).astimezone(TR)
        d = t["data"]["instant"]["details"]
        yield zaman, d, t["data"]


def ciy_noktasi(t, nem):
    """Çiy noktası (°C), Magnus formülü (Alduchov ve Eskridge 1996 katsayıları: 17,625 ve 243,04 °C)."""
    if t is None or not nem or nem <= 0:
        return None
    g = math.log(nem / 100.0) + 17.625 * t / (243.04 + t)
    return round(243.04 * g / (17.625 - g), 1)


def seviye_bul(en_dusuk, esikler):
    for s in esikler["seviyeler"]:
        if s["en_cok_c"] is None or en_dusuk <= s["en_cok_c"]:
            return s["id"]
    return esikler["seviyeler"][-1]["id"]


def geceler(met, esikler, gece_sayisi=5, simdi=None):
    """Her gece için (D 18:00 – D+1 09:00 yerel) en düşük sıcaklık, saati, bulut/rüzgâr ve seviye."""
    p = esikler["gece_penceresi"]
    satirlar = list(_satirlar(met))
    if not satirlar:
        return []
    simdi = simdi or satirlar[0][0]
    # Sabah 09:00'dan önceysek içinde bulunduğumuz gece dünkü tarihle başlar.
    ilk = simdi.date() - timedelta(days=1) if simdi.hour < p["bitis_saat"] else simdi.date()
    sonuc = []
    for k in range(gece_sayisi + 1):
        g = ilk + timedelta(days=k)
        bas = datetime(g.year, g.month, g.day, p["baslangic_saat"], tzinfo=TR)
        bit = bas + timedelta(hours=24 - p["baslangic_saat"] + p["bitis_saat"])
        pencere = [(z, d) for z, d, _ in satirlar if bas <= z <= bit and "air_temperature" in d]
        if len(pencere) < 3:
            continue
        z, d = min(pencere, key=lambda x: x[1]["air_temperature"])
        adimlar = sorted({(b[0] - a[0]).total_seconds() / 3600 for a, b in zip(pencere, pencere[1:])})
        rk = esikler["radyasyon_kosulu"]
        bulut, ruzgar = d.get("cloud_area_fraction"), d.get("wind_speed")
        nem = d.get("relative_humidity")
        sonuc.append({
            "gece": g.isoformat(),
            "en_dusuk_c": round(d["air_temperature"], 1),
            "saat": z.strftime("%H:%M"),
            "bulut_yuzde": bulut,
            "ruzgar_ms": ruzgar,
            "nem_yuzde": nem,
            "ciy_noktasi_c": ciy_noktasi(d["air_temperature"], nem),
            "acik_sakin": bulut is not None and ruzgar is not None
            and bulut <= rk["bulut_en_cok_yuzde"] and ruzgar <= rk["ruzgar_en_cok_ms"],
            "cozunurluk_saat": max(adimlar) if adimlar else None,
            "seviye": seviye_bul(d["air_temperature"], esikler),
            # Kaynaklı ürün eşikleri: eşik altında kaç saat (yalnız saatlik adımlı gecede; değilse None)
            "urun_saat": {u["id"]: (sum(1 for _, x in pencere if x["air_temperature"] <= u["sicaklik_c"])
                                    if adimlar and max(adimlar) <= 1.0 else None)
                          for u in esikler.get("urun_esikleri", [])},
        })
        if len(sonuc) == gece_sayisi:
            break
    return sonuc


def yagis_toplami(met, gun=7):
    """Önümüzdeki `gun` günde beklenen yağış (mm). Saatlik adımlar next_1_hours, sonrası next_6_hours ile, çift sayılmadan."""
    satirlar = list(_satirlar(met))
    if not satirlar:
        return None
    bas = satirlar[0][0]
    son = bas + timedelta(days=gun)
    toplam, kapsanan = 0.0, bas
    for z, _, veri in satirlar:
        if z < kapsanan or z >= son:
            continue
        for anahtar, saat in (("next_1_hours", 1), ("next_6_hours", 6)):
            blok = veri.get(anahtar)
            if blok and "precipitation_amount" in blok.get("details", {}):
                toplam += blok["details"]["precipitation_amount"]
                kapsanan = z + timedelta(hours=saat)
                break
    return round(toplam, 1)


def anlik(met):
    """Tahminin ilk adımı: şu anki sıcaklık, nem, rüzgâr, bulut."""
    for z, d, _ in _satirlar(met):
        return {"zaman": z.strftime("%Y-%m-%dT%H:%M"), "sicaklik_c": d.get("air_temperature"),
                "nem_yuzde": d.get("relative_humidity"), "ruzgar_ms": d.get("wind_speed"),
                "bulut_yuzde": d.get("cloud_area_fraction")}
    return None


def gunler(met, gun_sayisi=5):
    """Yerel takvim gününe göre en yüksek/en düşük sıcaklık, ortalama ve en düşük nem (tahmin adımlarından)."""
    kume = {}
    for z, d, _ in _satirlar(met):
        if "air_temperature" in d:
            kume.setdefault(z.date(), []).append(d)
    sonuc = []
    for g in sorted(kume)[:gun_sayisi]:
        ds = kume[g]
        nemler = [d["relative_humidity"] for d in ds if d.get("relative_humidity") is not None]
        sonuc.append({"gun": g.isoformat(), "en_yuksek_c": round(max(d["air_temperature"] for d in ds), 1),
                      "en_dusuk_c": round(min(d["air_temperature"] for d in ds), 1),
                      "nem_ort_yuzde": round(sum(nemler) / len(nemler)) if nemler else None,
                      "nem_en_dusuk_yuzde": round(min(nemler)) if nemler else None, "adim": len(ds)})
    return sonuc
