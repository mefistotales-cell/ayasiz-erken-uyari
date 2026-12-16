import json
from datetime import datetime, timezone

from erken_uyari import saglik
from erken_uyari.dogrulama import olay_tablosu
from erken_uyari.toplayici import _pencere_bas


def test_saglik_gecikme_ve_hata(tmp_path):
    saglik.gecmise_ekle(str(tmp_path), {"calisma": "2026-12-15T09:35Z", "kaynaklar": {
        "met": {"durum": "tamam"}, "ens": {"durum": "tamam", "kosu": "2026-12-15T00Z"}, "ttb": {"durum": "tamam"}}})
    saglik.gecmise_ekle(str(tmp_path), {"calisma": "2026-12-15T21:35Z", "kaynaklar": {
        "met": {"durum": "hata", "hata": "HTTPError: 503"}, "ens": {"durum": "tamam", "kosu": "2026-12-15T12Z"}}})
    s = saglik.ozet(str(tmp_path), datetime(2026, 12, 16, 7, 0, tzinfo=timezone.utc))
    k = s["kaynaklar"]
    assert k["met"]["durum"] == "hata_suruyor" and k["met"]["hata_7g"] == 1 and k["met"]["son_basarili"] == "2026-12-15T09:35Z"
    assert k["ens"]["durum"] == "tamam" and k["ens"]["kosu"] == "2026-12-15T12Z"
    assert k["ttb"]["durum"] == "gecikmis"  # 3 saatten eski
    assert set(s["sorunlu"]) == {"met", "ttb"}
    assert "gefs" in s["hic_calismamis"]


def test_olay_tablosu():
    t = olay_tablosu([(True, True)] * 6 + [(False, True)] * 4 + [(True, False)] * 2 + [(False, False)] * 8)
    assert (t["olay"], t["yakalanan"], t["kacan"], t["yanlis_alarm"]) == (10, 6, 4, 2)
    assert t["kacirma_orani"] == 0.4 and t["yanlis_alarm_orani"] == 0.25 and t["bos_gece_alarm_orani"] == 0.2
    lo, hi = t["kacirma_ga95"]
    assert lo < 0.4 < hi


def test_pencere_bas_yerel_18():
    b = _pencere_bas("2026-12-15", {"baslangic_saat": 18, "bitis_saat": 9})
    assert b.astimezone(timezone.utc) == datetime(2026, 12, 15, 15, 0, tzinfo=timezone.utc)
