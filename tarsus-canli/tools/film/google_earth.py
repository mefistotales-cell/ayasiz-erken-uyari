"""Google Earth turu: public/data/tur.json duraklarından gx:Tour içeren KML üretir.
Kullanım: python google_earth.py <çıktı.kml> [kisa]     Kamera yolu yükseklik karolarıyla denetlenir."""
import json, math, sys
from pathlib import Path
from xml.sax.saxutils import escape
import numpy as np
from PIL import Image
from scipy import ndimage as ndi

KOK = Path(__file__).resolve().parents[2] / 'public'; HZ = 10; ADIM = 1.0  # örnek/sn, kamera noktası aralığı (sn)
UZAK = {'koy': 1400, 'sehir': 700, 'tarih': 360}; HIZ = {'koy': 520, 'sehir': 170, 'tarih': 90}; EGIM = {'koy': 62, 'sehir': 57, 'tarih': 60}; BEKLE = {'koy': 0, 'sehir': 0, 'tarih': 7}
KISA = ['Kleopatra Kapısı', 'St. Paul Kuyusu', 'Tarsus Ulu Camii', 'Kırkkaşık Bedesteni', 'St. Paul Kilisesi', 'Donuktaş', 'Tarsus Şelalesi', 'Eshab-ı Kehf', 'Sağlıklı', 'Taşkuyu Mağarası', 'Gülek Kalesi']
EK_UZAK = {'Gülek Kalesi': 900, 'Eshab-ı Kehf': 600, 'Taşkuyu Mağarası': 700, 'Tarsus Şelalesi': 420}

_k = {}
def karo(z, x, y):
    if (z, x, y) not in _k:
        f = KOK / f'geo/h/{z}/{x}/{y}.webp'
        _k[z, x, y] = None if not f.exists() else (lambda a: a[..., 0].astype('float32') * 256 + a[..., 1] - 32768)(np.asarray(Image.open(f).convert('RGB')))
    return _k[z, x, y]
def zemin(lon, lat):
    for z in (12, 11, 10, 9, 8):
        n = 2 ** z; u = (lon + 180) / 360 * n; r = math.radians(lat); v = (1 - math.asinh(math.tan(r)) / math.pi) / 2 * n
        k = karo(z, int(u), int(v))
        if k is not None: return float(k[min(255, int(v % 1 * 256)), min(255, int(u % 1 * 256))])
    return 0.0

def yol(d):
    lat0 = math.radians(37); mx, my = 111320 * math.cos(lat0), 110950
    X = np.array([p['lon'] for p in d]) * mx; Y = np.array([p['lat'] for p in d]) * my; uz = np.array([EK_UZAK.get(p['ad'], UZAK[p['tur']]) for p in d], float)
    t, b = [3.0], [3.0 + BEKLE[d[0]['tur']]]
    for i in range(1, len(d)):
        L = math.hypot(X[i] - X[i - 1], Y[i] - Y[i - 1]); a, c = d[i - 1], d[i]; h = (HIZ[a['tur']] + HIZ[c['tur']]) / 2 if L < 6000 else 600
        t.append(b[-1] + max(2.0, L / h)); b.append(t[-1] + BEKLE[c['tur']])
    n = int((b[-1] + 4) * HZ); s = np.arange(n) / HZ; an = np.array([v for q in zip(t, b) for v in q]) + np.tile([0, 1e-6], len(d)); iki = lambda a: np.repeat(a, 2)
    g = lambda a, sg: ndi.gaussian_filter1d(a, sg * HZ, mode='nearest')
    x, y = g(np.interp(s, an, iki(X)), 1.1), g(np.interp(s, an, iki(Y)), 1.1); km = np.exp(g(np.interp(s, an, iki(np.log(uz))), 1.6)); eg = g(np.interp(s, an, iki(np.array([EGIM[p['tur']] for p in d], float))), 1.6)
    # hızlı geçilen uzun aralarda kamera yükselir: saniyede en çok uzaklığın 0,4 katı yol
    v = np.hypot(np.gradient(x), np.gradient(y)) * HZ; km = np.exp(g(np.log(np.maximum(km, ndi.maximum_filter1d(v, 3 * HZ) / .4)), 1.3))
    # bakış yönü: genişçe yumuşatılmış gidiş yönü; dururken yavaşça çevresinde döner, dönüş hızı sınırlı
    dx, dy = np.gradient(g(x, 2.5)) * HZ, np.gradient(g(y, 2.5)) * HZ; yon = np.zeros(n); son = math.degrees(math.atan2(dx[40], dy[40])); dur = np.zeros(n, bool)
    for i, p in enumerate(d):
        if p['tur'] == 'tarih': dur[int((t[i] - .5) * HZ):int((b[i] + .5) * HZ)] = True
    for i in range(n):
        if dur[i] or math.hypot(dx[i], dy[i]) < 12: son += 11 / HZ
        else: f = (math.degrees(math.atan2(dx[i], dy[i])) - son + 180) % 360 - 180; son += max(-20 / HZ, min(20 / HZ, f))
        yon[i] = son
    yon = g(yon, 1.2)
    # yükseklik: zemini izler; kamera ve bakış çizgisi her yerde zeminden yüksek kalana dek kaldırılır
    lon, lat = x / mx, y / my; alt = g(ndi.maximum_filter1d(np.array([zemin(*q) for q in zip(lon, lat)]), 2 * HZ), 1.5); h, e = np.radians(yon), np.radians(eg)
    def pay(alt):
        en = np.full(n, 1e9)
        for q in (1, .8, .6, .4):
            r = km * q; zx, zy = lon - np.sin(h) * np.sin(e) * r / mx, lat - np.cos(h) * np.sin(e) * r / my
            en = np.minimum(en, alt + np.cos(e) * r - np.array([zemin(*p) for p in zip(zx, zy)]) - np.cos(e) * r * .45)
        return en
    for _ in range(12):
        p = pay(alt)
        if p.min() >= 0: break
        alt = alt + g(ndi.maximum_filter1d(np.maximum(-p, 0), 4 * HZ), 1.5) * 1.05
    return dict(n=n, s=s, lon=lon, lat=lat, alt=alt, yon=yon, eg=eg, uz=km, t=np.array(t), b=np.array(b), pay=pay(alt).min(), hiz=np.hypot(np.gradient(x), np.gradient(y)) * HZ / km, don=np.abs(np.gradient(yon)) * HZ)

def kml(d, y, ad):
    bak = lambda i: f'<LookAt><longitude>{y["lon"][i]:.6f}</longitude><latitude>{y["lat"][i]:.6f}</latitude><altitude>{y["alt"][i]:.1f}</altitude><heading>{y["yon"][i] % 360:.2f}</heading><tilt>{y["eg"][i]:.2f}</tilt><range>{y["uz"][i]:.1f}</range><altitudeMode>absolute</altitudeMode></LookAt>'
    uc = lambda i, sn, m: f'<gx:FlyTo><gx:duration>{sn}</gx:duration><gx:flyToMode>{m}</gx:flyToMode>{bak(i)}</gx:FlyTo>'
    yazi = lambda i, o: f'<gx:AnimatedUpdate><gx:duration>0.6</gx:duration><Update><targetHref></targetHref><Change><LabelStyle targetId="y{i}"><scale>{o}</scale></LabelStyle><IconStyle targetId="n{i}"><scale>{min(o, .7)}</scale></IconStyle></Change></Update></gx:AnimatedUpdate>'
    st = int(ADIM * HZ); son = (y['n'] - 1) // st; olay = {}
    for i, _ in enumerate(d):
        olay.setdefault(max(0, int(y['t'][i] - 2)), []).append(yazi(i, 1.5 if d[i]['tur'] == 'tarih' else 1.2)); olay.setdefault(min(son - 1, int(math.ceil(y['b'][i] + 1.4))), []).append(yazi(i, 0))
    P = ''.join(f'<Placemark><name>{escape(p["ad"])}</name><Style><IconStyle id="n{i}"><color>{"ff3cb4ff" if p["tur"] == "tarih" else "ffffffff"}</color><scale>0</scale><Icon></Icon></IconStyle><LabelStyle id="y{i}"><color>{"ff8cd8ff" if p["tur"] == "tarih" else "ffffffff"}</color><scale>0</scale></LabelStyle></Style><Point><coordinates>{p["lon"]},{p["lat"]},0</coordinates></Point></Placemark>\n' for i, p in enumerate(d))
    genis = lambda sn, yon: f'<gx:FlyTo><gx:duration>{sn}</gx:duration><gx:flyToMode>bounce</gx:flyToMode><LookAt><longitude>34.86</longitude><latitude>37.03</latitude><altitude>300</altitude><heading>{yon % 360:.1f}</heading><tilt>50</tilt><range>62000</range><altitudeMode>absolute</altitudeMode></LookAt></gx:FlyTo>'
    T = genis(1, 0) + '<gx:Wait><gx:duration>2.5</gx:duration></gx:Wait>' + uc(0, 9, 'bounce') + '\n' + ''.join(''.join(olay.get(k, [])) + uc((k + 1) * st, ADIM, 'smooth') + '\n' for k in range(son)) + genis(9, 0) + '<gx:Wait><gx:duration>3</gx:duration></gx:Wait>'
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<kml xmlns="http://www.opengis.net/kml/2.2" xmlns:gx="http://www.google.com/kml/ext/2.2"><Document><name>{ad}</name><open>1</open>\n<gx:Tour><name>{ad}</name><gx:Playlist>\n{T}</gx:Playlist></gx:Tour>\n<Folder><name>Duraklar</name>\n{P}</Folder></Document></kml>\n'

if __name__ == '__main__':
    d = json.loads((KOK / 'data/tur.json').read_text()); kisa = 'kisa' in sys.argv[2:]
    if kisa: d = [next(p for p in d if p['ad'] == a) for a in KISA]
    y = yol(d); ad = 'Tarsus deneme uçuşu' if kisa else 'Tarsus: bütün mahalle ve köyler'; Path(sys.argv[1]).write_text(kml(d, y, ad), encoding='utf8')
    print(f'{ad}: {len(d)} durak, {y["n"] / HZ / 60:.1f} dk, en dar yükseklik payı {y["pay"]:.0f} m, hız en çok {y["hiz"].max():.2f} uzaklık/sn, dönüş en çok {y["don"].max():.1f} derece/sn')
