"""Gerçekleşen gece en düşük sıcaklık: MGM SYNOP istasyonları (OGIMET getsynop, WMO GTS yayını).

Saatte bir rapor veren istasyonların bölüm 1 sıcaklık grubu (1snTTT, 0,1 °C) okunur; gece en düşüğü METAR ile aynı
kurala bağlıdır (yerel 18:00 – ertesi 09:00, dört dilimin her birinde rapor, en az 12 rapor) ve aynı kalite
denetiminden geçer (erken_uyari.kalite). Ham SYNOP raporu depoya yazılmaz; yalnız istasyon × gece en düşüğü.
Kayıt adı "SYN:<WMO numarası>".
"""
import time
import urllib.request
from datetime import datetime, timedelta, timezone

from .ortak import UA

URL = "https://www.ogimet.com/cgi-bin/getsynop?begin={b:%Y%m%d%H%M}&end={s:%Y%m%d%H%M}&state=Tur"


def metin_getir(url, zaman_asimi=120, deneme=3):
    for i in range(deneme):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=zaman_asimi) as r:
                return r.read().decode("latin-1")
        except Exception:
            if i == deneme - 1:
                raise
            time.sleep(10 * (i + 1))


def sicaklik(rapor):
    """AAXX raporundan bölüm 1 hava sıcaklığı (°C) ya da None. rapor: 'AAXX 15181 17340 32970 72102 10125 ...='"""
    g = rapor.replace("=", " ").split()
    if len(g) < 6 or g[0] != "AAXX" or "NIL" in g[:4]:
        return None
    i = 5  # AAXX YYGGi IIiii iRiXhVV Nddff
    if len(g[4]) == 5 and g[4][3:] == "99":
        i += 1  # rüzgâr 99 birimden büyük: 00fff grubu
    for x in g[i:]:
        if x in ("333", "555") or x.startswith("222"):
            return None
        if len(x) == 5 and x[0] == "1" and x[1] in "01":
            return (-1 if x[1] == "1" else 1) * int(x[2:]) / 10.0 if x[2:].isdigit() else None
        if len(x) == 5 and x[0] in "23456789":
            return None  # 1 grubu yoksa sıcaklık yok (gruplar artan sırayla gelir)
    return None


def ayikla(metin, wmolar):
    """getsynop çıktısı → [{"icaoId": "SYN:<wmo>", "obsTime": epoch, "temp": °C}] (yalnız istenen istasyonlar)."""
    sonuc = []
    for satir in metin.splitlines():
        p = satir.split(",", 6)
        if len(p) < 7 or p[0] not in wmolar:
            continue
        try:
            z = datetime(int(p[1]), int(p[2]), int(p[3]), int(p[4]), int(p[5]), tzinfo=timezone.utc)
        except ValueError:
            continue
        t = sicaklik(p[6])
        if t is not None:
            sonuc.append({"icaoId": "SYN:" + p[0], "obsTime": int(z.timestamp()), "temp": t})
    return sonuc


def getir(wmolar, simdi, saat=60, getir_=metin_getir):
    s = simdi.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
    return ayikla(getir_(URL.format(b=s - timedelta(hours=saat), s=s)), set(wmolar))
