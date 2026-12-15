import json
from datetime import datetime, timezone

from ayaz import topluluk
from erken_uyari import kalibrasyon as k


def test_seviye_kurali_yuzde_30():
    a = k.ayar("kalibrasyon.json")
    assert a["uyari_olasiligi"] == 0.30
    assert k.degerlendir([12.0] * 50)["seviye"] == "dusuk"
    assert k.degerlendir([-3.0] * 50)["seviye"] == "yuksek"
    o = k.degerlendir([3.0] * 50)
    assert o["seviye"] == "orta" and o["don_olasilik_yuzde"] < 30 <= o["ayaz_olasilik_yuzde"]


def test_olasilik_tekduze_ve_sapma_kaydirir():
    u = [1.0 + 0.1 * i for i in range(50)]
    ham = k.degerlendir(u)
    soguk = k.degerlendir(u, sapma=1.5)  # model 1,5 °C sıcak yanlı → düzeltme soğutur
    assert soguk["don_olasilik_yuzde"] > ham["don_olasilik_yuzde"]
    assert soguk["yontem"] == "duzeltmeli" and ham["yontem"] == "duzeltmesiz"
    assert ham["p10_c"] < ham["p50_c"] < ham["p90_c"]


def test_istasyon_sapmasi_yalniz_onceki_geceler():
    kay = [{"kaynak": "ens", "istasyon": "LTDB", "gece": f"2026-12-{g:02d}", "kosu": f"2026-12-{g:02d}T12Z",
            "uyeler": [5.0] * 50, "olcum_c": 4.0} for g in range(1, 8)]
    kay.append({"kaynak": "ens", "istasyon": "LTDB", "gece": "2026-12-20", "kosu": "x", "uyeler": [50.0] * 50, "olcum_c": 0.0})
    assert k.istasyon_sapmasi(kay, "LTDB", "2026-12-10") == 1.0
    assert k.istasyon_sapmasi(kay[:3], "LTDB", "2026-12-10") is None  # 5 geceden az


def test_uygula_seviyeyi_ens_ile_verir(tmp_path):
    d = tmp_path / "tahmin" / "2026-12-15"
    d.mkdir(parents=True)
    (d / "12Z-ens.json").write_text(json.dumps({"kosu": "2026-12-15T12Z", "noktalar": {
        "mut": {"2026-12-16": {"uyeler": [-2.0] * 50}}}}))
    v = topluluk.yukle(str(tmp_path), datetime(2026, 12, 16, 3, tzinfo=timezone.utc))
    noktalar = [{"id": "mut", "don": {"geceler": [
        {"gece": "2026-12-16", "en_dusuk_c": 4.0, "seviye": "dusuk"},
        {"gece": "2026-12-17", "en_dusuk_c": 1.0, "seviye": "orta"}]}}]
    assert topluluk.uygula(noktalar, v) == 1
    g1, g2 = noktalar[0]["don"]["geceler"]
    assert g1["seviye"] == "yuksek" and g1["seviye_met"] == "dusuk" and g1["seviye_kaynagi"] == "ens_kalibre"
    assert g2["seviye"] == "orta" and g2["seviye_kaynagi"] == "met"
    assert noktalar[0]["don"]["en_kotu"]["gece"] == "2026-12-16"


def test_eski_topluluk_kullanilmaz(tmp_path):
    d = tmp_path / "tahmin" / "2026-12-10"
    d.mkdir(parents=True)
    (d / "12Z-ens.json").write_text(json.dumps({"kosu": "2026-12-10T12Z", "noktalar": {}}))
    assert topluluk.yukle(str(tmp_path), datetime(2026, 12, 16, tzinfo=timezone.utc)) is None
    assert topluluk.yukle(None, datetime(2026, 12, 16, tzinfo=timezone.utc)) is None
