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
    assert len(k) == 1 and k[0]["zaman"] == "2026-12-16T08:00:00+03:00" and k[0]["gun_en_dusuk_c"] == 9.0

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
    # Günün en düşüğü alanı (temp_min, 0.3) gece en düşüğüne girmez: önceki geceyi taşıyabilir
    assert g["geceler"]["00204B79"]["2026-12-15"]["en_dusuk_c"] == pytest.approx(1.0)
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
    assert "gun_en_dusuk_c" not in k and None not in k.values()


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


def _seri_sayfa(iid, bas, minler, istasyon_id=None):
    tarih = [(bas + timedelta(hours=i)).strftime("%Y-%m-%d %H:%M:%S") for i in range(len(minler))]
    d = {"success": True, "station_id": istasyon_id or iid, "dates": tarih,
         "sensors": [{"name": "Battery", "name_original": "Battery", "all_values": {"last": [6500] * len(minler)}},
                     {"name": "HC Air temperature", "name_original": "HC Air temperature",
                      "all_values": {"avg": [None if m is None else m + 0.3 for m in minler], "min": minler, "max": [None if m is None else m + 0.6 for m in minler]}}]}
    return "<script>let currentStationId = '%s';\nlet initialHourlyData = %s;\nlet initialForecastData = {};</script>" % (iid, json.dumps(d))


def test_saatlik_seri_ayiklanir_ve_baska_istasyon_reddedilir():
    bas = datetime(2026, 12, 15, 20, tzinfo=TR)
    s = ttb.saatlik_seri(_seri_sayfa("00204B2B", bas, [9.85, 9.48, None]), "00204B2B")
    assert [r["en_dusuk_c"] for r in s] == [9.85, 9.48]
    assert s[0]["zaman"] == "2026-12-15T20:00:00+03:00" and s[0]["sicaklik_ort_c"] == pytest.approx(10.15)
    assert ttb.saatlik_seri(_seri_sayfa("00204B2B", bas, [9.0], istasyon_id="00212B8D"), "00204B2B") == []
    assert ttb.saatlik_seri("<html></html>", "00204B2B") == []


def test_seri_eksik_saatleri_tamamlar_ve_gece_sayilir(tmp_path):
    # Genel sayfa geceden yalnız iki okuma gösterdi (sayilmaz); istasyon sayfasının serisi bütün saatleri verir.
    bas = datetime(2026, 12, 15, 18, tzinfo=TR)
    ttb.calistir(str(tmp_path), html=_sayfa([_ist(bas, 6.0)]), simdi=bas)
    istenen = []
    def getir(iid):
        istenen.append(iid)
        return _seri_sayfa(iid, bas, [6.0 - 0.2 * i for i in range(16)])
    z = bas + timedelta(hours=15)
    r = ttb.calistir(str(tmp_path), html=_sayfa([_ist(z, 4.0)]), simdi=z, seri_getir=getir)
    assert istenen == ["00204B79"] and r["seri"]["yeni_saat"] == 16 and not r["seri"]["hata"]
    g = json.load(open(tmp_path / "gozlem" / "ttb_gece.json"))
    gece = g["geceler"]["00204B79"]["2026-12-15"]
    assert gece["en_dusuk_c"] == pytest.approx(3.0) and gece["gozlem"] >= 16
    assert g["sureklilik"]["00204B79"]["geceler"]["2026-12-15"]["sayilir"]
    assert g["sureklilik"]["00204B79"]["kesinti_sayisi"] == 0
    # Seri tazeyken yeniden istek yapılmaz
    ttb.calistir(str(tmp_path), html=_sayfa([_ist(z + timedelta(hours=1), 4.5)]), simdi=z + timedelta(hours=1), seri_getir=getir)
    assert istenen == ["00204B79"]
    # Tekrar okunan saat iki kez yazılmaz
    assert ttb.seri_kaydet(str(tmp_path), ttb.saatlik_seri(getir("00204B79"), "00204B79"))[1] == 0


def test_seri_sirasi_olcum_vermeyen_cihazi_atlar():
    from datetime import timezone
    simdi = datetime(2026, 12, 16, 17, tzinfo=timezone.utc)
    cihaz = {"A": {"son_veri": "2026-12-16T19:00:01+03:00"}, "B": {"son_veri": "2026-12-16T05:45:16+03:00"},
             "C": {"son_veri": "2026-12-16T19:00:01+03:00"}}
    seri_son = {"A": datetime(2026, 12, 16, 10, tzinfo=TR), "B": datetime(2026, 12, 16, 5, tzinfo=TR),
                "C": datetime(2026, 12, 16, 18, tzinfo=TR)}
    # B: son verisi serideki son saatten yalnız 45 dk yeni (cihaz susmuş); C: seri taze; A okunur
    assert ttb.seri_sirasi(cihaz, seri_son, simdi) == ["A"]
    assert ttb.seri_sirasi(cihaz, {}, simdi) == ["A", "B", "C"][:ttb.SERI_ISTEK]  # hiç serisi yoksa en çok SERI_ISTEK tane


def test_seri_hatasi_calismayi_durdurmaz(tmp_path):
    bas = datetime(2026, 12, 15, 18, tzinfo=TR)
    def bozuk(iid):
        raise OSError("bağlantı")
    r = ttb.calistir(str(tmp_path), html=_sayfa([_ist(bas, 6.0)]), simdi=bas, seri_getir=bozuk)
    assert r["yeni_kayit"] == 1 and r["seri"]["hata"] and r["seri"]["okunan"] == []


def test_seri_sirasi_sabah_gece_bitince_yeniler():
    from datetime import timezone
    simdi = datetime(2026, 12, 17, 7, 30, tzinfo=timezone.utc)  # 10:30 TSİ
    gece_sonu = datetime(2026, 12, 17, 9, tzinfo=TR)
    cihaz = {"A": {"son_veri": "2026-12-17T10:00:01+03:00"}}
    seri_son = {"A": datetime(2026, 12, 17, 7, tzinfo=TR)}  # 3,5 sa önce: SERI_SAAT dolmadı
    assert ttb.seri_sirasi(cihaz, seri_son, simdi) == []
    assert ttb.seri_sirasi(cihaz, seri_son, simdi, gece_sonu) == ["A"]
    assert ttb.seri_sirasi(cihaz, {"A": datetime(2026, 12, 17, 10, tzinfo=TR)}, simdi, gece_sonu) == []
