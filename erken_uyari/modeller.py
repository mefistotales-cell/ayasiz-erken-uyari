"""Ek topluluk modelleri: ECMWF AIFS ENS ve NOAA GEFS. Çıktı biçimi ens.topla ile aynıdır:
{gece_iso: [nokta başına üye gece en düşükleri]}.

- AIFS ENS (ECMWF yapay zekâ topluluk tahmini, 50 üye, açık veri CC BY 4.0): yalnız 6 saatte bir anlık 2 m sıcaklık
  (`2t`) yayımlanır. Gece en düşüğü 18, 00 ve 06 UTC (21:00, 03:00, 09:00 TSİ) anlık değerlerinin en küçüğüdür; gerçek
  en düşük bu saatler arasında olabileceği için değer SICAK YANLIDIR. Çıktıda `yontem: "6 saatlik anlık"` yazılır.
- GEFS (NOAA, 30 üye + kontrol, kamu malı; AWS Açık Veri `noaa-gefs-pds`): 0,25° `pgrb2s`, 6 saatlik dilimin en düşük
  2 m sıcaklığı (`TMIN`). Gece: 18–00 ve 00–06 UTC dilimleri (21:00–09:00 TSİ).
Her ikisi de dizin dosyasıyla yalnız gereken mesajı bayt aralığıyla indirir.
"""
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from . import ens
from .ortak import TR

GEFS_KOVA = "https://noaa-gefs-pds.s3.amazonaws.com"
GEFS_UYELER = ["gec00"] + ["gep%02d" % i for i in range(1, 31)]
AIFS_SAATLER_UTC = (18, 0, 6)


def _gece_utc(gece, pencere):
    bas = datetime(gece.year, gece.month, gece.day, pencere["baslangic_saat"], tzinfo=TR).astimezone(timezone.utc)
    bit = bas + timedelta(hours=24 - pencere["baslangic_saat"] + pencere["bitis_saat"])
    return bas, bit


def _coz_noktalar(ikili, noktalar, izgara_kutu, kelvin=True):
    import eccodes as ec
    gid = ec.codes_new_from_message(ikili)
    try:
        if izgara_kutu[0] is None:
            izgara_kutu[0] = ens.Izgara(gid, noktalar)
        d = izgara_kutu[0].degerler(ec.codes_get_values(gid))
        return [round(float(v) - (273.15 if kelvin else 0), 2) for v in d]
    finally:
        ec.codes_release(gid)


# ------------------------------------------------------------------------------------------------ AIFS ENS
def aifs_kok(kosu, adim, tur, kova=ens.KOVA):
    return "%s/%s/%02dz/aifs-ens/0p25/enfo/%s-%dh-enfo-%s" % (kova, kosu.strftime("%Y%m%d"), kosu.hour, kosu.strftime("%Y%m%d%H0000"), adim, tur)


def aifs_adimlari(kosu, gece, pencere):
    bas, bit = _gece_utc(gece, pencere)
    z = bas.replace(minute=0, second=0, microsecond=0)
    adimlar = []
    while z <= bit:
        if z.hour in AIFS_SAATLER_UTC and z >= bas:
            adimlar.append(int((z - kosu).total_seconds() // 3600))
        z += timedelta(hours=1)
    return [a for a in adimlar if a >= 0]


def aifs_topla(kosu, noktalar, geceler, pencere, istek=ens._istek, is_parcacigi=6):
    izgara = [None]
    onbellek = {}

    def adim_getir(adim):
        sonuc = {}
        for tur in ("cf", "pf"):
            kok = aifs_kok(kosu, adim, tur)
            mesaj = [json.loads(s) for s in istek(kok + ".index").decode().splitlines() if s.strip()]
            mesaj = [m for m in mesaj if m.get("param") == "2t"]
            with ThreadPoolExecutor(is_parcacigi) as h:
                ikili = list(h.map(lambda m: istek(kok + ".grib2", (m["_offset"], m["_offset"] + m["_length"] - 1)), mesaj))
            for m, b in zip(mesaj, ikili):
                sonuc[int(m.get("number", 0))] = _coz_noktalar(b, noktalar, izgara)
        return sonuc

    cikis = {}
    for g in geceler:
        uye_min = {}
        for adim in aifs_adimlari(kosu, g, pencere):
            if adim not in onbellek:
                onbellek[adim] = adim_getir(adim)
            for u, d in onbellek[adim].items():
                uye_min[u] = d if u not in uye_min else [min(a, b) for a, b in zip(uye_min[u], d)]
        if uye_min:
            cikis[g.isoformat()] = [[uye_min[u][k] for u in sorted(uye_min)] for k in range(len(noktalar))]
    return cikis


# ------------------------------------------------------------------------------------------------ GEFS
def gefs_url(kosu, uye, adim):
    return "%s/gefs.%s/%02d/atmos/pgrb2sp25/%s.t%02dz.pgrb2s.0p25.f%03d" % (
        GEFS_KOVA, kosu.strftime("%Y%m%d"), kosu.hour, uye, kosu.hour, adim)


def gefs_dilimleri(kosu, gece, pencere):
    """Gecenin içindeki 6 saatlik TMIN dilimlerinin bitiş adımları (00 ve 06 UTC'de biten)."""
    bas, bit = _gece_utc(gece, pencere)
    adimlar = []
    z = bas.replace(minute=0, second=0, microsecond=0)
    while z <= bit:
        if z.hour % 6 == 0 and z - timedelta(hours=6) >= bas - timedelta(hours=3):
            adimlar.append(int((z - kosu).total_seconds() // 3600))
        z += timedelta(hours=1)
    return [a for a in adimlar if a >= 6]


def _gefs_aralik(idx_metni, adim):
    """idx'te 6 saatlik TMIN mesajının bayt aralığı (sonraki satırın ofsetine kadar)."""
    satirlar = [s.split(":") for s in idx_metni.splitlines() if s.strip()]
    for i, s in enumerate(satirlar):
        if s[3] == "TMIN" and s[4] == "2 m above ground" and s[5] == "%d-%d hour min fcst" % (adim - 6, adim):
            bas = int(s[1])
            son = int(satirlar[i + 1][1]) - 1 if i + 1 < len(satirlar) else None
            return bas, son
    raise RuntimeError("GEFS: %d-%d sa TMIN yok" % (adim - 6, adim))


def gefs_topla(kosu, noktalar, geceler, pencere, istek=ens._istek, is_parcacigi=8):
    izgara = [None]

    def uye_adim(ua):
        uye, adim = ua
        url = gefs_url(kosu, uye, adim)
        bas, son = _gefs_aralik(istek(url + ".idx").decode(), adim)
        return uye, adim, _coz_noktalar(istek(url, (bas, son if son is not None else bas + 2_000_000)), noktalar, izgara)

    isler = sorted({(u, a) for g in geceler for a in gefs_dilimleri(kosu, g, pencere) for u in GEFS_UYELER})
    with ThreadPoolExecutor(is_parcacigi) as h:
        sonuc = {(u, a): d for u, a, d in h.map(uye_adim, isler)}
    cikis = {}
    for g in geceler:
        adimlar = gefs_dilimleri(kosu, g, pencere)
        if not adimlar:
            continue
        liste = []
        for k in range(len(noktalar)):
            liste.append([min(sonuc[(u, a)][k] for a in adimlar) for u in GEFS_UYELER])
        cikis[g.isoformat()] = liste
    return cikis


def gefs_son_kosu(simdi=None, gereken_adim=144, var=ens.var_mi):
    simdi = (simdi or datetime.now(timezone.utc)).astimezone(timezone.utc)
    aday = simdi.replace(minute=0, second=0, microsecond=0, hour=(simdi.hour // 6) * 6)
    for _ in range(8):
        if var(gefs_url(aday, "gep30", gereken_adim) + ".idx"):
            return aday
        aday -= timedelta(hours=6)
    raise RuntimeError("GEFS: son 2 günde tamamlanmış koşu yok")
