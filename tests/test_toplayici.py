from datetime import date, datetime, timezone

from erken_uyari import ens, gozlem, modeller
from erken_uyari.ortak import ayar


def test_ens_gece_dilimleri_pencereyi_kapatir():
    p = ayar("esikler.json")["gece_penceresi"]
    k = datetime(2026, 12, 15, 0, tzinfo=timezone.utc)
    # 15 Aralık gecesi: 15:00–06:00 UTC, beş 3 saatlik dilim
    assert ens.gece_dilimleri(k, date(2026, 12, 15), p) == [18, 21, 24, 27, 30]


def test_gefs_ve_aifs_adimlari():
    p = ayar("esikler.json")["gece_penceresi"]
    k = datetime(2026, 12, 15, 12, tzinfo=timezone.utc)
    assert modeller.gefs_dilimleri(k, date(2026, 12, 17), p) == [54, 60, 66]
    assert modeller.aifs_adimlari(k, date(2026, 12, 17), p) == [54, 60, 66]


def test_ozet_olasilik_ve_guven():
    e = ayar("esikler.json")
    o = ens.ozet([-2.0] * 25 + [3.0] * 25, e)
    assert o["olasilik_yuzde"]["le_0"] == 50 and o["guven"] == "dusuk"
    assert ens.ozet([1.0, 1.2, 1.4], e)["guven"] == "yuksek"


def test_gece_enkucugu_eksik_geceyi_atar():
    p = ayar("esikler.json")["gece_penceresi"]
    bas = int(datetime(2026, 12, 15, 15, tzinfo=timezone.utc).timestamp())
    tam = [{"icaoId": "LTDB", "obsTime": bas + i * 1800, "temp": 5 - i * 0.1} for i in range(31)]
    eksik = [{"icaoId": "LTAF", "obsTime": bas + i * 1800, "temp": 5} for i in range(8)]
    s = gozlem.gece_enkucukleri(tam + eksik, p, 12)
    assert s["LTDB"]["2026-12-15"]["en_dusuk_c"] == 2.0 and "LTAF" not in s


def test_gefs_idx_araligi():
    idx = "13:100:d=2026121500:TMP:2 m above ground:30 hour fcst:ENS=+1\n14:200:d=2026121500:TMIN:2 m above ground:24-30 hour min fcst:ENS=+1\n15:350:d=x:TMAX:2 m above ground:24-30 hour max fcst:\n"
    assert modeller._gefs_aralik(idx, 30) == (200, 349)
