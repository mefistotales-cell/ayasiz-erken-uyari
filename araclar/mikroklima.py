"""Geriye dönük (iki kış) mikroklima raporu: veri/dogrulama/geriye_test_kayitlar.jsonl → veri/dogrulama/mikroklima.json.
Kullanım: python3 -m araclar.mikroklima  (ya da python3 araclar/mikroklima.py)"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from erken_uyari import mikroklima  # noqa: E402
from erken_uyari.ortak import ayar  # noqa: E402

KOK = os.path.join(os.path.dirname(__file__), "..", "veri", "dogrulama")


def main():
    kayit = [json.loads(s) for s in open(os.path.join(KOK, "geriye_test_kayitlar.jsonl"), encoding="utf-8") if s.strip()]
    bilgi = {s["icao"]: {"ad": s["ad"], "il": s["il"]} for s in ayar("metar.json")["istasyonlar"]}
    s = mikroklima.hesapla(kayit, bilgi)
    geceler = sorted({k["gece"] for k in kayit})
    s["donem"] = {"ilk_gece": geceler[0], "son_gece": geceler[-1], "kaynak": "ECMWF ENS arşivi (öncü 0) ve METAR (IEM arşivi)"}
    with open(os.path.join(KOK, "mikroklima.json"), "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=1)
    for i, v in s["istasyonlar"].items():
        print(i, v.get("ad"), "tüm:", v["tum_geceler"], "soğuk:", v["soguk_geceler"])
    for c, v in s["cift_farki"].items():
        print(c, v)


if __name__ == "__main__":
    main()
