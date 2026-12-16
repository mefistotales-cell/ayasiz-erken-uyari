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


def test_kalite_sicrama_ve_takili():
    from datetime import datetime, timedelta
    from erken_uyari import ttb
    from erken_uyari.ortak import TR
    b = datetime(2026, 12, 15, 18, tzinfo=TR)
    l = [{"_z": b + timedelta(hours=i), "sicaklik_c": 5.0, "nem_yuzde": 80} for i in range(7)]
    l[2] = dict(l[2], sicaklik_c=14.0, nem_yuzde=60)
    ttb.kalite(l)
    assert "sicrama" in l[2]["_kalite"] and "takili" not in l[6]["_kalite"]
    l2 = [{"_z": b + timedelta(hours=i), "sicaklik_c": 5.0, "nem_yuzde": 80} for i in range(7)]
    ttb.kalite(l2)
    assert "takili" in l2[5]["_kalite"] and "takili" not in l2[4]["_kalite"]


def test_sureklilik(tmp_path):
    import json
    from datetime import datetime, timedelta, timezone
    from erken_uyari import ttb
    from erken_uyari.ortak import TR
    yol = tmp_path / "ttb.jsonl"
    b = datetime(2026, 12, 15, 18, tzinfo=TR)
    with open(yol, "w") as f:
        for i in range(16):
            f.write(json.dumps({"id": "A", "ad": "A", "zaman": (b + timedelta(hours=i)).isoformat(), "sicaklik_c": 5.0 - i * 0.1,
                                "nem_yuzde": 80 + i}) + "\n")
    s = ttb.sureklilik(str(yol), {"baslangic_saat": 18, "bitis_saat": 9}, datetime(2026, 12, 16, 7, 30, tzinfo=timezone.utc))
    g = s["A"]["geceler"]["2026-12-15"]
    assert g["sayilir"] and g["dilim"] == 4 and g["okuma"] == 16
    assert s["A"]["durum"] == "tamam"


def test_sayfa_bos_gelince_istasyon_listeden_dusmez(tmp_path):
    z = datetime(2026, 12, 16, 17, 0, tzinfo=TR)
    ttb.calistir(str(tmp_path), html=_sayfa([_ist(z, 14.0)]))
    r = ttb.calistir(str(tmp_path), html=_sayfa([_ist(z + timedelta(hours=1), None)]))  # sayfa sıcaklığı null
    g = json.load(open(tmp_path / "gozlem" / "ttb_gece.json"))
    assert r["istasyon"] == 1 and r["sayfada_olcumlu"] == 0
    assert g["istasyonlar"]["00204B79"]["en_yakin_nokta"] == "hacibozan"
    assert g["son_olcum"]["00204B79"]["sicaklik_c"] == 14.0


def test_null_alan_kayda_yazilmaz():
    z = datetime(2026, 12, 16, 8, 0, tzinfo=TR)
    k = ttb.ayikla(_sayfa([_ist(z, 9.2, None)]))[0]
    assert "saat_en_dusuk_c" not in k and None not in k.values()


def test_sayfa_bos_gelince_yeniden_okunur(monkeypatch):
    z = datetime(2026, 12, 16, 17, 0, tzinfo=TR)
    sayfalar = iter([_sayfa([_ist(z, None)]), _sayfa([_ist(z, 13.5)])])
    monkeypatch.setattr(ttb, "sayfa_getir", lambda: next(sayfalar))
    bekleme = []
    k, _ = ttb.sayfa_oku(bekle=bekleme.append)
    assert k[0]["sicaklik_c"] == 13.5 and bekleme == [ttb.BEKLE_SN]


def test_teshis_haberlesme_ve_veri():
    simdi = datetime(2026, 12, 16, 18, 0, tzinfo=TR)
    eski, yeni = (simdi - timedelta(hours=12)).isoformat(), (simdi - timedelta(minutes=5)).isoformat()
    assert ttb.teshis({"son_veri": yeni, "son_haberlesme": yeni}, simdi) == "tamam"
    assert ttb.teshis({"son_veri": eski, "son_haberlesme": yeni}, simdi).startswith("cihaz haberleşiyor")
    assert ttb.teshis({"son_veri": eski, "son_haberlesme": eski}, simdi).startswith("cihaz haberleşmiyor")


def test_cihaz_bilgisi_sicaklik_bos_olsa_da():
    z = datetime(2026, 12, 16, 5, 45, tzinfo=TR)
    i = dict(_ist(z, None), last_communication="2026-12-16 05:52:46", battery=None)
    c = ttb.cihaz_bilgisi(_sayfa([i]))["00204B79"]
    assert c["son_haberlesme"] == "2026-12-16T05:52:46+03:00" and "pil_mv" not in c
