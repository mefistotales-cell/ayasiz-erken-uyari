"""İstasyon kalite standardı: bütün gözlem kaynaklarına (METAR havalimanı, TTB iMetos, ileride SYNOP) aynı kural.

Üç katman (WMO'nun gözlem kalite denetimi yaklaşımındaki sıra: okuma → zaman tutarlılığı → istasyon güvenilirliği;
eşik sayıları bu projenin seçimidir ve Çukurova kışı için yazılmıştır, WMO'dan alınmış sayı değildir):

1. Okuma denetimi (her okuma): `aralik` (−20…+50 °C dışı), `sicrama` (önceki geçerli okumaya göre 90 dk içinde
   6 °C'den büyük değişim), `takili` (sıcaklık ve nem art arda 6 okumada hiç değişmemiş; yalnız nemi olan kaynakta).
   İşaretli okuma gece en düşüğüne girmez, kayıttan silinmez.
2. Gece denetimi: gece penceresi (yerel 18:00 – ertesi 09:00) dört dilimin her birinde ölçüm ve en az 12 okuma
   (gozlem.gece_enkucukleri). Eksik gece en düşüğü sıcak gösterir, yazılmaz.
3. İstasyon sınıfı (son 7 gece; kayıt başlamadan önceki geceler sayılmaz):
   A  sayılır gece oranı ≥ %85 ve son ölçüm ≤ 24 saat     → doğrulamada kullanılır
   B  sayılır gece oranı ≥ %55 ve son ölçüm ≤ 24 saat     → doğrulamada kullanılır, izlenir
   C  oran düşük ya da 24 saattir ölçüm yok                → doğrulamaya girmez
   yeni  kaydı 3 geceden kısa                              → doğrulamaya girmez, gece biriktikçe sınıf alır
   Sınıf yalnız hangi ölçümün doğrulama ölçütlerine gireceğini belirler; tahmin sayılarını değiştirmez.
Ek işaret (dışlamaz): `komsu_farki` — aynı gece, 15 km içindeki en az iki başka istasyonun ortancasından 5 °C'den büyük
fark. Vadi tabanı ile yamaç arasında bu kadar fark gerçek olabilir; bu yüzden yalnız raporlanır.
"""
from datetime import datetime, timedelta, timezone
import math

from .ortak import TR

ARALIK_C = (-20.0, 50.0)
SICRAMA_C, SICRAMA_DK = 6.0, 90
TAKILI_SERI = 6
GECE_SAYISI = 7
SINIF_A, SINIF_B = 0.85, 0.55
EN_AZ_GECE = 3
SESSIZ_SAAT = 24
# METAR gecesi günde iki toplamada yazılır: son tam gecenin yaşı 24 saati olağan olarak aşabilir
METAR_SESSIZ_SAAT = 48
KOMSU_KM, KOMSU_FARK_C = 15.0, 5.0
KULLANILIR = ("A", "B")

STANDART = {
    "okuma": {"aralik_c": list(ARALIK_C), "sicrama": f"{SICRAMA_DK} dk içinde > {SICRAMA_C} °C", "takili": f"{TAKILI_SERI} okuma aynı"},
    "gece": "yerel 18:00 – ertesi 09:00; dört dilimin her birinde ölçüm, en az 12 okuma",
    "sinif": {"A": f"son {GECE_SAYISI} gecede sayılır gece ≥ %{round(SINIF_A * 100)}, son ölçüm ≤ {SESSIZ_SAAT} sa",
              "B": f"sayılır gece ≥ %{round(SINIF_B * 100)}, son ölçüm ≤ {SESSIZ_SAAT} sa",
              "C": f"daha düşük oran ya da ölçüm gelmiyor (METAR: son tam gece {METAR_SESSIZ_SAAT} sa'ten eski)", "yeni": f"kayıt {EN_AZ_GECE} geceden kısa"},
    "kullanilir": list(KULLANILIR),
    "komsu_farki": f"{KOMSU_KM:g} km içindeki ≥2 istasyonun ortancasından > {KOMSU_FARK_C:g} °C (yalnız işaret)",
    "not": "Eşikler bu projenin seçimidir; yöntem sırası WMO gözlem kalite denetimi yaklaşımını izler.",
}


def okuma_denetle(seri, sicaklik="sicaklik_c", nem="nem_yuzde", zaman="_z"):
    """Zamana göre sıralı okuma listesine (dict) `_kalite` işaret listesi koyar; listeyi döndürür.
    Sıçrama, önceki işaretsiz okumaya göre ölçülür (tek hatalı okuma sonrakini de işaretletmesin)."""
    onceki = None
    seri_say, son_cift = 1, None
    for r in seri:
        k = []
        t = r.get(sicaklik)
        if t is None or not ARALIK_C[0] <= t <= ARALIK_C[1]:
            k.append("aralik")
        elif onceki is not None:
            dk = (r[zaman] - onceki[zaman]).total_seconds() / 60
            if dk <= SICRAMA_DK and abs(t - onceki[sicaklik]) > SICRAMA_C:
                k.append("sicrama")
        if nem is not None and r.get(nem) is not None:
            cift = (t, r.get(nem))
            seri_say = seri_say + 1 if cift == son_cift else 1
            son_cift = cift
            if seri_say >= TAKILI_SERI:
                k.append("takili")
        r["_kalite"] = k
        if not k:
            onceki = r
    return seri


def metar_denetle(raporlar):
    """aviationweather/IEM biçimindeki METAR raporlarını ({icaoId, obsTime, temp}) okuma denetiminden geçirir;
    işaretsizleri ve işaret sayısını döndürür. METAR'da nem alanı yok sayılır (takılı denetimi uygulanmaz)."""
    gruplar = {}
    for r in raporlar:
        if r.get("obsTime") and r.get("icaoId"):
            gruplar.setdefault(r["icaoId"], {})[r["obsTime"]] = r
    temiz, isaretli = [], {}
    for icao, d in gruplar.items():
        seri = [dict(r, _z=datetime.fromtimestamp(r["obsTime"], timezone.utc),
                     _t=float(r["temp"]) if isinstance(r.get("temp"), (int, float)) else None)
                for _, r in sorted(d.items())]
        okuma_denetle(seri, sicaklik="_t", nem=None)
        for r in seri:
            if r["_kalite"]:
                isaretli[icao] = isaretli.get(icao, 0) + 1
            else:
                temiz.append({k: v for k, v in r.items() if not k.startswith("_")})
    return temiz, isaretli


def _km(a, b, c, d):
    p = math.pi / 180
    x = (math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2)
    return 12742 * math.asin(math.sqrt(x))


def sinif_ver(sayilir, olasi, son_olcum_yas_saat, sessiz_saat=SESSIZ_SAAT):
    if son_olcum_yas_saat is None or son_olcum_yas_saat > sessiz_saat:
        return "C"
    if olasi < EN_AZ_GECE:
        return "yeni"
    oran = sayilir / olasi
    return "A" if oran >= SINIF_A else "B" if oran >= SINIF_B else "C"


def istasyon_siniflari(simdi, metar_gece=None, metar_ilk=None, ttb_sureklilik=None, konumlar=None):
    """{kayıt adı: {"sinif", "sayilir_gece", "olasi_gece", "oran", "son_olcum_yas_saat", "kaynak"}}.

    metar_gece: {icao: {gece: {...}}}; metar_ilk: {icao: ilk kayıtlı gece} (yoksa en eski gece);
    ttb_sureklilik: ttb.sureklilik çıktısı (kayıt adı "TTB:<kimlik>"); konumlar: {kayıt adı: (enlem, boylam)}."""
    bugun = simdi.astimezone(TR).date()
    son7 = [(bugun - timedelta(days=g)).isoformat() for g in range(1, GECE_SAYISI + 1)]
    sonuc = {}
    for icao, geceler in (metar_gece or {}).items():
        ilk = (metar_ilk or {}).get(icao) or (min(geceler) if geceler else None)
        olasi = [g for g in son7 if ilk and g >= ilk]
        sayilir = sum(1 for g in olasi if g in geceler)
        son = max(geceler) if geceler else None
        # METAR gecesi ertesi sabah 09:00'da kapanır: son gecenin yaşı, o sabahtan bu yana geçen süre
        yas = None
        if son:
            d = datetime.fromisoformat(son).date() + timedelta(days=1)
            yas = round((simdi - datetime(d.year, d.month, d.day, 9, tzinfo=TR)).total_seconds() / 3600, 1)
        sonuc[icao] = {"kaynak": "metar", "sayilir_gece": sayilir, "olasi_gece": len(olasi),
                       "oran": round(sayilir / len(olasi), 2) if olasi else None, "son_olcum_yas_saat": yas,
                       "sinif": sinif_ver(sayilir, len(olasi), max(yas, 0) if yas is not None else None, METAR_SESSIZ_SAAT)}
    for iid, s in (ttb_sureklilik or {}).items():
        gec = {g: v for g, v in (s.get("geceler") or {}).items() if g in son7}
        sayilir = sum(1 for v in gec.values() if v.get("sayilir"))
        yas = None
        if s.get("son_olcum"):  # kayıttaki yaş, dosyanın yazıldığı anındır: şimdiye göre yeniden hesaplanır
            yas = round((simdi - datetime.fromisoformat(s["son_olcum"])).total_seconds() / 3600, 1)
        elif s.get("son_olcum_yas_dk") is not None:
            yas = round(s["son_olcum_yas_dk"] / 60, 1)
        sonuc["TTB:" + iid] = {"kaynak": "ttb", "ad": s.get("ad"), "sayilir_gece": sayilir, "olasi_gece": len(gec),
                               "oran": round(sayilir / len(gec), 2) if gec else None, "son_olcum_yas_saat": yas,
                               "kalite_isaretli_24s": s.get("kalite_isaretli_24s"),
                               "sinif": sinif_ver(sayilir, len(gec), yas)}
    return sonuc


def komsu_farki(gece_degerleri, konumlar):
    """gece_degerleri: {kayıt adı: {gece: en_dusuk_c}} → [{"istasyon", "gece", "deger_c", "komsu_ortanca_c", "komsu"}]."""
    isaret = []
    geceler = sorted({g for v in gece_degerleri.values() for g in v})
    for g in geceler:
        o = {i: v[g] for i, v in gece_degerleri.items() if g in v and i in konumlar}
        for i, t in o.items():
            kom = [x for j, x in o.items() if j != i and _km(*konumlar[i], *konumlar[j]) <= KOMSU_KM]
            if len(kom) < 2:
                continue
            kom.sort()
            ort = kom[len(kom) // 2] if len(kom) % 2 else (kom[len(kom) // 2 - 1] + kom[len(kom) // 2]) / 2
            if abs(t - ort) > KOMSU_FARK_C:
                isaret.append({"istasyon": i, "gece": g, "deger_c": t, "komsu_ortanca_c": round(ort, 1), "komsu": len(kom)})
    return isaret
