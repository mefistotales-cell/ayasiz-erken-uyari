"""Noktaların durağan arazi özellikleri: yükseklik, yerel çukur/sırt konumu, eğim ve arazi örtüsü.

Kaynaklar (hesap gerektirmez, AWS açık veri):
- Copernicus DEM GLO-30 (TanDEM-X radar uydusu, ~30 m). Lisans: © DLR e.V. 2010-2014 ve © Airbus Defence and Space
  GmbH 2014-2018, Copernicus programı kapsamında ücretsiz kullanım. s3://copernicus-dem-30m
- ESA WorldCover 10 m 2021 v200 (Sentinel-1 ve Sentinel-2). Lisans: CC BY 4.0. s3://esa-worldcover

Çıktı (config/statik/noktalar.json) yalnız betimleyicidir: tahmini DEĞİŞTİRMEZ. Çukur (TPI < 0) soğuk hava birikimine
aday yerdir; etkisi ancak gözlemle (METAR, ileride uydu yüzey sıcaklığı) doğrulanınca kullanılır.

Kullanım: python3 -m erken_uyari.uydu.statik [--cikti config/statik/noktalar.json]
"""
import argparse
import json
import math
import os

KOK = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEM_URL = ("/vsicurl/https://copernicus-dem-30m.s3.amazonaws.com/Copernicus_DSM_COG_10_{ns}{la:02d}_00_{ew}{lo:03d}_00_DEM/"
           "Copernicus_DSM_COG_10_{ns}{la:02d}_00_{ew}{lo:03d}_00_DEM.tif")
WC_URL = ("/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/"
          "ESA_WorldCover_10m_2021_v200_{ns}{la:02d}{ew}{lo:03d}_Map.tif")
WC_SINIF = {10: "ağaç", 20: "çalı", 30: "çayır", 40: "tarla", 50: "yerleşim", 60: "çıplak", 70: "kar/buz",
            80: "su", 90: "sulak alan", 95: "mangrov", 100: "yosun/liken"}


def _gdal_ortam():
    os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")
    os.environ.setdefault("CPL_VSIL_CURL_ALLOWED_EXTENSIONS", ".tif")
    ca = "/root/.ccr/ca-bundle.crt"
    if os.path.exists(ca):
        os.environ.setdefault("CURL_CA_BUNDLE", ca)


def _pencere(url_kalip, karo_derece, enlem, boylam, yaricap_m):
    """Noktanın çevresindeki (±yaricap) pikselleri, gerekirse komşu karolardan birleştirerek okur."""
    import rasterio
    from rasterio.merge import merge
    dlat = yaricap_m / 111320.0
    dlon = yaricap_m / (111320.0 * math.cos(math.radians(enlem)))
    sinir = (boylam - dlon, enlem - dlat, boylam + dlon, enlem + dlat)
    karolar = set()
    for la in (sinir[1], sinir[3]):
        for lo in (sinir[0], sinir[2]):
            karolar.add((math.floor(la / karo_derece) * karo_derece, math.floor(lo / karo_derece) * karo_derece))
    kaynaklar = []
    for la, lo in sorted(karolar):
        url = url_kalip.format(ns="N" if la >= 0 else "S", la=abs(int(la)), ew="E" if lo >= 0 else "W", lo=abs(int(lo)))
        try:
            kaynaklar.append(rasterio.open(url))
        except rasterio.errors.RasterioIOError:
            pass  # deniz karosu yok
    if not kaynaklar:
        return None, None
    try:
        dizi, donusum = merge(kaynaklar, bounds=sinir)
    finally:
        for k in kaynaklar:
            k.close()
    return dizi[0], donusum


def arazi(enlem, boylam):
    import numpy as np
    from rasterio.transform import rowcol
    z, t = _pencere(DEM_URL, 1, enlem, boylam, 5000)
    if z is None:
        return None
    z = z.astype("float64")
    z[z < -100] = np.nan
    r, c = rowcol(t, boylam, enlem)
    h = float(z[r, c])
    py = abs(t.e) * 111320.0
    px = t.a * 111320.0 * math.cos(math.radians(enlem))
    yy, xx = np.mgrid[0:z.shape[0], 0:z.shape[1]]
    uzak = np.hypot((yy - r) * py, (xx - c) * px)

    def tpi(m):
        return round(h - float(np.nanmean(z[uzak <= m])), 1)

    dzdx = (z[r, c + 1] - z[r, c - 1]) / (2 * px)
    dzdy = (z[r + 1, c] - z[r - 1, c]) / (2 * py)
    return {"rakim_m": round(h, 1), "tpi_500m_m": tpi(500), "tpi_2km_m": tpi(2000), "tpi_5km_m": tpi(5000),
            "egim_derece": round(math.degrees(math.atan(math.hypot(dzdx, dzdy))), 1),
            "cevre_5km_en_alcak_m": round(float(np.nanmin(z[uzak <= 5000])), 1),
            "cevre_5km_en_yuksek_m": round(float(np.nanmax(z[uzak <= 5000])), 1)}


def ortu(enlem, boylam):
    import numpy as np
    from rasterio.transform import rowcol
    w, t = _pencere(WC_URL, 3, enlem, boylam, 500)
    if w is None:
        return None
    r, c = rowcol(t, boylam, enlem)
    py = abs(t.e) * 111320.0
    px = t.a * 111320.0 * math.cos(math.radians(enlem))
    yy, xx = np.mgrid[0:w.shape[0], 0:w.shape[1]]
    icinde = w[np.hypot((yy - r) * py, (xx - c) * px) <= 500]
    icinde = icinde[icinde > 0]
    paylar = {WC_SINIF.get(int(k), str(k)): round(100.0 * int(v) / len(icinde), 1)
              for k, v in zip(*np.unique(icinde, return_counts=True))}
    return {"noktada": WC_SINIF.get(int(w[r, c]), str(int(w[r, c]))),
            "cevre_500m_yuzde": dict(sorted(paylar.items(), key=lambda x: -x[1]))}


def hesapla(noktalar, gunluk=print):
    _gdal_ortam()
    cikis = {}
    for n in noktalar:
        a, o = arazi(n["enlem"], n["boylam"]), ortu(n["enlem"], n["boylam"])
        cikis[n["id"]] = {"ad": n["ad"], "enlem": n["enlem"], "boylam": n["boylam"], "arazi": a, "ortu": o}
        gunluk("%-12s rakım %s m, TPI 2 km %s m, %s" % (n["id"], a and a["rakim_m"], a and a["tpi_2km_m"], o and o["noktada"]))
    return cikis


def main(argv=None):
    from erken_uyari.toplayici import noktalar
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--cikti", default=os.path.join(KOK, "config", "statik", "noktalar.json"))
    a = ap.parse_args(argv)
    veri = {"kaynak_turu": "uydu",
            "kaynaklar": ["Copernicus DEM GLO-30 (TanDEM-X; © DLR e.V. 2010-2014, © Airbus Defence and Space GmbH 2014-2018)",
                          "ESA WorldCover 10 m 2021 v200 (CC BY 4.0)"],
            "aciklama": "TPI = nokta yüksekliği − çevre ortalaması (m); eksi değer çukur, soğuk hava birikimine aday. "
                        "Betimleyicidir, tahmini değiştirmez; etkisi gözlemle doğrulanınca kullanılacak.",
            "noktalar": hesapla(noktalar())}
    os.makedirs(os.path.dirname(a.cikti), exist_ok=True)
    with open(a.cikti, "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=1)
    print("yazıldı:", a.cikti)


if __name__ == "__main__":
    main()
