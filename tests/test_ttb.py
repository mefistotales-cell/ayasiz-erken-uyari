import json

import pytest
from datetime import datetime, timedelta

from erken_uyari import ttb
from erken_uyari.ortak import TR

def _sayfa(kayitlar):
    return "<script>let allStations = " + json.dumps(kayitlar) + ";\nlet x=1;</script>"

def _ist(zaman, t, tmin=None):
    return {"id": "00204B79", "name": "Hacıbozan", "lat": 36.926216, "lon": 35.002622, "altitude": 12.7,
            "max_date": zaman.strftime("%Y-%m-%d %H:%M:%S"), "temp": t, "temp_min": tmin, "humidity": 99.2,
            "device_name": "iMetos 3.3"}

def test_ayikla_bos_yuva_ve_saat_dilimi():
    z = datetime(2026, 12, 16, 8, 0, tzinfo=TR)
    k = ttb.ayikla(_sayfa([_ist(z, 9.2, 9.0), {"id": "", "lat": None}]))
    assert len(k) == 1 and k[0]["zaman"] == "2026-12-16T08:00:00+03:00" and k[0]["saat_en_dusuk_c"] == 9.0

def test_en_yakin_nokta_hacibozan():
    nid, km = ttb.en_yakin_nokta(36.926216, 35.002622, ttb.ayar_noktalar())
    assert nid == "hacibozan" and km < 2

def test_gece_en_dusugu_ve_tekrar_yok(tmp_path):
    bas = datetime(2026, 12, 15, 18, 0, tzinfo=TR)
    for i in range(16):  # 18:00 – 09:00 saatlik
        z = bas + timedelta(hours=i)
        r = ttb.calistir(str(tmp_path), html=_sayfa([_ist(z, 5.0 - (i == 10) * 4, 4.8 - (i == 10) * 4.5)]))
    assert r["yeni_kayit"] == 1
    assert ttb.calistir(str(tmp_path), html=_sayfa([_ist(z, 1.0)]))["yeni_kayit"] == 0
    g = json.load(open(tmp_path / "gozlem" / "ttb_gece.json"))
    assert g["geceler"]["00204B79"]["2026-12-15"]["en_dusuk_c"] == pytest.approx(0.3)
    assert g["istasyonlar"]["00204B79"]["en_yakin_nokta"] == "hacibozan"
