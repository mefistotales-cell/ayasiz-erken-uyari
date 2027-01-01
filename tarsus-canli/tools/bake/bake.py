# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy","pillow","scipy","shapely>=2.1","requests","rasterio","pyproj","pyarrow"]
# ///
"""Tarsus haritasının arazi, görüntü, maske ve örtü dosyalarını üretir (public/geo).
España viva'nın tools/bake/bake.py dosyasından uyarlandı (MIT, ManuFrauca).
Kullanım: python bake.py <overture klasörü> <ilçe geojson> adım [adım…]   adımlar: h img maske baz gece ortu dizin"""
import io, json, math, os, sys, time, threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, requests, shapely as shp
from PIL import Image
from pyproj import Transformer
from rasterio.features import rasterize
from rasterio.transform import from_bounds, Affine
from scipy import ndimage as ndi

KOK = Path(__file__).resolve().parents[2]; OUT = KOK / 'public/geo'; CACHE = Path(__file__).parent / 'cache'
DUNYA = (33.7, 35.95, 36.15, 37.85)          # shared/contract.ts WORLD_BBOX ile aynı olmalı
ileri = Transformer.from_crs(4326, 3857, always_xy=True).transform
geri = Transformer.from_crs(3857, 4326, always_xy=True).transform
L, B, R, T = (*ileri(*DUNYA[:2]), *ileri(*DUNYA[2:])); YARI = ileri(180, 0)[0]
OV, ILCE = Path(sys.argv[1]), Path(sys.argv[2])
URL = {
    'img': 'https://tiles.maps.eox.at/wmts/1.0.0/s2cloudless_3857/default/g/{z}/{y}/{x}.jpg',
    'h': 'https://elevation-tiles-prod.s3.amazonaws.com/terrarium/{z}/{x}/{y}.png',
    'gece': 'https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/VIIRS_Black_Marble/default/2016-01-01/GoogleMapsCompatible_Level8/{z}/{y}/{x}.png',
}
yerel = threading.local()

def grid(w=4096):
    h = round(w * (T - B) / (R - L)); return (h, w), from_bounds(L, B, R, T, w, h)
def karolar(kutu, z):
    x, y = ileri(*kutu[:2]); r, t = ileri(*kutu[2:]); s = 2 ** (z - 1)
    return [(z, i, j) for i in range(math.floor(s + x * s / YARI), math.ceil(s + r * s / YARI)) for j in range(math.floor(s - t * s / YARI), math.ceil(s - y * s / YARI))]
merc = lambda g: shp.transform(g, ileri, interleaved=False)
ilce = merc(shp.make_valid(shp.from_geojson(json.dumps(json.load(open(ILCE))[0]['geojson']))))

def ilce_karo(z, km):
    """İlçeye `km` kadar yakın karolar."""
    s = 2 * YARI / 2 ** z; g = ilce.simplify(50); shp.prepare(g); pay = km * 1000 / math.cos(math.radians(37))
    return [(z, x, y) for _, x, y in karolar(DUNYA, z) if shp.dwithin(g, shp.box(x * s - YARI, YARI - (y + 1) * s, (x + 1) * s - YARI, YARI - y * s), pay)]
KAPSAM = {'h': lambda z: karolar(DUNYA, z) if z < 11 else ilce_karo(z, 14 if z == 11 else 4),
          'img': lambda z: karolar(DUNYA, z) if z < 12 else ilce_karo(z, {12: 10, 13: 3}.get(z, 0))}

def al(yol, url):
    f = CACHE / yol
    if not f.exists():
        if not hasattr(yerel, 's'): yerel.s = requests.Session(); yerel.s.headers['User-Agent'] = 'tarsus-canli/0.1 (static map)'
        for k in range(5):
            try:
                r = yerel.s.get(url, timeout=(8, 40)); r.raise_for_status(); Image.open(io.BytesIO(r.content)).verify()
                f.parent.mkdir(parents=True, exist_ok=True); t = f.with_suffix('.tmp%d' % threading.get_ident()); t.write_bytes(r.content); t.replace(f); break
            except (OSError, ValueError):
                if k == 4: raise
                time.sleep(2 ** k)
    return f
def ham(tur, t): z, x, y = t; u = URL[tur].format(z=z, x=x, y=y); return al(f'{tur}/{z}/{x}/{y}.' + u.rsplit('.', 1)[1], u)
def paralel(fn, isler, n=10):
    with ThreadPoolExecutor(n) as p: list(p.map(fn, isler))
def mozaik(tur, anahtar):
    z = anahtar[0][0]; x0, y0 = min(k[1] for k in anahtar), min(k[2] for k in anahtar); x1, y1 = max(k[1] for k in anahtar), max(k[2] for k in anahtar)
    m = Image.new('RGB', ((x1 - x0 + 1) * 256, (y1 - y0 + 1) * 256))
    for t in anahtar: m.paste(Image.open(ham(tur, t)).convert('RGB'), ((t[1] - x0) * 256, (t[2] - y0) * 256))
    s = 2 * YARI / 2 ** z; return m, (x0 * s - YARI, YARI - y0 * s, s / 256), (x0, y0)
def kirp(ref): x, y, s = ref; return (L - x) / s, (y - T) / s, (R - x) / s, (y - B) / s
def coz(im): r, g, b = np.asarray(im.convert('RGB')).astype('float32').transpose(2, 0, 1); return r * 256 + g + b / 256 - 32768
def kodla(h): a = np.rint(h).astype('int32') + 32768; return Image.fromarray(np.stack([a >> 8, a & 255, np.zeros_like(a)], -1).astype('uint8'))
def ciz(g, shape, tf): return rasterize([(g, 255)], out_shape=shape, transform=tf, dtype='uint8') if not shp.is_empty(g) else np.zeros(shape, 'uint8')

_su = None
def sular():
    """Overture/OpenStreetMap: deniz çokgenleri ve 0,15 km²'den büyük göller (EPSG:3857)."""
    global _su
    if _su is None:
        import pyarrow.parquet as P
        t = P.read_table(OV / 'ov_su.parquet').to_pylist(); kutu = shp.box(L - 2e4, B - 2e4, R + 2e4, T + 2e4); d, g = [], []
        for r in t:
            k = shp.from_wkb(r['geometry'])
            if 'Polygon' not in k.geom_type: continue
            m = shp.make_valid(merc(k)).intersection(kutu)
            if r['subtype'] == 'ocean': d.append(m)
            elif r['subtype'] in ('lake', 'reservoir', 'water', 'pond', 'human_made') and m.area > 1.5e5 / .64: g.append(m)
        _su = shp.union_all(d), shp.union_all(g); print('deniz', len(d), 'göl', len(g), flush=True)
    return _su

def renk(im):
    a = np.asarray(im, dtype='float32') / 255; r, g, b = a.transpose(2, 0, 1); l = .25 * r + .65 * g + .1 * b; sicak = np.maximum(r - g, 0)
    h = np.stack((r - .2 * sicak, g + .09 * sicak, b + .12 * sicak), -1); h = (h * .9 + l[:, :, None] * .1) ** .81; h *= np.float32([.975, 1.01, 1.035])
    deniz = np.clip((b - r - .018) * 18, 0, 1) * np.clip((b - g + .015) * 22, 0, 1) * np.clip((.38 - l) * 6, 0, 1)
    c = h * 255 + (np.float32([19, 42, 59]) - h * 255) * deniz[:, :, None]; return Image.fromarray(np.clip(c + .5, 0, 255).astype('uint8'))
def yaz(tur, t, im):
    z, x, y = t; f = OUT / f'{tur}/{z}/{x}/{y}.webp'; f.parent.mkdir(parents=True, exist_ok=True)
    im.save(f, **({'lossless': True, 'exact': True, 'method': 4} if tur == 'h' else {'quality': 78, 'method': 5}))

def img():
    for z in range(8, 15):
        k = KAPSAM['img'](z); paralel(lambda t: ham('img', t), k, 12); paralel(lambda t: yaz('img', t, renk(Image.open(ham('img', t)).convert('RGB'))), k, 4); print('img', z, len(k), flush=True)
def yuzey(anahtar):
    m, ref, kose = mozaik('h', anahtar); h = coz(m); x, y, s = ref; kuru = ciz(sular()[0], h.shape, Affine(s, 0, x, 0, -s, y)) == 0
    h = np.where(kuru, np.maximum(h, 1), 0); kotu = h > ndi.minimum_filter(h, 3) + 1500
    if kotu.any(): h[kotu] = ndi.median_filter(h, 3)[kotu]
    return h, ref, kose
def h():
    for z in range(8, 13):
        k = KAPSAM['h'](z); paralel(lambda t: ham('h', t), k, 12); hh, _, (x0, y0) = yuzey(k)
        paralel(lambda t: yaz('h', t, kodla(hh[(t[2] - y0) * 256:(t[2] - y0 + 1) * 256, (t[1] - x0) * 256:(t[1] - x0 + 1) * 256])), k, 4); print('h', z, len(k), int(hh.max()), flush=True)
def baz():
    k = karolar(DUNYA, 10); paralel(lambda t: ham('h', t), k, 12); hh, ref, _ = yuzey(k); sh, tf = grid(1024)
    a = np.array(Image.fromarray(hh.astype('float32')).resize(sh[::-1], Image.Resampling.BOX, box=kirp(ref)))
    kodla(np.where(ciz(sular()[0], sh, tf), 0, np.maximum(a, 1))).save(OUT / 'base-h.webp', lossless=True, quality=100, method=6, exact=True); print('baz', sh)
def maske():
    deniz, gol = sular(); (hh, w), tf = grid(4096); S = 2
    ince = np.maximum(ciz(deniz, *grid(w * S)), ciz(gol, *grid(w * S))); kara = Image.fromarray(255 - ince).resize((w, hh), Image.Resampling.BOX)
    ic = ciz(ilce, (hh, w), tf) > 0; km = tf.a * .001 * math.cos(math.radians(37))
    d = np.clip(1 - (ndi.distance_transform_edt(~ic).astype('float32') - .5) * km / .7, 0, 1); G = np.rint(255 * d * d * (3 - 2 * d)).astype('uint8')
    # B kanalı: 255 kıyı, 0 = 4000 m derinlik (karo verisi ETOPO1). Göl derinliği bilinmiyor: kıyıdan uzaklığa göre yumuşak bir ton.
    k = karolar(DUNYA, 9); paralel(lambda t: ham('h', t), k, 12); m, ref, _ = mozaik('h', k); ham_h = coz(m)
    der = np.array(Image.fromarray(ndi.gaussian_filter(ham_h, 1.2)).resize((w, hh), Image.Resampling.BILINEAR, box=kirp(ref)))
    ds = ciz(deniz, (hh, w), tf) > 0; uz = ndi.distance_transform_edt(ds) * km
    der = np.clip(np.maximum(-der, uz * 4), 0, 4000); der[~ds] = 0
    gd = ndi.distance_transform_edt(ciz(gol, (hh, w), tf) > 0) * km; der = np.maximum(der, np.minimum(gd * 60, 35))
    bl = (255 * (1 - np.sqrt(der / 4000))).astype('uint8')
    im = Image.merge('RGB', (kara, Image.fromarray(G), Image.fromarray(bl))); im.resize((2048, round(2048 * hh / w)), Image.Resampling.BOX).save(OUT / 'mask.webp', lossless=True, quality=100, method=6, exact=True); print('maske', im.size, 'derinlik', int(der.max()))
def gece():
    k = karolar(DUNYA, 8); m, ref, _ = mozaik('gece', k); a = np.asarray(m).astype('float32') / 255
    i = np.clip((a[..., 0] * .55 + a[..., 1] * .45) - a[..., 2] * .55 - .03, 0, 1) * 1.9; (hh, w), _ = grid(1024)
    Image.fromarray((np.clip(i, 0, 1) * 255).astype('uint8')).resize((w, hh), Image.Resampling.BICUBIC, box=kirp(ref)).convert('RGB').save(OUT / 'night.webp', quality=88, method=6); print('gece', float(i.max()))
def ortu():
    """ESA WorldCover 2021 + yükseklik → 10 sınıf (shared/contract.ts BIOMES)."""
    import rasterio; from rasterio.warp import reproject, Resampling
    (hh, w), tf = grid(2048); wc = np.zeros((hh, w), 'uint8')
    def oku(ad):
        os.environ.setdefault('GDAL_DISABLE_READDIR_ON_OPEN', 'EMPTY_DIR'); d = np.zeros((hh, w), 'uint8')
        with rasterio.open(f'/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{ad}_Map.tif', OVERVIEW_LEVEL=2) as s:
            b = s.bounds; wn = rasterio.windows.from_bounds(max(b.left, DUNYA[0]), max(b.bottom, DUNYA[1]), min(b.right, DUNYA[2]), min(b.top, DUNYA[3]), s.transform).round_offsets().round_lengths(); v = s.read(1, window=wn)
            reproject(v, d, src_transform=s.window_transform(wn), src_crs=s.crs, dst_transform=tf, dst_crs='EPSG:3857', resampling=Resampling.mode)
        return d
    with ThreadPoolExecutor(4) as p:
        for d in p.map(oku, ['N36E033', 'N36E036', 'N33E033', 'N33E036']): wc = np.where(d > 0, d, wc)
    y = coz(Image.open(OUT / 'base-h.webp')).astype('float32'); y = np.array(Image.fromarray(y).resize((w, hh), Image.Resampling.BILINEAR)); o = np.zeros((hh, w), 'uint8')
    sec = lambda k, kod: o.__setitem__(k, kod)
    sec((wc == 10) & (y < 120), 6); sec((wc == 10) & (y >= 120) & (y < 1100), 1); sec((wc == 10) & (y >= 1100), 4)
    sec(wc == 20, 3); sec((wc == 30) & (y < 1700), 7); sec((wc == 30) & (y >= 1700), 2); sec(wc == 40, 5); sec(wc == 50, 13)
    sec((wc == 60) & (y < 1700), 9); sec((wc == 60) & (y >= 1700), 2); sec(wc == 70, 2); sec((wc == 90) | (wc == 95), 8); sec(wc == 100, 2)
    Image.merge('RGB', [Image.fromarray(o)] * 3).save(OUT / 'ortu.webp', lossless=True, quality=100, method=6, exact=True)
    ic = ciz(ilce, (hh, w), tf) > 0; n = np.bincount(o[ic], minlength=14); json.dump({str(k): round(float(v) / ic.sum() * 100, 2) for k, v in enumerate(n) if v}, open(OUT / 'ortu-payi.json', 'w')); print('örtü %', open(OUT / 'ortu-payi.json').read())
def dizin():
    d = {k: {z.name: [f'{x.name}/{f.stem}' for x in sorted(z.iterdir()) for f in sorted(x.glob('*.webp'))] for z in sorted((OUT / k).iterdir(), key=lambda p: int(p.name))} for k in ('img', 'h')}
    json.dump(d, open(OUT / 'tiles.json', 'w'), separators=(',', ':')); print({k: {z: len(v) for z, v in e.items()} for k, e in d.items()})
if __name__ == '__main__':
    CACHE.mkdir(exist_ok=True); OUT.mkdir(parents=True, exist_ok=True)
    for a in sys.argv[3:]: t = time.time(); globals()[a](); print(a, f'{time.time() - t:.0f}s', flush=True)
