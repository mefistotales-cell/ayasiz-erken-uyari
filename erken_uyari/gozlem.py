"""Gerçekleşen gece en düşük sıcaklık: METAR (NOAA Aviation Weather Center, aviationweather.gov veri API'si).

Ölçümün kökeni havalimanı meteoroloji istasyonudur (MGM/DHMİ); NOAA yeniden yayımlar. API en çok ~400 rapor
(istasyon başına yaklaşık 8 gün) geri verir; bu yüzden her çalışmada gece en düşükleri arşive yazılır ve arşiv birikir.
Ham METAR depoya yazılmaz. METAR sıcaklığı tam derecedir: tek gece ±0,5 °C yuvarlama taşır, ortalamada kaybolur.
"""
from datetime import datetime, timedelta, timezone

from .ortak import TR, json_getir

URL = "https://aviationweather.gov/api/data/metar?ids={ids}&format=json&hours={saat}"


def metar_getir(icaolar, saat=200, getir=json_getir):
    return getir(URL.format(ids=",".join(icaolar), saat=saat))


def gece_enkucukleri(raporlar, pencere, en_az_gozlem=12):
    """{icao: {gece_iso: {"en_dusuk_c", "saat", "gozlem"}}}. Gece: yerel D 18:00 – D+1 09:00 (iki uç dahil).

    Pencerenin dört dilimi (18–22, 22–02, 02–06, 06–09) her birinde en az bir rapor ve toplam en az `en_az_gozlem`
    rapor yoksa gece yazılmaz (eksik gece en düşüğü olduğundan sıcak gösterir)."""
    gruplar = {}
    for r in raporlar:
        if not isinstance(r.get("temp"), (int, float)) or not r.get("obsTime"):
            continue
        z = datetime.fromtimestamp(r["obsTime"], timezone.utc).astimezone(TR)
        g = z.date() if z.hour >= pencere["baslangic_saat"] else z.date() - timedelta(days=1)
        bas = datetime(g.year, g.month, g.day, pencere["baslangic_saat"], tzinfo=TR)
        bit = bas + timedelta(hours=24 - pencere["baslangic_saat"] + pencere["bitis_saat"])
        if not (bas <= z <= bit):
            continue
        gruplar.setdefault(r["icaoId"], {}).setdefault(g.isoformat(), {})[r["obsTime"]] = (z, float(r["temp"]), bas)
    sonuc = {}
    for icao, geceler in gruplar.items():
        for g, kayit in geceler.items():
            satir = sorted(kayit.values(), key=lambda x: x[0])
            bas = satir[0][2]
            dilimler = {min(3, int((z - bas).total_seconds() // (4 * 3600))) for z, _, _ in satir}
            if len(satir) < en_az_gozlem or len(dilimler) < 4:
                continue
            z, t, _ = min(satir, key=lambda x: (x[1], x[0]))
            sonuc.setdefault(icao, {})[g] = {"en_dusuk_c": t, "saat": z.strftime("%H:%M"), "gozlem": len(satir)}
    return sonuc


# ------------------------------------------------------------- arşiv: Iowa Environmental Mesonet (IEM) ASOS/METAR
IEM_URL = ("https://mesonet.agron.iastate.edu/cgi-bin/request/asos.py?{istasyonlar}&data=tmpc"
           "&year1={b.year}&month1={b.month}&day1={b.day}&year2={s.year}&month2={s.month}&day2={s.day}"
           "&tz=UTC&format=onlycomma&missing=empty&report_type=3&report_type=4")


def iem_getir(icaolar, bas, son, metin_getir=None):
    """IEM METAR arşivi (Iowa State Üniversitesi; küresel METAR akışını arşivler). [bas, son) UTC günleri.

    Dönüş aviationweather API'siyle aynı biçimdedir: [{"icaoId", "obsTime" (epoch sn), "temp"}]."""
    import csv
    import io
    import urllib.error
    import urllib.request
    from .ortak import UA
    url = IEM_URL.format(istasyonlar="&".join("station=" + i for i in icaolar), b=bas, s=son)
    if metin_getir is None:
        def metin_getir(u):
            import time
            for i in range(5):
                try:
                    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=300) as y:
                        return y.read().decode("utf-8")
                except (OSError, urllib.error.URLError):
                    if i == 4:
                        raise
                    time.sleep(10 * (i + 1))
    sonuc = []
    for r in csv.DictReader(io.StringIO(metin_getir(url))):
        if not r.get("tmpc"):
            continue
        z = datetime.strptime(r["valid"], "%Y-%m-%d %H:%M").replace(tzinfo=timezone.utc)
        sonuc.append({"icaoId": r["station"], "obsTime": int(z.timestamp()), "temp": float(r["tmpc"])})
    return sonuc
