"""Uydu gece yüzey sıcaklığının (MODIS LST) don tahminine katkısı var mı? Ölçerek karar verir.

Girdi: veri/uydu/lst_gece.jsonl (erken_uyari.uydu.lst) ve veri/dogrulama/geriye_test_kayitlar.jsonl (ECMWF ENS +
METAR ölçümü). Çıktı: veri/uydu/lst_ozet.json.

Üç soru:
1. Noktalar: açık gecelerde her nokta çevresinden ortalama kaç derece soğuk/sıcak (yerel fark)? Soğuk gecelerde?
2. İstasyonlar: uydu yüzey sıcaklığı ölçülen gece en düşük hava sıcaklığıyla ne kadar uyumlu (ilişki, fark)?
3. Katkı: istasyonda o gecenin uydu yerel farkı, modelin o gece yaptığı hatayı açıklıyor mu? (ilişki katsayısı;
   |r| < 0,3 ise "katkı gösterilemedi" denir ve uydu farkı tahmine EKLENMEZ.)
"""
import argparse
import json
import math
import os
from statistics import mean, median

ISTASYONLAR = ("LTAF", "LTAG", "LTDB", "LTDA")
SOGUK_C = 3.0  # soğuk gece: o gece en az bir istasyonda ölçülen en düşük ≤ 3 °C


def _r(x, y):
    if len(x) < 8:
        return None
    mx, my = mean(x), mean(y)
    sx = math.sqrt(sum((a - mx) ** 2 for a in x))
    sy = math.sqrt(sum((b - my) ** 2 for b in y))
    return round(sum((a - mx) * (b - my) for a, b in zip(x, y)) / (sx * sy), 2) if sx and sy else None


def _oku(yol):
    with open(yol, encoding="utf-8") as f:
        return [json.loads(s) for s in f if s.strip()]


def analiz(lst, test):
    olcum, hata = {}, {}
    for k in test:
        if k.get("oncu_gun") != 0 or k.get("olcum_c") is None:
            continue
        olcum[(k["istasyon"], k["gece"])] = k["olcum_c"]
        u = sorted(k["uyeler"])
        hata[(k["istasyon"], k["gece"])] = u[len(u) // 2] - k["olcum_c"]  # + = model sıcak
    soguk = {g for (i, g), v in olcum.items() if v <= SOGUK_C}

    nokta = {}
    for kayit in lst:
        for nid, v in kayit["noktalar"].items():
            d = nokta.setdefault(nid, {"tum": [], "soguk": []})
            d["tum"].append(v["yerel_fark_c"])
            if kayit["gece"] in soguk:
                d["soguk"].append(v["yerel_fark_c"])
    noktalar = {nid: {"acik_gece": len(d["tum"]), "yerel_fark_ort_c": round(mean(d["tum"]), 2) if d["tum"] else None,
                      "soguk_gece": len(d["soguk"]),
                      "soguk_gece_yerel_fark_ort_c": round(mean(d["soguk"]), 2) if len(d["soguk"]) >= 3 else None}
                for nid, d in sorted(nokta.items())}

    istasyon = {}
    for ist in ISTASYONLAR:
        for uydu in ("terra", "aqua", "noaa20", "noaa21"):
            lx, ly, fx, fy = [], [], [], []
            for kayit in lst:
                if kayit["uydu"] != uydu or ist not in kayit["noktalar"]:
                    continue
                a = (ist, kayit["gece"])
                if a in olcum:
                    lx.append(kayit["noktalar"][ist]["lst_c"])
                    ly.append(olcum[a])
                    fx.append(kayit["noktalar"][ist]["yerel_fark_c"])
                    fy.append(hata[a])
            istasyon[f"{ist}_{uydu}"] = {
                "gece": len(lx),
                "lst_olcum_iliski_r": _r(lx, ly),
                "olcum_eksi_lst_ort_c": round(mean(b - a for a, b in zip(lx, ly)), 2) if lx else None,
                "yerel_fark_model_hatasi_iliski_r": _r(fx, fy),
            }
    rler = [v["yerel_fark_model_hatasi_iliski_r"] for v in istasyon.values() if v["yerel_fark_model_hatasi_iliski_r"] is not None]
    katki = bool(rler) and median(abs(r) for r in rler) >= 0.3
    return {"soguk_gece_tanimi": f"en az bir METAR istasyonunda gece en düşük ≤ {SOGUK_C} °C",
            "karar": ("uydu yerel farkı model hatasıyla anlamlı ilişkili: tahmine eklenmesi denenebilir" if katki else
                      "uydu yerel farkının model hatasını açıkladığı gösterilemedi: tahmine eklenmez, yalnız harita/betimleme"),
            "istasyonlar": istasyon, "noktalar": noktalar}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--lst", default="veri/uydu/lst_gece.jsonl")
    ap.add_argument("--test", default="veri/dogrulama/geriye_test_kayitlar.jsonl")
    ap.add_argument("--cikti", default="veri/uydu/lst_ozet.json")
    a = ap.parse_args(argv)
    o = analiz(_oku(a.lst), _oku(a.test))
    os.makedirs(os.path.dirname(a.cikti), exist_ok=True)
    with open(a.cikti, "w", encoding="utf-8") as f:
        json.dump(o, f, ensure_ascii=False, indent=1)
    print(o["karar"])
    for k, v in o["istasyonlar"].items():
        print(k, v)


if __name__ == "__main__":
    main()
