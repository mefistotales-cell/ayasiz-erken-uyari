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


def test_synop_sicaklik_ve_ayikla():
    from erken_uyari import synop
    assert synop.sicaklik("AAXX 15181 17340 32970 72102 10125 20051 39998 333 20063=") == 12.5
    assert synop.sicaklik("AAXX 16061 17355 32970 72102 11013 20051=") == -1.3
    assert synop.sicaklik("AAXX 16061 17355 32970 71299 00105 10052 2////=") == 5.2
    assert synop.sicaklik("AAXX 16061 17355 32970 72102 20051 39998=") is None
    assert synop.sicaklik("AAXX 16061 17355 NIL=") is None
    m = "17340,2026,12,15,18,00,AAXX 15181 17340 32970 72102 10125 20051=\n17999,2026,12,15,18,00,AAXX 15181 17999 32970 72102 10125=\n"
    r = synop.ayikla(m, {"17340"})
    assert r == [{"icaoId": "SYN:17340", "obsTime": 1797357600, "temp": 12.5}]


def test_topla_synop_birikir(tmp_path, monkeypatch):
    from datetime import datetime, timezone
    from erken_uyari import synop, toplayici
    simdi = datetime(2026, 12, 16, 8, tzinfo=timezone.utc)
    t0 = int(datetime(2026, 12, 15, 15, tzinfo=timezone.utc).timestamp())
    raporlar = [{"icaoId": "SYN:17340", "obsTime": t0 + k * 3600, "temp": 8.0 - k * 0.3} for k in range(16)]
    monkeypatch.setattr(synop, "getir", lambda w, s, saat=60: raporlar)
    sonuc = toplayici.topla_synop(str(tmp_path), simdi, lambda *a: None)
    assert sonuc["rapor"] == 16
    import json
    d = json.load(open(tmp_path / "gozlem" / "synop_gece.json"))
    assert "SYN:17340" in d["istasyonlar"]
    assert any(n["id"] == "SYN:17340" for n in toplayici.noktalar())


def test_paylasim_manifest_ve_cek(tmp_path):
    import json
    from datetime import datetime, timedelta, timezone
    from erken_uyari import paylasim
    t = datetime(2026, 12, 16, 12, tzinfo=timezone.utc)
    (tmp_path / "gozlem").mkdir()
    (tmp_path / "gozlem" / "synop_gece.json").write_text('{"istasyonlar": {}}')
    m = paylasim.manifest_yaz(str(tmp_path), t)
    assert [d["yol"] for d in m["dosyalar"]] == ["gozlem/synop_gece.json"]
    # içerik aynıysa degisti korunur, uretim ilerler
    m2 = paylasim.manifest_yaz(str(tmp_path), t + timedelta(hours=2))
    assert m2["dosyalar"][0]["degisti"] == m["dosyalar"][0]["degisti"] and m2["uretim"] != m["uretim"]
    assert paylasim.denetle(str(tmp_path), 30, t + timedelta(hours=3))["durum"] == "tamam"
    assert paylasim.denetle(str(tmp_path), 30, t + timedelta(hours=40))["dosyalar"]["gozlem/synop_gece.json"] == "eski"
    (tmp_path / "gozlem" / "synop_gece.json").write_text('{"istasyonlar": {"x": 1}}')
    assert paylasim.denetle(str(tmp_path), 30, t + timedelta(hours=3))["dosyalar"]["gozlem/synop_gece.json"] == "bozuk"

    dosyalar = {"paylasim.json": json.dumps(m2).encode(), "gozlem/synop_gece.json": b'{"istasyonlar": {}}'}
    getir = lambda url: dosyalar[url.split("/veri/")[1]]
    s = paylasim.cek("ayaz", "gozlem/synop_gece.json", simdi=t + timedelta(hours=3), getir=getir)
    assert s["durum"] == "tamam" and s["veri"] == {"istasyonlar": {}}
    assert paylasim.cek("ayaz", "gozlem/synop_gece.json", sema=2, simdi=t, getir=getir)["durum"] == "sema_farkli"
    assert paylasim.cek("agroengine", "x.json")["durum"] == "yok"


def test_ogrenme_ileriye_donuk_ve_karar():
    from erken_uyari import ogrenme
    # İstasyon hep 1 °C sıcak tahmin ediyor: öğrenilen sapma sonraki gecelerde hatayı sıfırlar, ilk geceler düzeltilmez
    kay = [{"istasyon": "X", "gece": "2025-01-%02d" % (i + 1), "oncu_gun": 0, "uyeler": [5.0 + (i % 3)] * 3,
            "olcum_c": 4.0 + (i % 3)} for i in range(28)]
    hata, _ = ogrenme.degerlendir(ogrenme.ciftler([], kay))
    assert hata["yok"] == [1.0] * 28
    assert hata["mevcut"][:5] == [1.0] * 5 and all(abs(x) < 1e-9 for x in hata["mevcut"][5:])
    assert ogrenme.karar([-0.3, -0.1], 59) == "kanit_yetersiz"
    assert ogrenme.karar([-0.3, -0.1], 60) == "yararli_aday"
    assert ogrenme.karar([-0.1, 0.1], 100) == "fark_yok"
    o = ogrenme.hesapla([], kay)
    assert o["uygulanan"] == "mevcut" and o["adaylar"]["yok"]["karar"] == "kanit_yetersiz"


def test_bilgi_bankasi_yasam_dongusu():
    from erken_uyari import bilgi
    mk = {"donem": {"son_gece": "2026-03-31"},
          "istasyonlar": {"S": {"ad": "S", "il": "x", "tum_geceler": {"n": 200, "ortalama_c": -1.0, "ga95_c": [-1.2, -0.8]}},
                          "T": {"ad": "T", "il": "x", "tum_geceler": {"n": 200, "ortalama_c": 0.1, "ga95_c": [-0.1, 0.3]}}}}
    k = bilgi.kesifler(mk, {})
    assert [b["id"] for b in k] == ["istasyon_sapmasi:S"]  # anlamsız fark bulgu olmaz
    # keşif verisi (kesimden önce) sınamaya girmez
    once = [("S", "2026-01-%02d" % (i + 1), 5.0, 9.0) for i in range(28)]
    o = bilgi.guncelle({}, k, once, "t1")
    assert o["bulgular"][0]["durum"] == "aday" and o["bulgular"][0]["sinama"]["n"] == 0
    tutan = once + [("S", "2026-12-%02d" % (i % 28 + 1) + ("" if i < 28 else "x"), 5.0, 4.0 - 0.1 * (i % 3)) for i in range(35)]
    o = bilgi.guncelle(o, k, tutan, "t2")
    assert o["bulgular"][0]["durum"] == "dogrulandi"
    tutmayan = once + [("S", "2026-12-%02dx%d" % (i % 28 + 1, i), 5.0, 6.0 + 0.1 * (i % 3)) for i in range(35)]
    o = bilgi.guncelle({}, k, tutmayan, "t3")
    assert o["bulgular"] == [] and o["sayilar"]["silinen_toplam"] == 1


def test_budama(tmp_path):
    from datetime import datetime, timezone
    from erken_uyari import budama
    simdi = datetime(2026, 12, 30, 12, tzinfo=timezone.utc)
    for g in ("2026-12-01", "2026-12-20"):
        (tmp_path / "tahmin" / g).mkdir(parents=True)
    assert budama.tahmin_buda(str(tmp_path), simdi) == ["2026-12-01"]
    k = {1: {"gece": "2026-12-10", "olcum_c": None}, 2: {"gece": "2026-12-10", "olcum_c": 1.0},
         3: {"gece": "2026-12-25", "olcum_c": None}}
    kalan, n = budama.kayit_buda(k, simdi)
    assert n == 1 and set(kalan) == {2, 3}


def test_dogrulanmis_bilgi_uygulanir():
    from erken_uyari import bilgi, kalibrasyon, uzun_test
    bj = {"bulgular": [
        {"id": "istasyon_sapmasi:LTDB", "tur": "istasyon_sapmasi", "istasyon": "LTDB", "durum": "dogrulandi",
         "sinama": {"n": 40, "etki_c": -1.2, "ga95": [-1.5, -0.9]}},
        {"id": "duzeltme_adayi:soguk_ayri", "tur": "duzeltme_adayi", "aday": "soguk_ayri", "durum": "dogrulandi",
         "sinama": {"n": 40, "etki_c": -0.2, "ga95": [-0.3, -0.1]}},
        {"id": "duzeltme_adayi:pencere_30", "tur": "duzeltme_adayi", "aday": "pencere_30", "durum": "aday",
         "sinama": {"n": 10, "etki_c": -0.5, "ga95": None}}]}
    k = bilgi.kural(bj)
    assert k["sapma_kurali"] == "soguk_ayri" and k["sabit_sapma"] == {"LTDB": 1.2}  # 'aday' uygulanmaz
    # sezon başı: kayan sapma için ölçüm yok → doğrulanmış sabit sapma kullanılır
    s, kul = kalibrasyon.sapma_bilgiyle([], "LTDB", "2026-12-20", [3.0, 4.0, 5.0], k)
    assert s == 1.2 and kul == ["istasyon_sapmasi:LTDB"]
    # bulgu yokken davranış eskisiyle aynı, kural izi de aynı
    assert kalibrasyon.sapma_bilgiyle([], "LTDB", "2026-12-20", [3.0], bilgi.kural(None)) == (None, [])
    assert uzun_test.kural_izi(bulgular=[]) == uzun_test.kural_izi() != uzun_test.kural_izi(bulgular=k["bulgular"])
