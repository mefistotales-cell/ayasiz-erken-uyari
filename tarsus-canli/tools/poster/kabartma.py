# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy","pillow","scipy","shapely>=2.1","requests","rasterio","pyproj","pyarrow"]
# ///
"""Poster haritanın zeminini üretir: yükseklik renkleri, orman ve yerleşim, yumuşak gölgeli kabartma, deniz.
Kullanım: python kabartma.py <overture klasörü (ov_su.parquet)> <çalışma klasörü>
Çıktı: pafta.tif (EPSG:32636, 15 m; ilçe dışı soluk), yukseklik.tif, pafta.json, renk.json"""
import io, json, math, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, pyarrow.parquet as pq, rasterio, requests, shapely as shp
from PIL import Image
from pyproj import Transformer
from rasterio.features import rasterize
from rasterio.transform import Affine, from_origin
from rasterio.warp import Resampling, reproject
from scipy import ndimage as ndi

KOK = Path(__file__).resolve().parents[2]; OV, IS = Path(sys.argv[1]), Path(sys.argv[2]); IS.mkdir(parents=True, exist_ok=True)
OLCEK, SAYFA, COZ, UST = 170_000, (0.420, 0.594), 15.0, 5_000      # ölçek, A2 (m), metre/piksel, ilçenin üstündeki pay (m)
EPSG = 32636
utm = Transformer.from_crs(4326, EPSG, always_xy=True).transform; cog = Transformer.from_crs(EPSG, 4326, always_xy=True).transform
t0 = time.time(); not_ = lambda *a: print(f'{time.time() - t0:5.0f}s', *a, flush=True)

ilce = shp.transform(shp.Polygon(json.load(open(KOK / 'public/geo/ilce.json'))[0]), utm, interleaved=False)
x0, y0, x1, y1 = ilce.bounds; en, boy = SAYFA[0] * OLCEK, SAYFA[1] * OLCEK
sol, ust = round(((x0 + x1 - en) / 2) / COZ) * COZ, round((y1 + UST) / COZ) * COZ
W, H = round(en / COZ), round(boy / COZ); TF = from_origin(sol, ust, COZ, COZ)
kutu = (sol, ust - H * COZ, sol + W * COZ, ust); json.dump({'epsg': EPSG, 'kutu': kutu, 'olcek': OLCEK, 'sayfa_mm': [420, 594]}, open(IS / 'pafta.json', 'w'))
kose = [cog(x, y) for x in np.linspace(kutu[0], kutu[2], 9) for y in np.linspace(kutu[1], kutu[3], 9)]
B4 = (min(k[0] for k in kose), min(k[1] for k in kose), max(k[0] for k in kose), max(k[1] for k in kose)); not_('pafta', W, H, [round(v, 3) for v in B4])

def yukseklik(z=12):
    n = 2 ** z; X = lambda lon: (lon + 180) / 360 * n; Y = lambda lat: (1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n
    a, b, c, d = int(X(B4[0])), int(Y(B4[3])), int(X(B4[2])), int(Y(B4[1])); m = np.zeros(((d - b + 1) * 256, (c - a + 1) * 256), 'float32')
    s = requests.Session(); s.headers['User-Agent'] = 'canli-harita/0.1'
    def al(t):
        f = IS / f'karo/{z}-{t[0]}-{t[1]}.png'
        for k in range(5):
            if f.exists(): break
            try: r = s.get(f'https://elevation-tiles-prod.s3.amazonaws.com/terrarium/{z}/{t[0]}/{t[1]}.png', timeout=40); r.raise_for_status(); f.parent.mkdir(exist_ok=True); f.write_bytes(r.content)
            except requests.RequestException:
                if k == 4: raise
                time.sleep(2 ** k)
        p = np.asarray(Image.open(f).convert('RGB')).astype('float32'); m[(t[1] - b) * 256:(t[1] - b + 1) * 256, (t[0] - a) * 256:(t[0] - a + 1) * 256] = p[..., 0] * 256 + p[..., 1] + p[..., 2] / 256 - 32768
    with ThreadPoolExecutor(6) as p: list(p.map(al, [(i, j) for i in range(a, c + 1) for j in range(b, d + 1)]))
    r = 6378137 * math.pi; adim = 2 * r / n / 256; out = np.zeros((H, W), 'float32')
    reproject(m, out, src_transform=Affine(adim, 0, a * 256 * adim - r, 0, -adim, r - b * 256 * adim), src_crs=3857, dst_transform=TF, dst_crs=EPSG, resampling=Resampling.cubic); return out
h = yukseklik(); not_('yükseklik', h.min(), h.max())

def ortu():
    """ESA WorldCover 2021 (10 m), gerekli parça doğrudan açık arşivden."""
    f = IS / 'ortu.npy'
    if f.exists(): return np.load(f)
    out = np.zeros((H, W), 'uint8')
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN='EMPTY_DIR', AWS_NO_SIGN_REQUEST='YES'), rasterio.open('/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N36E033_Map.tif') as d:
        w = rasterio.windows.from_bounds(*B4, d.transform).round_offsets().round_lengths(); a = d.read(1, window=w)
        reproject(a, out, src_transform=d.window_transform(w), src_crs=d.crs, dst_transform=TF, dst_crs=EPSG, resampling=Resampling.mode)
    np.save(f, out); return out
o = ortu(); not_('örtü', dict(zip(*[v.tolist() for v in np.unique(o, return_counts=True)])))

su = pq.read_table(OV / 'ov_su.parquet', columns=['geometry', 'class', 'subtype']).to_pydict(); genis = shp.box(B4[0] - .1, B4[1] - .1, B4[2] + .1, B4[3] + .1)
deniz_g = []
for g, c, s in zip(su['geometry'], su['class'], su['subtype']):
    if c == 'ocean':
        g = shp.from_wkb(g)
        if g.geom_type.endswith('Polygon') and g.intersects(genis): deniz_g.append(shp.transform(g.intersection(genis), utm, interleaved=False))
ust_ornek = 3; dz = rasterize([(g, 1) for g in deniz_g], out_shape=(H * ust_ornek, W * ust_ornek), transform=from_origin(sol, ust, COZ / ust_ornek, COZ / ust_ornek), dtype='uint8') if deniz_g else np.zeros((H * 3, W * 3), 'uint8')
deniz = dz.reshape(H, 3, W, 3).mean((1, 3)).astype('float32'); not_('deniz payı', deniz.mean())

# düz ovada bir metrelik basamakları yumuşat, dağı keskin bırak
egim = np.hypot(*np.gradient(ndi.gaussian_filter(h, 4), COZ)); k = np.clip((egim - .01) / .05, 0, 1); k = ndi.gaussian_filter(k, 6)
kara = np.where(deniz > .5, 0, np.maximum(h, 0)); ince = ndi.gaussian_filter(kara, .8); yumusak = ndi.gaussian_filter(kara, 9); z = ince * k + yumusak * (1 - k)

def golge(z, abart=1.55):
    """Gökyüzü ışığı: 32 yönde ufuk açısı, kuzeybatı daha parlak; üstüne yumuşak güneş."""
    q = z[:H // 2 * 2, :W // 2 * 2].reshape(H // 2, 2, W // 2, 2).mean((1, 3)) * abart; c = COZ * 2
    gy, gx = np.gradient(q, c); nz = 1 / np.sqrt(1 + gx * gx + gy * gy); nx, ny = -gx * nz, gy * nz        # x doğu, y kuzey
    gok = np.zeros_like(q); gunes = np.zeros_like(q); tw = 0; adim = np.unique(np.round(np.geomspace(1, 170, 20)).astype(int))
    for a in np.arange(32) * 360 / 32:
        r = math.radians(a); dx, dy = math.sin(r), -math.cos(r); uf = np.zeros_like(q)
        for d in adim:
            i, j = round(dy * d), round(dx * d); s = np.hypot(i, j) * c
            ya, yb = max(0, -i), min(q.shape[0], q.shape[0] - i); xa, xb = max(0, -j), min(q.shape[1], q.shape[1] - j)
            uf[ya:yb, xa:xb] = np.maximum(uf[ya:yb, xa:xb], (q[ya + i:yb + i, xa + j:xb + j] - q[ya:yb, xa:xb]) / s)
        th = np.arctan(uf); fark = abs((a - 315 + 180) % 360 - 180); w = .55 + .9 * math.cos(math.radians(fark / 2)) ** 2
        ort = (th + math.pi / 2) / 2; gor = np.cos(th) ** 2                                                  # görünen gökyüzü dilimi
        gok += w * gor * np.clip(nx * np.sin(r) * np.cos(ort) + ny * np.cos(r) * np.cos(ort) + nz * np.sin(ort), 0, None); tw += w
        if fark <= 23:
            for yuk in (32, 40, 48):
                e = math.radians(yuk); gunes += np.clip((e - th) / .06 + .5, 0, 1) * np.clip(nx * math.sin(r) * math.cos(e) + ny * math.cos(r) * math.cos(e) + nz * math.sin(e), 0, None) / math.sin(e)
    gok /= tw; gok /= np.percentile(gok[:, :][nz > .9995], 50) if (nz > .9995).any() else 1; gunes /= np.median(gunes[nz > .9995]) if (nz > .9995).any() else 1
    return ndi.zoom(np.stack([gok, gunes]), (1, H / q.shape[0], W / q.shape[1]), order=1)
gok, gunes = golge(z); not_('gölge', np.percentile(gok, [1, 50, 99]).round(2), np.percentile(gunes, [1, 50, 99]).round(2))

RENK = [(0, '#b9c98f'), (40, '#c3cf97'), (120, '#d3d6a2'), (300, '#e3dcae'), (600, '#e6d2a0'), (1000, '#ddbd8c'), (1500, '#cda984'), (2000, '#c3a593'), (2500, '#cbb8ab'), (3000, '#ded3c9'), (3600, '#fbf8f4')]
rgb = lambda s: np.array([int(s[i:i + 2], 16) for i in (1, 3, 5)], 'float32'); xs = [a for a, _ in RENK]; cs = np.stack([rgb(c) for _, c in RENK])
renk = np.stack([np.interp(z, xs, cs[:, i]) for i in range(3)], -1).astype('float32')
def kat(mask, hedef, guc, yay=1.0):
    global renk
    m = ndi.gaussian_filter(mask.astype('float32'), yay)[..., None] * guc; renk = renk * (1 - m) + rgb(hedef) * m
kat(o == 10, '#6f8f5a', .62); kat(o == 20, '#a3a86a', .30); kat((o == 60) & (z > 900), '#ece6da', .45); kat(o == 90, '#9fb58a', .5); kat(o == 50, '#c98d72', .78, .7)
json.dump({'ramp': RENK, 'orman': '#8da06d', 'yerlesim': '#c98d72'}, open(IS / 'renk.json', 'w'))

isik = np.clip(.42 * gok + .58 * np.clip(gunes, 0, 1.55), .16, 1.5); isik = np.where(isik > 1, 1 + (isik - 1) * .55, isik ** .92)
golge_r = rgb('#3b3a5c') / 255; t = np.clip(1 - isik, 0, 1)[..., None]                                       # gölge mora çalar, siyah değil
yer = renk * np.minimum(isik, 1)[..., None] * (1 - .30 * t) + 255 * golge_r * .30 * t * .9; yer += (255 - yer) * np.clip(isik - 1, 0, .5)[..., None] * .75

# deniz: kıyıdan açığa koyulaşan mavi (kaba derinlik modeli + kıyı uzaklığı)
uz = ndi.distance_transform_edt(deniz > .5) * COZ; derin = ndi.gaussian_filter(np.clip(-h, 0, None), 60); dd = np.clip(.5 * np.sqrt(uz / 24000) + .5 * np.clip(derin / 90, 0, 1), 0, 1)
ds = [(0, '#bfe0df'), (.12, '#9fd0d4'), (.35, '#6fb3c2'), (.65, '#4690a8'), (1, '#2c6f8c')]; den = np.stack([np.interp(dd, [a for a, _ in ds], [rgb(c)[i] for _, c in ds]) for i in range(3)], -1)
m = deniz[..., None]; son = yer * (1 - m) + den * m; not_('renk')
def yaz(ad, a): 
    a = np.clip(a, 0, 255).astype('uint8').transpose(2, 0, 1)
    with rasterio.open(IS / ad, 'w', driver='GTiff', width=W, height=H, count=3, dtype='uint8', crs=EPSG, transform=TF, compress='deflate', tiled=True, photometric='RGB') as d: d.write(a)
# ilçe dışı soluk; sınırda ince bir gölge ilçeyi öne çıkarır
ic = rasterize([(ilce, 1)], out_shape=(H, W), transform=TF, dtype='uint8').astype('float32'); ic1 = ndi.gaussian_filter(ic, .8)[..., None]
g = son.mean(-1, keepdims=True); soluk = (son * .38 + g * .62) * .56 + np.array([244, 238, 226]) * .44
hale = (ndi.gaussian_filter(np.roll(ic, (10, 8), (0, 1)), 16) * .34)[..., None] * (1 - m * .6); soluk = soluk * (1 - hale) + rgb('#4a4038') * hale
yaz('pafta.tif', son * ic1 + (1 - ic1) * (soluk * (1 - m) + (son * (1 - hale * .5)) * m))
with rasterio.open(IS / 'yukseklik.tif', 'w', driver='GTiff', width=W, height=H, count=1, dtype='float32', crs=EPSG, transform=TF, compress='deflate') as d: d.write(np.where(deniz > .5, 0, h)[None])
Image.fromarray(np.clip(son, 0, 255).astype('uint8')).resize((W // 4, H // 4), Image.LANCZOS).save(IS / 'zemin-kucuk.png'); not_('bitti')
