from datetime import datetime, timedelta, timezone

from erken_uyari import kalite
from erken_uyari.ortak import TR


def test_okuma_denetimi_tek_hatali_okuma_sonrakini_isaretletmez():
    b = datetime(2026, 12, 15, 18, tzinfo=TR)
    l = [{"_z": b + timedelta(hours=i), "sicaklik_c": 5.0 + i * 0.1, "nem_yuzde": 80 + i} for i in range(5)]
    l[2]["sicaklik_c"] = 25.0
    l[4]["sicaklik_c"] = 60.0
    kalite.okuma_denetle(l)
    assert l[2]["_kalite"] == ["sicrama"] and l[3]["_kalite"] == [] and l[4]["_kalite"] == ["aralik"]


def test_metar_denetimi_sicrayani_ayiklar():
    t0 = int(datetime(2026, 12, 15, 16, tzinfo=timezone.utc).timestamp())
    r = [{"icaoId": "LTAF", "obsTime": t0 + i * 1800, "temp": v} for i, v in enumerate([8, 8, 21, 7, 7])]
    temiz, isaretli = kalite.metar_denetle(r)
    assert isaretli == {"LTAF": 1} and [x["temp"] for x in temiz] == [8, 8, 7, 7]


def test_istasyon_siniflari():
    simdi = datetime(2026, 12, 20, 12, tzinfo=TR)
    geceler = {(datetime(2026, 12, 13) + timedelta(days=g)).date().isoformat(): {"en_dusuk_c": 3.0} for g in range(7)}
    eksik = {k: v for i, (k, v) in enumerate(sorted(geceler.items())) if i % 3 == 0}
    s = kalite.istasyon_siniflari(simdi, metar_gece={"LTAF": geceler, "LTAG": eksik, "LTDB": {}},
                                  metar_ilk={"LTAG": "2026-12-13"})
    assert s["LTAF"]["sinif"] == "A" and s["LTAG"]["sinif"] == "C" and s["LTDB"]["sinif"] == "C"
    ttb = {"X": {"son_olcum": (simdi - timedelta(hours=1)).isoformat(), "geceler": {"2026-12-19": {"sayilir": True}}},
           "Y": {"son_olcum": (simdi - timedelta(hours=30)).isoformat(),
                 "geceler": {f"2026-12-1{g}": {"sayilir": True} for g in range(4, 10)}}}
    s = kalite.istasyon_siniflari(simdi, ttb_sureklilik=ttb)
    assert s["TTB:X"]["sinif"] == "yeni" and s["TTB:Y"]["sinif"] == "C"


def test_komsu_farki_yalniz_isaretler():
    k = {"a": (37.0, 35.0), "b": (37.01, 35.0), "c": (37.02, 35.0), "d": (37.03, 35.0)}
    d = {"a": {"g": 9.0}, "b": {"g": 2.0}, "c": {"g": 2.5}, "d": {"g": 1.5}}
    isaret = kalite.komsu_farki(d, k)
    assert [x["istasyon"] for x in isaret] == ["a"]


def test_mikroklima_fark_ve_cift():
    from erken_uyari import mikroklima
    k = []
    for g in range(12):
        gece = f"2026-01-{g + 1:02d}"
        k.append({"istasyon": "A", "gece": gece, "kosu": gece + "T00Z", "uyeler": [3.0, 3.0, 3.0], "olcum_c": 2.0})
        k.append({"istasyon": "B", "gece": gece, "kosu": gece + "T00Z", "uyeler": [3.0, 3.0, 3.0], "olcum_c": 3.5})
        k.append({"istasyon": "B", "gece": gece, "kosu": gece + "T12Z", "uyeler": [5.0], "olcum_c": 3.5, "kaynak": "gefs"})
    s = mikroklima.hesapla(k)
    assert s["istasyonlar"]["A"]["soguk_geceler"]["ortalama_c"] == -1.0
    assert s["istasyonlar"]["B"]["tum_geceler"]["n"] == 12 and s["cift_farki"]["A−B"]["ortalama_c"] == -1.5
    assert mikroklima.hesapla(k, kullan={"A"})["cift_farki"] == {}


def test_uzun_test_donemleri_ayirir_ve_yalniz_kullanilir_istasyonu_sayar():
    from erken_uyari import uzun_test
    k = []
    for g in range(1, 21):
        gece = f"2027-01-{g:02d}"
        soguk = g % 3 == 0
        uyeler = [-2.0] * 50 if soguk else [6.0] * 50
        k.append({"istasyon": "LTAF", "gece": gece, "kaynak": "ens", "kosu": gece + "T00Z", "uyeler": uyeler, "oncu_gun": 0,
                  "olcum_c": -1.0 if soguk else 5.0, "pencere_oncesi": True, "kural_izi": "eski" if g <= 10 else "yeni"})
        k.append({"istasyon": "TTB:X", "gece": gece, "kaynak": "ens", "kosu": gece + "T00Z", "uyeler": uyeler, "oncu_gun": 0,
                  "olcum_c": 9.0, "pencere_oncesi": True, "kural_izi": "yeni"})
    s = uzun_test.hesapla(k, {"LTAF"}, izi="yeni", bek={})
    d = s["donemler"]
    assert set(d) == {"eski", "yeni"} and d["yeni"]["yururlukte"] and not d["eski"]["yururlukte"]
    assert d["eski"]["don_le_0"]["n"] == 10 and d["eski"]["don_le_0"]["olay"] == 3 and d["eski"]["don_le_0"]["yakalanan"] == 3
    assert d["yeni"]["yeterlilik"]["karar_verilebilir"] is False and "2027-01" in d["yeni"]["aylar"]
