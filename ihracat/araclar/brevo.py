"""MZA giden posta: onaylanan taslağı Brevo'dan mza@mzasyg.com adresiyle gönderir.

    python3 ihracat/araclar/brevo.py kontrol                       gönderen adresi Brevo'da doğrulanmış mı
    python3 ihracat/araclar/brevo.py goster TASLAK                 alıcı, konu, metin ve onay kodu
    python3 ihracat/araclar/brevo.py gonder TASLAK --kod KOD       onaylanan taslağı gönderir

Onay kodu taslağın ve eklerinin içeriğinden hesaplanır: onaydan sonra bir harf değişse kod tutmaz, ileti gitmez.
Anahtar koda ya da depoya yazılmaz. Bulut oturumunda ağ vekili ekler; başka yerde BREVO_API_KEY ortam değişkeninden okunur.
"""
import argparse
import base64
import hashlib
import html
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

API = "https://api.brevo.com/v3"
GONDEREN = {"name": "MZA", "email": "mza@mzasyg.com"}
GUNLUK = Path(__file__).resolve().parents[1] / "ciktilar" / "gonderilen.jsonl"
ALANLAR = {"kime", "ad", "konu", "bilgi", "ek"}
ADRES = re.compile(r"[^\s@,;<>\"]+@[^\s@,;<>\"]+\.[^\s@,;<>\"]+")


class Hata(Exception):
    pass


def taslak_oku(yol):
    yol = Path(yol)
    bas, ayrac, metin = yol.read_text(encoding="utf-8").replace("\r\n", "\n").partition("\n\n")
    t = {"ek": []}
    for satir in bas.split("\n"):
        ad, iki, deger = satir.partition(":")
        ad, deger = ad.strip().lower(), deger.strip()
        if not iki or ad not in ALANLAR:
            raise Hata(f"Tanınmayan başlık satırı: {satir!r}")
        if ad == "ek":
            t["ek"].append(deger)
        elif ad in t:
            raise Hata(f"{ad!r} iki kez yazılmış")
        else:
            t[ad] = deger
    t["metin"] = metin.strip()
    for ad in ("kime", "konu", "metin"):
        if not t.get(ad):
            raise Hata(f"{ad!r} boş")
    for ad in ("kime", "bilgi"):
        if t.get(ad) and not ADRES.fullmatch(t[ad]):
            raise Hata(f"{ad!r} tek ve geçerli bir adres olmalı: {t[ad]!r}")
    return t


def istek_govdesi(t):
    paragraflar = [html.escape(p).replace("\n", "<br>") for p in re.split(r"\n{2,}", t["metin"])]
    alici = {"email": t["kime"]}
    if t.get("ad"):
        alici["name"] = t["ad"]
    g = {"sender": GONDEREN, "replyTo": GONDEREN, "to": [alici], "subject": t["konu"],
         "htmlContent": "<html><body>" + "".join(f"<p>{p}</p>" for p in paragraflar) + "</body></html>"}
    if t.get("bilgi"):
        g["cc"] = [{"email": t["bilgi"]}]
    if t["ek"]:
        g["attachment"] = [{"name": Path(e).name, "content": base64.b64encode(Path(e).read_bytes()).decode()} for e in t["ek"]]
    return g


def onay_kodu(govde):
    return hashlib.sha256(json.dumps(govde, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:10]


def cagir(yol, govde=None):
    baslik = {"accept": "application/json"}
    if os.environ.get("BREVO_API_KEY"):
        baslik["api-key"] = os.environ["BREVO_API_KEY"]
    veri = None
    if govde is not None:
        baslik["content-type"] = "application/json"
        veri = json.dumps(govde).encode()
    try:
        with urllib.request.urlopen(urllib.request.Request(API + yol, data=veri, headers=baslik), timeout=60) as y:
            return json.load(y)
    except urllib.error.HTTPError as h:
        raise Hata(f"Brevo {h.code}: {h.read().decode(errors='replace')[:400]}") from None
    except (urllib.error.URLError, TimeoutError) as h:
        raise Hata(f"Brevo'dan yanıt alınamadı: {h}. İletinin gidip gitmediğini Brevo panelinden kontrol edin.") from None


def gonderilmis(kod):
    if not GUNLUK.exists():
        return None
    for satir in GUNLUK.read_text(encoding="utf-8").splitlines():
        k = json.loads(satir)
        if k["kod"] == kod:
            return k
    return None


def kontrol():
    for g in cagir("/senders").get("senders", []):
        if g.get("email", "").lower() == GONDEREN["email"]:
            if not g.get("active"):
                raise Hata(f"{GONDEREN['email']} Brevo'da kayıtlı ama doğrulanmamış")
            return f"{GONDEREN['email']} Brevo'da doğrulanmış, gönderime hazır"
    raise Hata(f"{GONDEREN['email']} Brevo'da gönderen olarak kayıtlı değil")


def goster(yol):
    t = taslak_oku(yol)
    satirlar = [f"Gönderen: {GONDEREN['name']} <{GONDEREN['email']}>", f"Kime: {t.get('ad', '')} <{t['kime']}>".replace(":  <", ": <")]
    if t.get("bilgi"):
        satirlar.append(f"Bilgi: {t['bilgi']}")
    satirlar.append(f"Konu: {t['konu']}")
    satirlar += [f"Ek: {e} ({Path(e).stat().st_size} bayt)" for e in t["ek"]]
    return "\n".join(satirlar + ["", t["metin"], "", f"Onay kodu: {onay_kodu(istek_govdesi(t))}"])


def gonder(yol, kod):
    govde = istek_govdesi(taslak_oku(yol))
    gercek = onay_kodu(govde)
    if kod != gercek:
        raise Hata("Onay kodu tutmuyor: taslak onaydan sonra değişmiş. Yeniden gösterip onay alın.")
    onceki = gonderilmis(kod)
    if onceki:
        raise Hata(f"Bu ileti zaten gönderilmiş: {onceki['zaman']}")
    yanit = cagir("/smtp/email", govde | {"headers": {"IdempotencyKey": f"mza-{gercek}"}})
    GUNLUK.parent.mkdir(parents=True, exist_ok=True)
    with GUNLUK.open("a", encoding="utf-8") as f:
        f.write(json.dumps({"kod": kod, "zaman": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                            "kime": govde["to"][0]["email"], "konu": govde["subject"],
                            "messageId": yanit.get("messageId")}, ensure_ascii=False) + "\n")
    return f"Brevo kabul etti: {govde['to'][0]['email']} ({yanit.get('messageId')})"


def main(argv=None):
    a = argparse.ArgumentParser(description="MZA giden posta (Brevo)")
    alt = a.add_subparsers(dest="komut", required=True)
    alt.add_parser("kontrol")
    alt.add_parser("goster").add_argument("taslak")
    g = alt.add_parser("gonder")
    g.add_argument("taslak")
    g.add_argument("--kod", required=True)
    s = a.parse_args(argv)
    try:
        print(kontrol() if s.komut == "kontrol" else goster(s.taslak) if s.komut == "goster" else gonder(s.taslak, s.kod))
    except (Hata, OSError) as h:
        print(f"HATA: {h}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
