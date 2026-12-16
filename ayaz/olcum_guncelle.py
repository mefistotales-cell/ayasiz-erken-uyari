"""Yayındaki bültende yalnız istasyon ölçümlerini yeniler (saatlik). Tahmin, kuraklık ve özet değişmez.

Kullanım: python3 -E -s -B -m ayaz.olcum_guncelle <gunluk.json> --topluluk <veri dalı dizini>
Bülten bu iş akışında yeniden üretilmez; MET Norway ve NASA POWER saatlik çağrılmaz.
"""
import argparse
import json
import sys
from datetime import datetime

from .calistir import TTB_KAYNAK, istasyon_durumu, yerel_olcum
from .ortak import TR, yaz_json


def guncelle(b, topluluk_dizini, simdi=None):
    simdi = simdi or datetime.now(TR)
    noktalar = [n for il in b.get("iller", []) for n in il.get("noktalar", [])]
    for n in noktalar:
        n.pop("olcum", None)
    sayi = yerel_olcum(noktalar, topluluk_dizini, simdi)
    b["kaynaklar"] = [k for k in b.get("kaynaklar", []) if k.get("url") != TTB_KAYNAK["url"]] + ([TTB_KAYNAK] if sayi else [])
    b["istasyon_durumu"] = istasyon_durumu(topluluk_dizini, simdi)
    b["olcum_guncelleme"] = simdi.isoformat(timespec="minutes")
    return sayi


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("dosya")
    p.add_argument("--topluluk", required=True)
    a = p.parse_args(argv)
    with open(a.dosya, encoding="utf-8") as f:
        b = json.load(f)
    sayi = guncelle(b, a.topluluk)
    yaz_json(a.dosya, b)
    print(f"istasyon ölçümü bağlanan nokta: {sayi}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
