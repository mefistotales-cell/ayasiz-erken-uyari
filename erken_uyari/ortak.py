"""Ortak yardımcılar: ayarlar, saat dilimi, nazik HTTP istemcisi (aynı sunucuya saniyede en çok bir istek)."""
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import timedelta, timezone

KOK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TR = timezone(timedelta(hours=3))  # Türkiye 2016'dan beri yıl boyu UTC+3
UA = "ayaz-erken-uyari/1.0 (cukurovadefteri.com; bilgi@cukurovadefteri.com)"

_son_istek = {}


def ayar(ad):
    with open(os.path.join(KOK, "config", ad), encoding="utf-8") as f:
        return json.load(f)


def json_getir(url, zaman_asimi=60, deneme=3):
    """JSON getirir. Aynı ana makineye istekler arasında en az 1 sn bekler; geçici hatada artan beklemeyle yeniden dener."""
    host = urllib.parse.urlparse(url).netloc
    son_hata = None
    for i in range(deneme):
        bekle = 1.0 - (time.time() - _son_istek.get(host, 0))
        if bekle > 0:
            time.sleep(bekle)
        istek = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(istek, timeout=zaman_asimi) as y:
                veri = json.load(y)
            _son_istek[host] = time.time()
            return veri
        except urllib.error.HTTPError as e:
            _son_istek[host] = time.time()
            son_hata = e
            if e.code not in (429, 500, 502, 503, 504):
                raise
        except (urllib.error.URLError, TimeoutError) as e:
            _son_istek[host] = time.time()
            son_hata = e
        time.sleep(5 * (i + 1))
    raise son_hata


def yaz_json(yol, veri):
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    gecici = yol + ".tmp"
    with open(gecici, "w", encoding="utf-8") as f:
        json.dump(veri, f, ensure_ascii=False, indent=1)
    os.replace(gecici, yol)
