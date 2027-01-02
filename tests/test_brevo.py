import importlib.util
import json
from pathlib import Path

import pytest

_yol = Path(__file__).resolve().parents[1] / "ihracat" / "araclar" / "brevo.py"
_spec = importlib.util.spec_from_file_location("mza_brevo", _yol)
brevo = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(brevo)

TASLAK = "Kime: alici@example.com\nAd: Alıcı\nKonu: IQF çilek\n\nMerhaba,\nikinci satır <b>\n\nMZA\n"


@pytest.fixture
def ortam(tmp_path, monkeypatch):
    cagrilar = []

    def sahte(yol, govde=None):
        cagrilar.append((yol, govde))
        return {"messageId": "<1@example>"}

    monkeypatch.setattr(brevo, "cagir", sahte)
    monkeypatch.setattr(brevo, "GUNLUK", tmp_path / "ciktilar" / "gonderilen.jsonl")
    taslak = tmp_path / "t.txt"
    taslak.write_text(TASLAK, encoding="utf-8")
    return taslak, cagrilar


def _kod(taslak):
    return brevo.goster(taslak).rsplit("Onay kodu: ", 1)[1]


def test_onaylanan_taslak_mza_adresiyle_gider_ve_gunluge_yazilir(ortam):
    taslak, cagrilar = ortam
    brevo.gonder(taslak, _kod(taslak))
    yol, govde = cagrilar[0]
    assert yol == "/smtp/email"
    assert govde["sender"]["email"] == govde["replyTo"]["email"] == "mza@mzasyg.com"
    assert govde["to"] == [{"email": "alici@example.com", "name": "Alıcı"}]
    assert "<p>Merhaba,<br>ikinci satır &lt;b&gt;</p><p>MZA</p>" in govde["htmlContent"]
    assert json.loads(brevo.GUNLUK.read_text(encoding="utf-8"))["kime"] == "alici@example.com"


def test_goster_gondermez(ortam):
    taslak, cagrilar = ortam
    assert "alici@example.com" in brevo.goster(taslak)
    assert cagrilar == []


@pytest.mark.parametrize("eski,yeni", [("alici@", "baska@"), ("ikinci", "üçüncü"), ("IQF", "Blok")])
def test_onaydan_sonra_degisen_taslak_gitmez(ortam, eski, yeni):
    taslak, cagrilar = ortam
    kod = _kod(taslak)
    taslak.write_text(TASLAK.replace(eski, yeni), encoding="utf-8")
    with pytest.raises(brevo.Hata, match="değişmiş"):
        brevo.gonder(taslak, kod)
    assert cagrilar == []


def test_degisen_ek_onayi_bozar(ortam, tmp_path):
    taslak, cagrilar = ortam
    ek = tmp_path / "teklif.pdf"
    ek.write_bytes(b"bir")
    taslak.write_text(TASLAK.replace("\n\n", f"\nEk: {ek}\n\n", 1), encoding="utf-8")
    kod = _kod(taslak)
    ek.write_bytes(b"iki")
    with pytest.raises(brevo.Hata, match="değişmiş"):
        brevo.gonder(taslak, kod)
    assert cagrilar == []


def test_ayni_ileti_iki_kez_gitmez(ortam):
    taslak, cagrilar = ortam
    kod = _kod(taslak)
    brevo.gonder(taslak, kod)
    with pytest.raises(brevo.Hata, match="zaten"):
        brevo.gonder(taslak, kod)
    assert len(cagrilar) == 1


@pytest.mark.parametrize("bozuk", [
    TASLAK.replace("alici@example.com", "a@example.com, b@example.com"),
    TASLAK.replace("alici@example.com", "adres-degil"),
    TASLAK.replace("Konu: IQF çilek", "Konu:"),
    TASLAK.replace("Ad:", "Bcc:"),
    "Kime: alici@example.com\nKonu: boş\n\n",
])
def test_bozuk_taslak_reddedilir(ortam, bozuk):
    taslak, _ = ortam
    taslak.write_text(bozuk, encoding="utf-8")
    with pytest.raises(brevo.Hata):
        brevo.goster(taslak)


@pytest.mark.parametrize("liste,tamam", [
    ([{"email": "mza@mzasyg.com", "active": True}], True),
    ([{"email": "mza@mzasyg.com", "active": False}], False),
    ([], False),
])
def test_kontrol_dogrulanmamis_gondereni_bildirir(monkeypatch, liste, tamam):
    monkeypatch.setattr(brevo, "cagir", lambda yol, govde=None: {"senders": liste})
    if tamam:
        assert "hazır" in brevo.kontrol()
    else:
        with pytest.raises(brevo.Hata):
            brevo.kontrol()
