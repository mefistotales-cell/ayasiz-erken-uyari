"""Bülten yayına alınmadan önce denetlenir. Sorun varsa data dalına yazılmaz; sitede son geçerli bülten kalır.

Kullanım: python3 -E -s -m ayaz.dogrula gunluk.json [--bugun YYYY-AA-GG]
"""
import argparse
import json
import sys
from datetime import date, datetime

from .ortak import TR, ayar

_NOKTALAR = ayar("istasyonlar.json")["noktalar"]
ILLER = list(dict.fromkeys(n["il"] for n in _NOKTALAR))
NOKTA_SAYISI = len(_NOKTALAR)

GECERLI_SEVIYE = {"yuksek", "orta", "dusuk", "veri_yok"}


def sorunlar(b, bugun):
    s = []
    if b.get("ad") != "Ayaz: Don ve Kuraklık Bülteni" or b.get("surum") != 1:
        s.append("ad veya sürüm beklenen değil")
    try:
        if abs((date.fromisoformat(b["tarih"]) - bugun).days) > 1:
            s.append(f"bülten tarihi eski: {b['tarih']}")
    except (KeyError, ValueError):
        s.append("tarih yok")
    iller = b.get("iller") or []
    if sorted(i.get("il") for i in iller) != sorted(ILLER):
        s.append("iller eksiksiz değil (%s)" % ", ".join(ILLER))
    noktalar = [n for i in iller for n in i.get("noktalar", [])]
    if len(noktalar) < NOKTA_SAYISI:
        s.append(f"nokta sayısı eksik: {len(noktalar)}")
    if len(b.get("hatalar", [])) > 8:
        s.append(f"hatalı nokta çok: {len(b['hatalar'])}")
    for n in noktalar:
        for g in ((n.get("don") or {}).get("geceler") or []):
            if not -25 <= g.get("en_dusuk_c", 99) <= 35 or g.get("seviye") not in GECERLI_SEVIYE:
                s.append(f"{n.get('id')}: don değeri aralık dışı")
            u = g.get("uyum")
            if u and u.get("guven") not in {"yuksek", "orta", "dusuk"}:
                s.append(f"{n.get('id')}: kaynak uyumu geçersiz")
            e = g.get("ens")
            if e and not (0 <= e.get("don_olasilik_yuzde", -1) <= e.get("ayaz_olasilik_yuzde", -1) <= 100):
                s.append(f"{n.get('id')}: topluluk olasılığı geçersiz")
        k = n.get("kuraklik") or {}
        if k.get("seviye") not in GECERLI_SEVIYE | {None}:
            s.append(f"{n.get('id')}: kuraklık seviyesi geçersiz")
        if k.get("et0_mm") is not None and not 0 <= k["et0_mm"] <= 400:
            s.append(f"{n.get('id')}: ET0 aralık dışı")
    bolge = {x.get("id") for x in b.get("kuraklik_bolgeleri") or []}
    if not bolge:
        s.append("kuraklık bölgeleri yok")
    eksik = [n.get("id") for n in noktalar if n.get("kuraklik_hucre") not in bolge]
    if eksik:
        s.append(f"kuraklık bölgesi bağlanmamış nokta: {', '.join(map(str, eksik[:5]))}")
    if not b.get("kaynaklar") or not b.get("uyari_notu"):
        s.append("kaynak veya uyarı notu yok")
    if not (b.get("ozet") or {}).get("don") or not (b.get("ozet") or {}).get("kuraklik"):
        s.append("özet yok")
    return s


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("dosya")
    ap.add_argument("--bugun", default=datetime.now(TR).date().isoformat())
    a = ap.parse_args(argv)
    with open(a.dosya, encoding="utf-8") as f:
        b = json.load(f)
    s = sorunlar(b, date.fromisoformat(a.bugun))
    for x in s:
        print("SORUN:", x)
    if not s:
        print("bülten geçerli:", b["tarih"], b["uretildi"])
    return 1 if s else 0


if __name__ == "__main__":
    sys.exit(main())
