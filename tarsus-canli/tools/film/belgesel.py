"""Belgesel uçuşu: seçili duraklar arasında yükselip alçalan, durakların çevresinde dönen tek kesintisiz kamera yolu.
Kullanım: python belgesel.py <senaryo.json> <çıktı.kml> <kareler.json>   (kareler.json: her kare için kamera ve yazıların ekrandaki yeri)
Ekranda akış hızı sabit kalsın diye yatay ilerleme, o anki bakış uzaklığıyla orantılıdır."""
import json, math, sys
from pathlib import Path
import numpy as np
from scipy import ndimage as ndi
sys.path.insert(0, str(Path(__file__).parent))
from google_earth import zemin, KOK

FPS = 30; MX = 111320 * math.cos(math.radians(37)); MY = 110950; AKIS = 0.5  # ekranda en çok: saniyede uzaklığın yarısı
aci = lambda a, b: (b - a + 180) % 360 - 180
yum = lambda s: s * s * s * (s * (6 * s - 15) + 10)

def yol(D):
    X, Y, R, E, H, F, olay, t = [], [], [], [], [], [], [], 0
    yon = D[0]['yon']
    for i, d in enumerate(D):
        x, y = d['lon'] * MX, d['lat'] * MY
        if i:
            p = D[i - 1]; x0, y0 = p['lon'] * MX, p['lat'] * MY; L = math.hypot(x - x0, y - y0); r0, r1 = p['uzak'], d['uzak']; tepe = max(r0, r1, d.get('tepe', min(9000, .42 * L)))
            T = 3.0
            while True:  # geçiş süresi: akış hızı sınırını aşmayan en kısa süre
                s = np.linspace(0, 1, int(T * FPS)); lr = np.log(r0) + (np.log(r1) - np.log(r0)) * yum(s); tp = math.log(tepe) - max(np.log(r0) * .5 + np.log(r1) * .5, 0) if tepe > max(r0, r1) * 1.01 else 0
                lr = lr + max(tp, 0) * np.sin(np.pi * s) ** 2; r = np.exp(lr); hiz = r * np.minimum(1, np.minimum(s, 1 - s) * 7 + .02); q = np.cumsum(hiz); k = L / (q[-1] / FPS)
                lrh = np.abs(np.gradient(lr)).max() * FPS
                if (k <= AKIS and lrh <= 1.05) or T > 40: break
                T += .25
            q = (q - q[0]) / (q[-1] - q[0]); uzun = L > 4000; yd = math.degrees(math.atan2(x - x0, y - y0)); w = np.sin(np.pi * s) ** 2
            # uzun geçişte kamera gidiş yönüne döner ve ufka bakar
            if uzun: a = yon + aci(yon, yd) * yum(np.clip(s / .5, 0, 1)); hh = a + aci(a[-1], d['yon']) * yum(np.clip((s - .5) / .5, 0, 1))
            else: hh = yon + aci(yon, d['yon']) * yum(s)
            e = p['egim'] + (d['egim'] - p['egim']) * yum(s) + (max(0, d.get('ufuk', 76) - max(p['egim'], d['egim'])) * w if uzun else 0)
            X += list(x0 + (x - x0) * q); Y += list(y0 + (y - y0) * q); R += list(lr); E += list(e); H += list(hh); F += list(p['fov'] + (d['fov'] - p['fov']) * s); t += len(s) / FPS; yon = hh[-1]
        n = int(d['sure'] * FPS); u = np.arange(n) / FPS; g = d.get('don', 7); olay.append((t, t + d['sure'])); ilerle = d.get('ileri', 0)
        X += list(x + ilerle * np.sin(math.radians(yon)) * u); Y += list(y + ilerle * np.cos(math.radians(yon)) * u); R += [math.log(d['uzak'])] * n; E += [d['egim']] * n; H += list(yon + g * u); F += [d['fov']] * n; yon += g * d['sure']; t += d['sure']
        if ilerle: D[i] = {**d, 'lon': X[-1] / MX, 'lat': Y[-1] / MY}
    sm = lambda a, s: ndi.gaussian_filter1d(np.unwrap(a, period=360) if a is H else np.array(a, float), s * FPS, mode='nearest')
    x, y, r, e, h, f = sm(X, .45), sm(Y, .45), np.exp(sm(R, .6)), sm(E, .7), sm(H, .7), sm(F, .8); lon, lat = x / MX, y / MY; n = len(x)
    adim = 3; ii = np.arange(0, n, adim); z = lambda lo, la: np.interp(np.arange(n), ii, [zemin(a, b) for a, b in zip(lo[ii], la[ii])])
    alt = ndi.gaussian_filter1d(ndi.maximum_filter1d(z(lon, lat), FPS), 1.2 * FPS, mode='nearest'); hr, er = np.radians(h), np.radians(e)
    def eksik():
        m = np.full(n, 1e9)
        for q in (1, .75, .5, .3): d = r * q; m = np.minimum(m, alt + np.cos(er) * d - z(lon - np.sin(hr) * np.sin(er) * d / MX, lat - np.cos(hr) * np.sin(er) * d / MY) - .3 * np.cos(er) * d - 15)
        return m
    for _ in range(15):
        m = eksik()
        if m.min() >= 0: break
        alt = alt + ndi.gaussian_filter1d(ndi.maximum_filter1d(np.maximum(-m, 0), 3 * FPS), 1.2 * FPS, mode='nearest') * 1.05
    akis = np.hypot(np.gradient(x), np.gradient(y)) * FPS / r
    print(f'{n / FPS:.1f} sn, {n} kare | akış en çok {akis.max():.2f}/sn | dönüş en çok {np.abs(np.gradient(h)).max() * FPS:.0f}°/sn | yükseklik payı en az {eksik().min():.0f} m | durak süreleri {[(round(a, 1), round(b, 1)) for a, b in olay]}')
    return dict(lon=lon, lat=lat, alt=alt, yon=h, egim=e, uzak=r, fov=f, n=n, olay=olay)

def bakis(y, i): return f'<LookAt><longitude>{y["lon"][i]:.7f}</longitude><latitude>{y["lat"][i]:.7f}</latitude><altitude>{y["alt"][i]:.2f}</altitude><heading>{y["yon"][i] % 360:.3f}</heading><tilt>{y["egim"][i]:.3f}</tilt><range>{y["uzak"][i]:.2f}</range><altitudeMode>absolute</altitudeMode><gx:horizFov>{y["fov"][i]:.3f}</gx:horizFov></LookAt>'
def kml(y, ad, bas=0, son=None):
    son = y['n'] - 1 if son is None else son; st = 3; N = range(bas, son - st + 1, st)
    T = f'<gx:FlyTo><gx:duration>{1 / FPS:.6f}</gx:duration><gx:flyToMode>bounce</gx:flyToMode>{bakis(y, bas)}</gx:FlyTo>\n' + ''.join(f'<gx:FlyTo><gx:duration>{st / FPS}</gx:duration><gx:flyToMode>smooth</gx:flyToMode>{bakis(y, i + st)}</gx:FlyTo>\n' for i in N)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<kml xmlns="http://www.opengis.net/kml/2.2" xmlns:gx="http://www.google.com/kml/ext/2.2"><Document><name>{ad}</name><open>1</open>{bakis(y, bas)}<gx:Tour><name>{ad}</name><gx:Playlist>\n{T}</gx:Playlist></gx:Tour></Document></kml>\n'

def ekran(y, d, W=1920, Hh=1080):
    """Bir noktanın her karede ekrandaki yeri (görünmüyorsa None)."""
    h, e = np.radians(y['yon']), np.radians(y['egim']); r = y['uzak']; fx, fy, fz = np.sin(h) * np.sin(e), np.cos(h) * np.sin(e), -np.cos(e)
    dx, dy = (d['lon'] - y['lon']) * MX + fx * r, (d['lat'] - y['lat']) * MY + fy * r; dz = zemin(d['lon'], d['lat']) + d.get('boy', 12) - y['alt'] + fz * r
    sx, sy = np.cos(h), -np.sin(h); ux, uy, uz = np.sin(h) * np.cos(e), np.cos(h) * np.cos(e), np.sin(e); D = dx * fx + dy * fy + dz * fz; o = W / 2 / np.tan(np.radians(y['fov']) / 2)
    X, Y = W / 2 + o * (dx * sx + dy * sy) / D, Hh / 2 - o * (dx * ux + dy * uy + dz * uz) / D; return [[round(float(a), 1), round(float(b), 1)] if c > 0 else None for a, b, c in zip(X, Y, D)]

if __name__ == '__main__':
    s = json.loads(Path(sys.argv[1]).read_text()); tur = {p['ad']: p for p in json.loads((KOK / 'data/tur.json').read_text())}
    D = [{'fov': 42, **({k: tur[d['yer']][k] for k in ('lon', 'lat')} if 'yer' in d else {}), **d} for d in s['duraklar']]; asil = [dict(d) for d in D]
    y = yol(D); Path(sys.argv[2]).write_text(kml(y, s['ad']), encoding='utf8')
    Path(sys.argv[3]).write_text(json.dumps({'n': y['n'], 'fps': FPS, 'yazilar': [{'ad': d['yazi'], 'bilgi': d.get('bilgi', ''), 'bas': o[0], 'son': o[1], 'yer': ekran(y, d)} for d, o in zip(asil, y['olay']) if d.get('yazi')]}, ensure_ascii=False))
