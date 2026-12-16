"""Bilgi kirliliğini önleme: işe yaramayacak veriyi çalışma dalından siler (git geçmişinde kalır, geri alınabilir).

Silinenler:
  tahmin/<gün>/        HAM_TAHMIN_GUN günden eski çalışma özetleri. İçlerindeki istasyon değerleri zaten
                       dogrulama/kayit.jsonl'da, yayımlanan nokta sayıları arsiv/bulten.jsonl'da; en uzun öncü süre
                       (16 gün) + ölçüm gecikmesi (4 gün) geçince başka işe yaramazlar.
  kayit.jsonl satırı   gecesinin üzerinden OLCUMSUZ_GUN gün geçmiş ve hâlâ ölçümü olmayan kayıt: ölçüm artık
                       gelmeyecek (METAR arşivi 4 gün, TTB/SYNOP gecikmesi en çok 2 gün), sınamaya hiç giremez.
Silinmeyenler: ölçümler (gece en düşükleri, TTB okumaları), ölçümlü kayıtlar, öğrenme geçmişi, bilgi bankası,
bülten arşivi, test sonuçları. Bunlar Ayaz'ın öğrenmesinin malzemesidir.
"""
import os
import shutil
from datetime import date, timedelta

from .ortak import TR

HAM_TAHMIN_GUN = 21
OLCUMSUZ_GUN = 10


def kayit_buda(kayitlar, simdi):
    sinir = (simdi.astimezone(TR).date() - timedelta(days=OLCUMSUZ_GUN)).isoformat()
    kalan = {a: k for a, k in kayitlar.items() if k.get("olcum_c") is not None or k["gece"] >= sinir}
    return kalan, len(kayitlar) - len(kalan)


def tahmin_buda(cikti, simdi):
    kok = os.path.join(cikti, "tahmin")
    if not os.path.isdir(kok):
        return []
    sinir = simdi.astimezone(TR).date() - timedelta(days=HAM_TAHMIN_GUN)
    silinen = []
    for gun in sorted(os.listdir(kok)):
        try:
            g = date.fromisoformat(gun)
        except ValueError:
            continue
        if g < sinir:
            shutil.rmtree(os.path.join(kok, gun))
            silinen.append(gun)
    return silinen
