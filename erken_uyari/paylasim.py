"""Programlar arası işlenmiş bilgi paylaşımı (`config/paylasim.json`).

Her program kendi dalında ilerler; birleşme yoktur. Üreten taraf işlenmiş çıktılarını kendi veri dalına koyar ve
yanına `paylasim.json` yazar: üretim anı ve dosya başına şema sürümü, tür (olcum / tahmin / uydu / dogrulama /
durum), içeriğin son değiştiği an, sha256 ve boyut. Okuyan taraf gerektiğinde `cek()` ile tek dosya çeker:

  durum "tamam"        listede, şema beklenen, yeterince yeni, sha256 tutuyor
  durum "eski"         veri döner ama üretici `en_fazla_yas_saat`'ten uzun süredir yazmadı; karar okuyanındır (tahmin rakamı değiştirilmez)
  durum "sema_farkli"  şema sürümü beklenenden farklı; veri dönmez
  durum "bozuk"        sha256 tutmuyor (yarım yazım); veri dönmez
  durum "yok"          kaynak kapalı, manifest ya da dosya yok

Kullanım:
  python3 -m erken_uyari.paylasim --yaz <veri klasörü>                         (üretici: paylasim.json yaz)
  python3 -m erken_uyari.paylasim --denetle <veri klasörü> [--en-fazla-saat 30] (okuyucu: yerel kopyayı denetle)
  python3 -m erken_uyari.paylasim --cek site --dosya yayin/site/ayaz/gunluk.json [--kaydet <yol>]
"""
import argparse
import hashlib
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone

from .ortak import UA, ayar, yaz_json

AD = "paylasim.json"
RAW = "https://raw.githubusercontent.com/{depo}/{dal}/{yol}"


def _sha(b):
    return hashlib.sha256(b).hexdigest()


def _zaman(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00"))


def manifest_yaz(klasor, simdi=None, uretici="ayaz"):
    """Var olan paylaşılan dosyalar için paylasim.json yazar. İçeriği değişmeyen dosyanın zamanı korunur."""
    simdi = simdi or datetime.now(timezone.utc)
    p = ayar(AD)
    yol_m = os.path.join(klasor, AD)
    eski = {}
    if os.path.exists(yol_m):
        eski = {d["yol"]: d for d in json.load(open(yol_m, encoding="utf-8")).get("dosyalar", [])}
    dosyalar = []
    for u in p["uretilen"]:
        y = os.path.join(klasor, u["yol"])
        if not os.path.exists(y):
            continue
        b = open(y, "rb").read()
        h = _sha(b)
        once = eski.get(u["yol"])
        zaman = once["degisti"] if once and once.get("sha256") == h else simdi.strftime("%Y-%m-%dT%H:%MZ")
        dosyalar.append({"yol": u["yol"], "tur": u["tur"], "sema": u["sema"], "aciklama": u["aciklama"],
                         "degisti": zaman, "sha256": h, "boyut": len(b)})
    # uretim: üreticinin bu dosyaları en son doğruladığı an (tazelik buna göre); degisti: içeriğin son değiştiği an
    m = {"surum": p["surum"], "uretici": uretici, "uretim": simdi.strftime("%Y-%m-%dT%H:%MZ"), "dosyalar": dosyalar}
    # Kaynak sağlığı ve kural izi varsa özetle (okuyan taraf tek dosyadan görür)
    ys = os.path.join(klasor, "dogrulama", "saglik.json")
    if os.path.exists(ys):
        s = json.load(open(ys, encoding="utf-8"))
        m["saglik"] = {k: v.get("durum") for k, v in (s.get("kaynaklar") or {}).items() if isinstance(v, dict)}
    yu = os.path.join(klasor, "dogrulama", "uzun_test.json")
    if os.path.exists(yu):
        m["kural_izi"] = json.load(open(yu, encoding="utf-8")).get("kural_izi")
    yaz_json(yol_m, m)
    return m


def degerlendir(kayit, beklenen_sema, en_fazla_saat, simdi, icerik=None, uretim=None):
    """Manifest kaydını (ve varsa içeriği) denetler; durum adını döner. Tazelik üretim anına göredir."""
    if kayit is None:
        return "yok"
    if beklenen_sema is not None and kayit.get("sema") != beklenen_sema:
        return "sema_farkli"
    if icerik is not None and _sha(icerik) != kayit.get("sha256"):
        return "bozuk"
    yas = (simdi - _zaman(uretim or kayit["degisti"])).total_seconds() / 3600
    return "eski" if en_fazla_saat is not None and yas > en_fazla_saat else "tamam"


def _getir(url, zaman_asimi=60):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=zaman_asimi) as y:
        return y.read()


def cek(kaynak, dosya, sema=1, simdi=None, getir=_getir):
    """Başka programın işlenmiş dosyasını salt okunur çeker. {durum, veri, guncelleme, kaynak, url} döner."""
    simdi = simdi or datetime.now(timezone.utc)
    k = ayar(AD)["kaynaklar"].get(kaynak)
    sonuc = {"kaynak": kaynak, "dosya": dosya, "durum": "yok", "veri": None, "guncelleme": None}
    if not k or not k.get("etkin"):
        sonuc["not"] = (k or {}).get("not", "tanımsız kaynak")
        return sonuc
    try:
        m = json.loads(getir(RAW.format(depo=k["depo"], dal=k["dal"], yol=k.get("manifest", AD))))
    except Exception as e:  # ağ hatası çağıranı düşürmez
        sonuc["not"] = "manifest okunamadı: %s" % e
        return sonuc
    kayit = next((d for d in m.get("dosyalar", []) if d["yol"] == dosya), None)
    if kayit is None:
        sonuc["not"] = "dosya manifestte yok"
        return sonuc
    url = RAW.format(depo=k["depo"], dal=k["dal"], yol=dosya)
    try:
        b = getir(url)
    except Exception as e:
        sonuc["not"] = "dosya okunamadı: %s" % e
        return sonuc
    durum = degerlendir(kayit, sema, k.get("en_fazla_yas_saat"), simdi, b, m.get("uretim"))
    sonuc.update(durum=durum, guncelleme=m.get("uretim"), degisti=kayit["degisti"], url=url)
    if durum in ("tamam", "eski"):
        sonuc["veri"] = json.loads(b) if dosya.endswith(".json") else b.decode("utf-8")
        sonuc["ham"] = b
    return sonuc


def denetle(klasor, en_fazla_saat=None, simdi=None):
    """Okuyucu tarafı: yerel kopyadaki paylasim.json'a göre her dosyanın durumu."""
    simdi = simdi or datetime.now(timezone.utc)
    yol_m = os.path.join(klasor, AD)
    if not os.path.exists(yol_m):
        return {"durum": "yok", "dosyalar": {}}
    m = json.load(open(yol_m, encoding="utf-8"))
    bek = {u["yol"]: u["sema"] for u in ayar(AD)["uretilen"]}
    sonuc = {}
    for d in m.get("dosyalar", []):
        y = os.path.join(klasor, d["yol"])
        icerik = open(y, "rb").read() if os.path.exists(y) else b""
        sonuc[d["yol"]] = degerlendir(d, bek.get(d["yol"]), en_fazla_saat, simdi, icerik, m.get("uretim"))
    genel = "tamam" if all(v == "tamam" for v in sonuc.values()) else "sorunlu"
    return {"durum": genel, "uretim": m.get("uretim"), "dosyalar": sonuc, "kural_izi": m.get("kural_izi"), "saglik": m.get("saglik")}


def main(argv=None):
    a = argparse.ArgumentParser(description="Programlar arası işlenmiş bilgi paylaşımı")
    a.add_argument("--yaz")
    a.add_argument("--denetle")
    a.add_argument("--en-fazla-saat", type=float)
    a.add_argument("--cek")
    a.add_argument("--dosya")
    a.add_argument("--sema", type=int, default=1)
    a.add_argument("--kaydet")
    g = a.parse_args(argv)
    if g.yaz:
        m = manifest_yaz(g.yaz)
        print("paylasim.json: %d dosya" % len(m["dosyalar"]))
        return 0
    if g.denetle:
        s = denetle(g.denetle, g.en_fazla_saat)
        for y, d in sorted(s["dosyalar"].items()):
            print("%-34s %s" % (y, d))
        print("genel:", s["durum"], "· üretim", s.get("uretim"))
        return 0  # uyarı verir, işi durdurmaz
    if g.cek and g.dosya:
        s = cek(g.cek, g.dosya, g.sema)
        print("%s %s: %s (güncelleme %s) %s" % (g.cek, g.dosya, s["durum"], s["guncelleme"], s.get("not", "")))
        if g.kaydet and s.get("ham") is not None:
            os.makedirs(os.path.dirname(os.path.abspath(g.kaydet)), exist_ok=True)
            open(g.kaydet, "wb").write(s["ham"])
        return 0 if s["durum"] in ("tamam", "eski") else 1
    a.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
