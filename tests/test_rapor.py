from erken_uyari import rapor


def _k(ist, gece, kaynak, kosu, tahmin, olcum, once=True):
    k = {"istasyon": ist, "gece": gece, "kaynak": kaynak, "kosu": kosu, "olcum_c": olcum, "pencere_oncesi": once}
    k["tahmin_c" if kaynak == "met" else "p50_c"] = tahmin
    return k


def test_dogruluk_kaynak_ayri_ve_ortak_gece():
    k = [_k("LTAF", "2026-12-16", "ens", "2026-12-16T00Z", 3.0, 2.0),
         _k("LTAF", "2026-12-16", "ens", "2026-12-15T12Z", 9.0, 2.0),      # eski koşu: en yenisi sayılır
         _k("LTAF", "2026-12-16", "met", "2026-12-16T14:31Z", 1.0, 2.0),
         _k("LTAG", "2026-12-16", "met", "2026-12-16T14:31Z", 4.0, 2.0),
         _k("LTAF", "2026-12-16", "gefs", "2026-12-16T06Z", 5.0, 2.0, once=False),  # pencere içi: sayılmaz
         _k("SYN:1", "2026-12-16", "met", "2026-12-16T14:31Z", 0.0, 2.0)]   # kalite dışı istasyon
    d = rapor.dogruluk(k, {"LTAF", "LTAG"})
    assert d["tum_eslesmeler"]["ECMWF ENS"] == {"n": 1, "sapma_c": 1.0, "omh_c": 1.0}
    assert d["tum_eslesmeler"]["MET Norway"] == {"n": 2, "sapma_c": 0.5, "omh_c": 1.5}
    assert "NOAA GEFS" not in d["tum_eslesmeler"]
    assert d["ortak_geceler"]["istasyon_gece"] == 1 and d["ortak_geceler"]["kaynaklar"]["MET Norway"]["n"] == 1


def test_eslesme_yokken_rakam_yazilmaz():
    d = rapor.dogruluk([_k("LTAF", "2026-12-16", "met", "x", 1.0, None)], {"LTAF"})
    assert d["eslesen_kayit"] == 0 and d["tum_eslesmeler"] == {}
    assert "Henüz eşleşme yok" in rapor.metin({"uretildi": "t", "kaynak_sagligi": {}, "olcum": {
        "METAR": {"istasyon": 0, "son_7_gece_olcum": 0}, "SYNOP": {"istasyon": 0, "son_7_gece_olcum": 0},
        "TTB": {"istasyon": 0, "son_7_gece_olcum": 0, "istasyonlar": {}}}, "kalite": {"kullanilan": []},
        "dogruluk": d, "canli_test": None, "ogrenme": None})


def test_ttb_sayilan_gece_sureklilikten_okunur(tmp_path):
    # Gerçek ttb_gece.json yapısı: üst düzey `geceler` yalnız gece en düşüklerini tutar (sayilir yok);
    # `sayilir` yalnız `sureklilik.<id>.geceler` içindedir.
    import json
    from datetime import datetime, timezone
    (tmp_path / "gozlem").mkdir()
    t = {"istasyonlar": {"A": {"ad": "a"}, "B": {"ad": "b"}},
         "geceler": {"A": {"2026-12-15": {"en_dusuk_c": 1.0, "saat": "05:00", "gozlem": 30},
                           "2026-12-16": {"en_dusuk_c": 2.0, "saat": "06:00", "gozlem": 29}}},
         "sureklilik": {"A": {"ad": "a", "geceler": {"2026-12-01": {"sayilir": True},   # 7 günden eski
                                                     "2026-12-15": {"sayilir": True},
                                                     "2026-12-16": {"sayilir": True}}},
                        "B": {"ad": "b", "geceler": {"2026-12-16": {"sayilir": False}}}}}
    (tmp_path / "gozlem" / "ttb_gece.json").write_text(json.dumps(t), encoding="utf-8")
    o = rapor.olcum_ozeti(str(tmp_path), datetime(2026, 12, 17, 10, 15, tzinfo=timezone.utc))
    assert o["TTB"]["istasyon"] == 2 and o["TTB"]["son_7_gece_olcum"] == 2
