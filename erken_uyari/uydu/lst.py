"""MODIS gece yüzey sıcaklığı (LST, 1 km): noktada değer ve çevresine göre fark.

Kaynak: NASA LP DAAC, MOD11A1 (Terra, gece geçişi ~22:30 yerel) ve MYD11A1 (Aqua, ~01:30), sürüm 061; VIIRS VJ121A1N
(NOAA-20) ve VJ221A1N (NOAA-21), sürüm 002, gece geçişi ~01:30; kamuya açık
(Earthdata hesabı gerekir). Dosyalar CMR ile aranır, data.lpdaac.earthdatacloud.nasa.gov'dan indirilir. Kimlik
`Authorization: Bearer <EARTHDATA_TOKEN>` başlığıyla gönderilir; bulut oturumunda ağ vekili ekler.

Ölçülen şey toprağın/bitki örtüsünün YÜZEY sıcaklığıdır (2 m hava sıcaklığı değil) ve yalnız açık gökyüzünde vardır.
Bu modül bir noktanın çevresinden ne kadar soğuk kaldığını (yerel fark) çıkarır; hava sıcaklığına çevirmez.

Kullanım: python3 -m erken_uyari.uydu.lst --bas 2024-12-01 --son 2025-03-31 [--cikti veri/uydu/lst_gece.jsonl]
"""
import argparse
import json
import math
import os
import tempfile
import time
import urllib.parse
import urllib.request
from datetime import date, timedelta

CMR = "https://cmr.earthdata.nasa.gov/search/granules.json"
# ürün kısa adı: (uydu, sürüm, dosya uzantısı). VIIRS (VJ121A1N NOAA-20, VJ221A1N NOAA-21) aynı 1 km sinüzoidal ızgarada,
# gece geçişi ~01:30 yerel; Suomi NPP ürünü (VNP21A1N) 2 Kasım 2026'da bittiği için yok.
URUNLER = {"MOD11A1": ("terra", "061", ".hdf"), "MYD11A1": ("aqua", "061", ".hdf"),
           "VJ121A1N": ("noaa20", "002", ".h5"), "VJ221A1N": ("noaa21", "002", ".h5")}
R = 6371007.181
KARO = 1111950.5197665
PIKSEL = KARO / 1200
X0, Y0 = -20015109.354, 10007554.677
CEVRE_KM = 5  # yerel fark: noktanın pikseli − çevredeki (±5 piksel) açık piksellerin ortancası


def sinuzoidal(enlem, boylam):
    """(h, v, satır, sütun) — MODIS sinüzoidal ızgarası, 1 km."""
    x = R * math.radians(boylam) * math.cos(math.radians(enlem))
    y = R * math.radians(enlem)
    h, v = int((x - X0) // KARO), int((Y0 - y) // KARO)
    return h, v, int(((Y0 - y) - v * KARO) // PIKSEL), int(((x - X0) - h * KARO) // PIKSEL)


def _istek(url, basliklar=None, deneme=4):
    for i in range(deneme):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "ayaz-erken-uyari/1.0", **(basliklar or {})})
            with urllib.request.urlopen(req, timeout=180) as r:
                return r.read()
        except Exception:
            if i == deneme - 1:
                raise
            time.sleep(5 * (i + 1))


def ara(urun, gun, karolar):
    """O günün ilgili karo dosyalarının indirme adresleri: {(h,v): url}."""
    _, surum, uzanti = URUNLER[urun]
    q = urllib.parse.urlencode({"short_name": urun, "version": surum, "page_size": 50,
                                "temporal": f"{gun}T00:00:00Z,{gun}T23:59:59Z", "bounding_box": "32.5,36.0,36.6,37.5"})
    d = json.loads(_istek(CMR + "?" + q))
    out = {}
    for e in d["feed"]["entry"]:
        hv = e["title"].split(".")[2]  # h20v05
        k = (int(hv[1:3]), int(hv[4:6]))
        if k in karolar:
            for l in e["links"]:
                if l["href"].startswith("https://data.lpdaac") and l["href"].endswith(uzanti):
                    out[k] = l["href"]
    return out


def cikar(yol, konumlar):
    """{nokta_id: {"lst_c", "yerel_fark_c", "saat"}} — QC: iyi kalite (bit 0-1 = 00) ya da başka kalite (01) ama
    LST hatası ≤ 2 K (bit 6-7 ≤ 01); bulutlu ve kalitesiz pikseller atılır."""
    import numpy as np
    from pyhdf.SD import SD, SDC
    f = SD(yol, SDC.READ)
    try:
        lst = f.select("LST_Night_1km").get().astype("float64")
        qc = f.select("QC_Night").get()
        saat = f.select("Night_view_time").get().astype("float64")
    finally:
        f.end()
    q = qc.astype("int32")
    iyi = (lst > 0) & (((q & 0b11) == 0) | (((q & 0b11) == 1) & (((q >> 6) & 0b11) <= 1)))
    c = np.where(iyi, lst * 0.02 - 273.15, np.nan)
    out = {}
    for nid, (r, s) in konumlar.items():
        if not iyi[r, s]:
            continue
        p = CEVRE_KM
        cevre = c[max(0, r - p):r + p + 1, max(0, s - p):s + p + 1]
        if np.count_nonzero(~np.isnan(cevre)) < 30:
            continue
        out[nid] = {"lst_c": round(float(c[r, s]), 2), "yerel_fark_c": round(float(c[r, s] - np.nanmedian(cevre)), 2),
                    "saat": round(float(saat[r, s]) * 0.1, 1)}
    return out


def cikar_viirs(yol, konumlar, gunluk=None):
    """VIIRS VJ121A1N / VJ221A1N (HDF5). Alanlar ada göre bulunur (LST_1KM, QC, View_Time, varsa LST_err); ölçek ve boş
    değer dosyanın kendi özniteliklerinden okunur. QC bit 0-1: 00 iyi, 01 başka kalite (yalnız LST hatası ≤ 2 K ise kabul;
    hata alanı yoksa atılır), 10 bulut, 11 üretilmedi."""
    import h5py
    import numpy as np
    alan = {}
    with h5py.File(yol, "r") as f:
        def bul(ad, nesne):
            if isinstance(nesne, h5py.Dataset):
                alan.setdefault(ad.split("/")[-1], nesne)
        f.visititems(bul)
        if gunluk:
            gunluk("viirs alanları: " + ", ".join(sorted(alan))[:300])

        def oku(ad):
            d = alan[ad]
            ham = d[()].astype("float64")
            bos = next((v for k, v in d.attrs.items() if k.lower() == "_fillvalue"), None)
            olc = float(np.ravel(d.attrs.get("scale_factor", [1.0]))[0])
            kay = float(np.ravel(d.attrs.get("add_offset", [0.0]))[0])
            gecersiz = np.zeros(ham.shape, bool) if bos is None else (ham == float(np.ravel(bos)[0]))
            return np.where(gecersiz, np.nan, ham * olc + kay), d[()]
        lst, ham_lst = oku("LST_1KM")
        alan_ozn = dict(alan["LST_1KM"].attrs)
        qc = alan["QC"][()].astype("int32")
        hata = oku("LST_err")[0] if "LST_err" in alan else None
        saat = oku("View_Time")[0] if "View_Time" in alan else None
    zorunlu = qc & 0b11
    # Dosyada LST_err yoksa (VJ121A1N/VJ221A1N 002) yalnız "iyi" (00) pikseller alınır; "başka kalite" atılır.
    kabul = (zorunlu == 0) if hata is None else ((zorunlu == 0) | ((zorunlu == 1) & (np.nan_to_num(hata, nan=99) <= 2)))
    iyi = (ham_lst > 0) & ~np.isnan(lst) & kabul
    if gunluk:
        gunluk("viirs QC: iyi %d, başka %d, bulut %d, yok %d piksel; LST öznitelik %s" % (
            int((zorunlu == 0).sum()), int((zorunlu == 1).sum()), int((zorunlu == 2).sum()), int((zorunlu == 3).sum()),
            {k: str(v)[:20] for k, v in alan_ozn.items()}))
    c = np.where(iyi, lst - 273.15, np.nan)
    out = {}
    for nid, (r, s) in konumlar.items():
        if not iyi[r, s]:
            continue
        p = CEVRE_KM
        cevre = c[max(0, r - p):r + p + 1, max(0, s - p):s + p + 1]
        if np.count_nonzero(~np.isnan(cevre)) < 30:
            continue
        out[nid] = {"lst_c": round(float(c[r, s]), 2), "yerel_fark_c": round(float(c[r, s] - np.nanmedian(cevre)), 2),
                    "saat": round(float(saat[r, s]), 1) if saat is not None and not np.isnan(saat[r, s]) else None}
    return out


def calistir(noktalar, bas, son, cikti, gunluk=print, basliklar=None):
    konum = {}
    for n in noktalar:
        h, v, r, s = sinuzoidal(n["enlem"], n["boylam"])
        konum.setdefault((h, v), {})[n["id"]] = (r, s)
    yapilan = set()
    if os.path.exists(cikti):
        with open(cikti, encoding="utf-8") as f:
            for satir in f:
                k = json.loads(satir)
                yapilan.add((k["gece"], k["uydu"]))
    os.makedirs(os.path.dirname(cikti), exist_ok=True)
    gun = bas
    with open(cikti, "a", encoding="utf-8") as out, tempfile.TemporaryDirectory() as gecici:
        while gun <= son:
            for urun, (uydu, surum, uzanti) in URUNLER.items():
                # MODIS gün dosyası UTC günüdür: Terra gecesi (~19:30 UTC) o akşam, Aqua (~22:30 UTC) da o akşam.
                if (gun.isoformat(), uydu) in yapilan:
                    continue
                kayit = {"gece": gun.isoformat(), "uydu": uydu, "urun": urun + "." + surum, "noktalar": {}}
                try:
                    adresler = ara(urun, gun.isoformat(), set(konum))
                    if not adresler:  # dosya henüz yayımlanmadı (1-3 gün gecikme): kaydetme, sonra yeniden dene
                        gunluk(f"{gun} {uydu}: dosya yok, sonra denenecek")
                        continue
                    for k, url in adresler.items():
                        yol = os.path.join(gecici, "d" + uzanti)
                        with open(yol, "wb") as f:
                            f.write(_istek(url, basliklar))
                        kayit["noktalar"].update(cikar(yol, konum[k]) if uzanti == ".hdf" else cikar_viirs(yol, konum[k], gunluk))
                        os.remove(yol)
                except Exception as e:  # bir günün hatası diğerlerini durdurmaz
                    gunluk(f"{gun} {uydu}: {type(e).__name__}: {e}"[:200])
                    continue
                out.write(json.dumps(kayit, ensure_ascii=False) + "\n")
                out.flush()
                gunluk(f"{gun} {uydu}: {len(kayit['noktalar'])} nokta")
            gun += timedelta(days=1)


def main(argv=None):
    from erken_uyari.toplayici import noktalar
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--bas", required=True)
    ap.add_argument("--son", required=True)
    ap.add_argument("--cikti", default="veri/uydu/lst_gece.jsonl")
    a = ap.parse_args(argv)
    tok = os.environ.get("EARTHDATA_TOKEN")
    calistir(noktalar(), date.fromisoformat(a.bas), date.fromisoformat(a.son), a.cikti,
             basliklar={"Authorization": "Bearer " + tok} if tok else None)


if __name__ == "__main__":
    main()
