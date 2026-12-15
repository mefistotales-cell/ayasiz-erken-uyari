"""ECMWF IFS topluluk tahmini (ENS, 50 üye) ile gece en düşük sıcaklığın dağılımı: olasılık, aralık, güven.

Kaynak: ECMWF açık veri, 0,25° ızgara, CC BY 4.0 (ticari kullanım serbest, atıf zorunlu). ECMWF'nin Google Cloud
yansısı (ecmwf-open-data) üzerinden; AWS kovası (ecmwf-forecasts) bulut IP'lerine sık 503 SlowDown verdiği için yedektir: her adım dosyası ~4 GB'tır; dizin (.index) okunur ve yalnız `mn2t3` (son 3 saatin
en düşük 2 m sıcaklığı) mesajları bayt aralığıyla indirilir (üye başına ~0,3 MB).

Gece penceresi esikler.json `gece_penceresi` ile aynıdır (yerel 18:00 – ertesi 09:00 = 15:00–06:00 UTC); pencere
beş 3 saatlik dilimle tam kapanır. Her üyenin gece en düşüğü bu beş dilimin en küçüğüdür. Değer noktaya çift doğrusal
(bilinear) aradeğerlenir; model ızgarasının yüksekliği nokta yüksekliğinden farklıdır, bu sapma `sapma.py` ile ölçülür.
"""
import json
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

from .ortak import TR, UA

KOVA = "https://storage.googleapis.com/ecmwf-open-data"
YEDEK_KOVA = "https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com"
PARAM = "mn2t3"
DILIM_SAAT = 3
EN_SON_ADIM = 144  # mn2t3 bu adıma kadar 3 saatlik; sonrası 6 saatlik
UYE_SAYISI = 50


def dosya_kok(kosu, kova=KOVA):
    return "%s/%s/%02dz/ifs/0p25/enfo/%s-%%dh-enfo-ef" % (kova, kosu.strftime("%Y%m%d"), kosu.hour, kosu.strftime("%Y%m%d%H0000"))


def _istek(url, aralik=None, deneme=6, zaman_asimi=90):
    """GET; S3 'SlowDown' (503) ve geçici hatalarda artan beklemeyle yeniden dener."""
    basliklar = {"User-Agent": UA}
    if aralik:
        basliklar["Range"] = "bytes=%d-%d" % aralik
    son = None
    for i in range(deneme):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=basliklar), timeout=zaman_asimi) as y:
                return y.read()
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504):
                raise
            son = e
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            son = e
        if i == deneme // 2 and url.startswith(KOVA):
            url = YEDEK_KOVA + url[len(KOVA):]
        time.sleep(2 * (i + 1))
    raise son


def var_mi(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD", headers={"User-Agent": UA}), timeout=30) as y:
            return y.status == 200
    except urllib.error.HTTPError:
        return False


def son_kosu(simdi=None, gereken_adim=EN_SON_ADIM, var=var_mi):
    """00 ve 12 UTC koşularından, `gereken_adim` dosyası yayımlanmış en yenisi."""
    simdi = (simdi or datetime.now(timezone.utc)).astimezone(timezone.utc)
    aday = simdi.replace(minute=0, second=0, microsecond=0, hour=12 if simdi.hour >= 12 else 0)
    for _ in range(6):
        if var((dosya_kok(aday) % gereken_adim) + ".index"):
            return aday
        aday -= timedelta(hours=12)
    raise RuntimeError("ECMWF ENS: son 3 günde tamamlanmış koşu bulunamadı")


def gece_dilimleri(kosu, gece, pencere):
    """Geceyi (yerel tarih) kapatan mn2t3 adımları. Adım s, (kosu+s-3 sa, kosu+s] dilimini kapsar."""
    bas = datetime(gece.year, gece.month, gece.day, pencere["baslangic_saat"], tzinfo=TR)
    bit = bas + timedelta(hours=24 - pencere["baslangic_saat"] + pencere["bitis_saat"])
    adimlar = []
    son = bas + timedelta(hours=DILIM_SAAT)
    while son <= bit:
        adimlar.append(int((son - kosu).total_seconds() // 3600))
        son += timedelta(hours=DILIM_SAAT)
    return adimlar


def tam_geceler(kosu, pencere, en_cok=6):
    """Koşunun tüm dilimlerini kapsadığı geceler (ilk dilim koşudan sonra, son dilim EN_SON_ADIM içinde)."""
    sonuc = []
    g = kosu.astimezone(TR).date() - timedelta(days=1)
    while len(sonuc) < en_cok:
        adimlar = gece_dilimleri(kosu, g, pencere)
        if adimlar[-1] > EN_SON_ADIM:
            break
        if adimlar[0] >= DILIM_SAAT:
            sonuc.append(g)
        g += timedelta(days=1)
    return sonuc


class Izgara:
    """Düzenli enlem-boylam ızgarasında noktalar için çift doğrusal ağırlıklar (ilk mesajdan bir kez kurulur)."""

    def __init__(self, gid, noktalar):
        import eccodes as ec
        ni, nj = ec.codes_get(gid, "Ni"), ec.codes_get(gid, "Nj")
        la0 = ec.codes_get(gid, "latitudeOfFirstGridPointInDegrees")
        lo0 = ec.codes_get(gid, "longitudeOfFirstGridPointInDegrees")
        di = ec.codes_get(gid, "iDirectionIncrementInDegrees")
        dj = ec.codes_get(gid, "jDirectionIncrementInDegrees")
        if not ec.codes_get(gid, "jScansPositively"):
            dj = -dj  # kuzeyden güneye taranan ızgara
        self.ni = ni
        self.agirlik = []
        for n in noktalar:
            x = ((n["boylam"] - lo0) % 360) / di
            y = (n["enlem"] - la0) / dj
            i0, j0 = int(x), int(y)
            fx, fy = x - i0, y - j0
            i1 = (i0 + 1) % ni
            j1 = min(j0 + 1, nj - 1)
            self.agirlik.append([(j0 * ni + i0, (1 - fx) * (1 - fy)), (j0 * ni + i1, fx * (1 - fy)),
                                 (j1 * ni + i0, (1 - fx) * fy), (j1 * ni + i1, fx * fy)])

    def degerler(self, dizi):
        return [sum(dizi[k] * w for k, w in a) for a in self.agirlik]


def _coz(veri, noktalar, izgara_kutu):
    import eccodes as ec
    gid = ec.codes_new_from_message(veri)
    try:
        if izgara_kutu[0] is None:
            izgara_kutu[0] = Izgara(gid, noktalar)
        uye = int(ec.codes_get(gid, "number"))
        dizi = ec.codes_get_values(gid)
        return uye, [round(float(v) - 273.15, 2) for v in izgara_kutu[0].degerler(dizi)]
    finally:
        ec.codes_release(gid)


def adim_getir(kosu, adim, noktalar, izgara_kutu, istek=_istek, is_parcacigi=6):
    """Bir adımın tüm üyeleri için noktalardaki mn2t3 (°C): {uye: [nokta değerleri]}."""
    kok = dosya_kok(kosu) % adim
    satirlar = [json.loads(s) for s in istek(kok + ".index").decode().splitlines() if s.strip()]
    mesajlar = [s for s in satirlar if s.get("param") == PARAM and s.get("type") in ("pf", "cf")]
    if not mesajlar:
        raise RuntimeError("%s adım %d: %s yok" % (kosu.isoformat(), adim, PARAM))
    with ThreadPoolExecutor(is_parcacigi) as h:
        ikili = list(h.map(lambda s: istek(kok + ".grib2", (s["_offset"], s["_offset"] + s["_length"] - 1)), mesajlar))
    return dict(_coz(b, noktalar, izgara_kutu) for b in ikili)


def topla(kosu, noktalar, geceler, pencere, istek=_istek, gunluk=None):
    """{gece_iso: [nokta başına üye en düşükleri listesi]} — her üye için gece dilimlerinin en küçüğü."""
    izgara_kutu = [None]
    onbellek = {}
    sonuc = {}
    for g in geceler:
        uye_min = {}
        for adim in gece_dilimleri(kosu, g, pencere):
            if adim not in onbellek:
                onbellek[adim] = adim_getir(kosu, adim, noktalar, izgara_kutu, istek)
                if gunluk:
                    gunluk("ENS %s adım %d: %d üye" % (kosu.strftime("%Y-%m-%d %HZ"), adim, len(onbellek[adim])))
            for uye, d in onbellek[adim].items():
                uye_min[uye] = d if uye not in uye_min else [min(a, b) for a, b in zip(uye_min[uye], d)]
        sonuc[g.isoformat()] = [[uye_min[u][k] for u in sorted(uye_min)] for k in range(len(noktalar))]
    return sonuc


def yuzdelik(sirali, p):
    """Doğrusal aradeğerli yüzdelik (numpy 'linear' ile aynı)."""
    if not sirali:
        return None
    k = (len(sirali) - 1) * p / 100.0
    a = int(k)
    b = min(a + 1, len(sirali) - 1)
    return sirali[a] + (sirali[b] - sirali[a]) * (k - a)


def ozet(uyeler, esikler, duzeltme=0.0):
    """Üye değerlerinden aralık, olasılık ve güven. `duzeltme` (°C) her üyeden çıkarılan model sapmasıdır."""
    s = sorted(round(u - duzeltme, 2) for u in uyeler)
    n = len(s)
    p10, p50, p90 = (round(float(yuzdelik(s, p)), 1) for p in (10, 50, 90))
    olasilik = {k: round(100.0 * sum(1 for u in s if u <= e) / n) for k, e in (("le_2", 2.0), ("le_0", 0.0), ("le_eksi2", -2.0))}
    ens = esikler["ens"]
    yayilim = round(p90 - p10, 1)
    guven = "yuksek" if yayilim <= ens["guven_yayilim_c"]["yuksek"] else "orta" if yayilim <= ens["guven_yayilim_c"]["orta"] else "dusuk"
    return {"uye_sayisi": n, "p10_c": p10, "p50_c": p50, "p90_c": p90, "yayilim_c": yayilim,
            "olasilik_yuzde": olasilik, "guven": guven}
