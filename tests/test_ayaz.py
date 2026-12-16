"""Ayaz (don ve kuraklık bülteni): ağsız birim testleri."""
import math
import json
from datetime import date, datetime, timedelta, timezone

import pytest

from ayaz import calistir, don, kuraklik
from ayaz.ortak import TR, ayar


def _met(baslangic, sicakliklar, adim_saat=1, bulut=10.0, ruzgar=1.0, yagis=0.0):
    ts = []
    for i, t in enumerate(sicakliklar):
        z = baslangic + timedelta(hours=i * adim_saat)
        anahtar = "next_1_hours" if adim_saat == 1 else "next_6_hours"
        ts.append({"time": z.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                   "data": {"instant": {"details": {"air_temperature": t, "cloud_area_fraction": bulut, "wind_speed": ruzgar, "relative_humidity": 80.0}},
                            anahtar: {"details": {"precipitation_amount": yagis}}}})
    return {"properties": {"timeseries": ts}}


ESIK = ayar("esikler.json")


def test_seviye_esikleri():
    assert don.seviye_bul(-0.5, ESIK) == "yuksek"
    assert don.seviye_bul(0.0, ESIK) == "yuksek"
    assert don.seviye_bul(1.9, ESIK) == "orta"
    assert don.seviye_bul(2.0, ESIK) == "orta"
    assert don.seviye_bul(2.1, ESIK) == "dusuk"


def test_gece_penceresi_en_dusuk_ve_radyasyon_isareti():
    bas = datetime(2026, 12, 15, 12, tzinfo=TR)
    # 12:00'dan başlayan 48 saat: ilk gece 03:00'te -1.2, gündüz 20 °C
    sic = []
    for i in range(48):
        z = bas + timedelta(hours=i)
        sic.append(-1.2 if (z.day == 16 and z.hour == 3) else (5.0 if 18 <= z.hour or z.hour <= 9 else 20.0))
    g = don.geceler(_met(bas, sic), ESIK, simdi=bas)
    assert g[0]["gece"] == "2026-12-15"
    assert g[0]["en_dusuk_c"] == -1.2 and g[0]["saat"] == "03:00"
    assert g[0]["seviye"] == "yuksek"
    assert g[0]["acik_sakin"] is True  # bulut %10, rüzgâr 1 m/s


def test_sabah_erken_saatte_icinde_bulunulan_gece_dunun_tarihiyle_baslar():
    bas = datetime(2026, 12, 16, 2, tzinfo=TR)
    g = don.geceler(_met(bas, [3.0] * 40), ESIK, simdi=bas)
    assert g[0]["gece"] == "2026-12-15"


def test_yagis_toplami_cift_saymaz():
    bas = datetime(2026, 12, 15, 0, tzinfo=TR)
    met = _met(bas, [5.0] * 24, yagis=0.5)
    assert don.yagis_toplami(met, gun=7) == 12.0


def test_ra_fao56_ornek_8():
    # FAO-56 örnek 8: 20° G enlem, 3 Eylül (gün 246) için Ra = 32,2 MJ m-2 gün-1
    assert kuraklik.ra_mj(-20.0, 246) == pytest.approx(32.2, abs=0.1)


def test_hargreaves_mantikli_aralikta():
    et0 = kuraklik.et0_hargreaves(30.0, 18.0, 37.0, date(2026, 7, 15))
    assert 5.0 < et0 < 8.0
    assert kuraklik.et0_hargreaves(14.0, 6.0, 37.0, date(2026, 12, 15)) < 2.0


def _power(gunler):
    p = {k: {} for k in kuraklik.PARAMETRELER}
    for g, (a, b, c) in gunler.items():
        anahtar = g.strftime("%Y%m%d")
        p["T2M_MAX"][anahtar], p["T2M_MIN"][anahtar], p["PRECTOTCORR"][anahtar] = a, b, c
    return {"properties": {"parameter": p}}


def test_eksik_deger_atlanir_ve_az_gunde_hesap_yapilmaz():
    bit = date(2026, 12, 12)
    gunler = {bit - timedelta(days=k): (15.0, 5.0, 1.0) for k in range(30)}
    gunler[bit] = (-999.0, 5.0, 1.0)
    t = kuraklik.gunluk_tablo(_power(gunler))
    assert bit not in t and len(t) == 29
    assert kuraklik.acik_hesapla(t, bit - timedelta(days=1), 37.0) is not None
    for k in range(1, 5):
        t.pop(bit - timedelta(days=k))
    assert kuraklik.acik_hesapla(t, bit - timedelta(days=1), 37.0) is None


def test_yuzdelik_ve_seviye():
    assert kuraklik.yuzdelik(10, list(range(20))) == 52.5
    assert kuraklik.seviye(95) == "yuksek"
    assert kuraklik.seviye(80) == "orta"
    assert kuraklik.seviye(50) == "dusuk"
    assert kuraklik.seviye(None) == "veri_yok"


def test_degerlendir_kurak_donem_yuksek_cikar():
    bit = date(2026, 12, 12)
    guncel = kuraklik.gunluk_tablo(_power({bit - timedelta(days=k): (20.0, 6.0, 0.0) for k in range(30)}))
    iklim_gun = {}
    for yil in range(2001, 2026):
        for k in range(30):
            iklim_gun[date(yil, 12, 12) - timedelta(days=k)] = (16.0, 8.0, 2.0 + (yil % 5) * 0.2)
    sonuc = kuraklik.degerlendir(guncel, kuraklik.gunluk_tablo(_power(iklim_gun)), 37.0)
    assert sonuc["iklim_yil_sayisi"] == 25
    assert sonuc["yuzdelik"] == 100.0 and sonuc["seviye"] == "yuksek"
    assert sonuc["yagis_mm"] == 0.0 and sonuc["acik_mm"] > 0
    assert not math.isnan(sonuc["et0_mm"])


def test_ozet_kaynaksiz_sayi_uretmez():
    n = [{"ad": "Kozan", "don": {"en_kotu": {"gece": "2026-12-17", "en_dusuk_c": -0.4, "seviye": "yuksek"}},
          "kuraklik": {"seviye": "dusuk"}},
         {"ad": "Mersin", "don": {"en_kotu": {"gece": "2026-12-17", "en_dusuk_c": 6.0, "seviye": "dusuk"}},
          "kuraklik": {"seviye": "orta"}}]
    o = calistir.ozet(n)
    assert "Kozan −0,4 °C" in o["don"] and "Mersin" not in o["don"]
    assert "Mersin (orta)" in o["kuraklik"]
    assert calistir.ozet([])["don"] == "Don tahmini bu çalışmada alınamadı."


def test_bulten_ag_olmadan_hatalari_kaydeder(monkeypatch, tmp_path):
    def patla(*a, **k):
        raise OSError("ağ yok")
    monkeypatch.setattr(don, "met_getir", patla)
    monkeypatch.setattr(kuraklik, "power_getir", patla)
    b = calistir.bulten(simdi=datetime(2026, 12, 15, 6, tzinfo=TR), veri_dizini=str(tmp_path))
    assert {i["il"] for i in b["iller"]} == {"Adana", "Mersin", "Hatay", "Osmaniye"}
    # don her nokta için (35), kuraklık her NASA POWER hücresi için bir kez (14)
    assert len(b["hatalar"]) == 35 + 14
    assert len(b["kuraklik_bolgeleri"]) == 14
    assert all(i["don_seviye"] == "veri_yok" for i in b["iller"])
    assert b["kaynaklar"] and b["uyari_notu"]


def test_nokta_listesi_uc_il_ve_koordinatlar_bolgede():
    noktalar = ayar("istasyonlar.json")["noktalar"]
    assert len({n["id"] for n in noktalar}) == len(noktalar) == 35
    for n in noktalar:
        assert 35.8 < n["enlem"] < 37.6 and 32.5 < n["boylam"] < 36.5
        assert n["il"] in ("Adana", "Mersin", "Hatay", "Osmaniye")


def test_dogrulama_gercek_bicimde_bulteni_kabul_eder_bozugu_reddeder():
    from ayaz import dogrula
    nokta = {"id": "x", "don": {"geceler": [{"en_dusuk_c": 1.0, "seviye": "orta"}]},
             "kuraklik": {"seviye": "dusuk", "et0_mm": 40.0}, "kuraklik_hucre": "h1"}
    b = {"ad": "Ayaz: Don ve Kuraklık Bülteni", "surum": 1, "tarih": "2026-12-15", "uretildi": "x",
         "iller": [{"il": il, "noktalar": [dict(nokta) for _ in range(12)]} for il in ("Adana", "Mersin", "Hatay", "Osmaniye")],
         "hatalar": [], "kaynaklar": [1], "uyari_notu": "n", "ozet": {"don": "a", "kuraklik": "b"},
         "kuraklik_bolgeleri": [{"id": "h1"}]}
    assert dogrula.sorunlar(b, date(2026, 12, 15)) == []
    assert any("eski" in x for x in dogrula.sorunlar(b, date(2026, 12, 20)))
    b["iller"][0]["noktalar"][0] = {"id": "y", "don": {"geceler": [{"en_dusuk_c": 80, "seviye": "orta"}]}}
    assert any("aralık dışı" in x for x in dogrula.sorunlar(b, date(2026, 12, 15)))


def test_ozet_ayni_ilcenin_koylerini_tek_satirda_toplar():
    def n(ad, ilce, tur, c):
        return {"ad": ad, "ilce": ilce, "tur": tur, "il": "Mersin",
                "don": {"en_kotu": {"gece": "2026-12-17", "en_dusuk_c": c, "seviye": "yuksek" if c <= 0 else "orta"}}}
    o = calistir.ozet([n("Tarsus", "Tarsus", "ilce", 0.5), n("Kulak", "Tarsus", "koy", -1.0), n("Egemen", "Tarsus", "koy", -0.2)])
    assert o["don"].count("Tarsus") == 1 and "Tarsus (Kulak) −1,0 °C" in o["don"]


def test_ciy_noktasi_ve_gunluk_ozet():
    assert don.ciy_noktasi(20.0, 100) == 20.0
    assert don.ciy_noktasi(20.0, 50) == pytest.approx(9.3, abs=0.1)
    assert don.ciy_noktasi(5.0, None) is None
    bas = datetime(2026, 12, 15, 0, tzinfo=TR)
    met = _met(bas, [float(h % 24) for h in range(48)])
    g = don.gunler(met)
    assert g[0]["gun"] == "2026-12-15" and g[0]["en_yuksek_c"] == 23.0 and g[0]["en_dusuk_c"] == 0.0
    assert don.anlik(met)["sicaklik_c"] == 0.0


def test_power_hucresi_tarsus_koyleri_ayni():
    a = kuraklik.hucre(36.9177, 34.8928)   # Tarsus
    b = kuraklik.hucre(37.0412, 34.9700)   # Sağlıklı (yaklaşık)
    c = kuraklik.hucre(36.9914, 35.3308)   # Adana
    assert a["id"] == b["id"] and a["enlem"] == 37.0 and a["boylam"] == 35.0
    assert c["id"] != a["id"]


def test_kuraklik_bolgeleri_hucreye_baglar():
    k = {"seviye": "orta", "yuzdelik": 80.0}
    nk = [{"id": "x", "ad": "X", "il": "Mersin", "ilce": "Tarsus", "enlem": 36.9, "boylam": 34.9,
           "kuraklik_hucre": kuraklik.hucre(36.9, 34.9)["id"], "kuraklik": dict(k)},
          {"id": "y", "ad": "Y", "il": "Mersin", "ilce": "Tarsus", "enlem": 37.1, "boylam": 35.1,
           "kuraklik_hucre": kuraklik.hucre(37.1, 35.1)["id"], "kuraklik": dict(k)}]
    b = calistir.kuraklik_bolgeleri(nk)
    assert len(b) == 1 and b[0]["noktalar"] == ["x", "y"] and b[0]["ilceler"] == ["Tarsus"]
    assert "50 km" in b[0]["cozunurluk"]


def test_kaynak_uyumu():
    from ayaz import topluluk
    u = topluluk.uyum({"en_dusuk_c": 0.5}, {"p50_c": 1.0}, {"gefs": {"p50_c": 1.8}, "aifs": {"p50_c": 4.0}})
    assert u["guven"] == "yuksek" and u["fark_c"] == 1.3 and "ecmwf_aifs_anlik" in u
    u = topluluk.uyum({"en_dusuk_c": -2.0}, {"p50_c": 3.0}, {})
    assert u["guven"] == "dusuk" and u["celiski"]


def test_olcum_guncelle_yalniz_olcumu_degistirir(tmp_path):
    from ayaz import olcum_guncelle
    (tmp_path / "gozlem").mkdir()
    simdi = datetime(2026, 12, 16, 9, 0, tzinfo=TR)
    (tmp_path / "gozlem" / "ttb_gece.json").write_text(json.dumps({
        "istasyonlar": {"X": {"ad": "Hacıbozan", "en_yakin_nokta": "hacibozan", "uzaklik_km": 1.1, "rakim_m": 12.7}},
        "geceler": {"X": {"2026-12-15": {"en_dusuk_c": 1.5, "saat": "06:00", "gozlem": 15}}},
        "son_olcum": {"X": {"zaman": "2026-12-16T08:00:00+03:00", "sicaklik_c": 9.2}}}), encoding="utf-8")
    b = {"uretildi": "u", "kaynaklar": [{"url": "a"}],
         "iller": [{"il": "Mersin", "noktalar": [{"id": "hacibozan", "don": {"x": 1}, "olcum": [{"eski": 1}]}]}]}
    assert olcum_guncelle.guncelle(b, str(tmp_path), simdi) == 1
    n = b["iller"][0]["noktalar"][0]
    assert n["don"] == {"x": 1} and b["uretildi"] == "u"
    assert n["olcum"][0]["son"]["sicaklik_c"] == 9.2 and n["olcum"][0]["son_gece"]["gece"] == "2026-12-15"
    assert len(b["kaynaklar"]) == 2
    olcum_guncelle.guncelle(b, str(tmp_path), simdi)
    assert len(b["kaynaklar"]) == 2 and len(n["olcum"]) == 1


def test_uyari_turleri_ayri_ve_bitki_suresi():
    from ayaz import calistir
    esik = ayar("esikler.json")
    bas = datetime(2026, 12, 15, 12, tzinfo=TR)
    sic = []
    for i in range(48):
        z = bas + timedelta(hours=i)
        soguk = z.day == 16 and 1 <= z.hour <= 5  # 5 saat −3 °C
        sic.append(-3.0 if soguk else (1.5 if 18 <= z.hour or z.hour <= 9 else 15.0))
    g = don.geceler(_met(bas, sic), esik, simdi=bas)
    assert g[0]["urun_saat"]["narenciye_meyve"] == 5
    n = [{"don": {"geceler": [dict(g[0]), dict(g[1], ens={"don_olasilik_yuzde": 12, "ayaz_olasilik_yuzde": 45})]}}]
    calistir.uyari_turleri(n, esik)
    t0, t1 = n[0]["don"]["geceler"][0]["turler"], n[0]["don"]["geceler"][1]["turler"]
    assert t0["don"]["uyari"] and t0["bitki"][0]["uyari"] and t0["bitki"][0]["tahmin_saat"] == 5
    assert not t1["don"]["uyari"] and t1["ayaz"]["uyari"] and t1["ayaz"]["kaynak"] == "ens_kalibre" and t1["bitki"] == []
