"""Tarsus filminin sahne verisi: her çekim için gerçek arazi, zemin rengi, bina izleri, yollar, su ve ağaçlar (.npz + .jpg).
Kullanım: python veri.py <overture klasörü> <çıktı klasörü> [çekim…]
Kaynaklar: AWS Terrain Tiles, EOxCloudless 2016 (CC BY 4.0), Overture/OpenStreetMap (ODbL), ESA WorldCover 2021 (CC BY 4.0)."""
import json, math, os, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import numpy as np, shapely as shp, pyarrow.parquet as pq
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
Image.MAX_IMAGE_PIXELS = None
KOK = Path(__file__).resolve().parents[2]; CACHE = KOK / 'tools/bake/cache'; OV, CIK = Path(sys.argv[1]), Path(sys.argv[2])
# ad: merkez boylam, enlem, yakın yarıçap (m)
CEKIM = {'merkez': (34.8955, 36.9225, 2048), 'eshab': (34.7920, 36.9535, 2048), 'saglikli': (34.9060, 37.0300, 2560), 'gulek': (34.7885, 37.2775, 2560)}
GEN = {'motorway': 22, 'trunk': 16, 'primary': 13, 'secondary': 10, 'tertiary': 8, 'residential': 6, 'living_street': 5, 'unclassified': 6, 'service': 4, 'track': 3, 'pedestrian': 5, 'footway': 2, 'path': 1.6}
TOPRAK = ('track', 'path', 'footway')

def piksel(lon, lat, z):
    n = 256 * 2 ** z; r = np.radians(lat); return (np.asarray(lon) + 180) / 360 * n, (1 - np.log(np.tan(r) + 1 / np.cos(r)) / math.pi) / 2 * n
def ornek(tur, lon, lat, z, derece=1):
    """Karolardan değer okur; o yakınlıkta karo yoksa bir kaba düzeye iner."""
    px, py = piksel(lon, lat, z); tx, ty = (px // 256).astype(int), (py // 256).astype(int); x0, y0, x1, y1 = tx.min() - 1, ty.min() - 1, tx.max() + 1, ty.max() + 1
    k = 1 if tur == 'h' else 3; m = np.zeros(((y1 - y0 + 1) * 256, (x1 - x0 + 1) * 256, k), 'float32'); var = np.zeros((y1 - y0 + 1, x1 - x0 + 1), bool)
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            f = CACHE / f"{tur}/{z}/{x}/{y}.{'png' if tur == 'h' else 'jpg'}"
            if not f.exists(): continue
            a = np.asarray(Image.open(f).convert('RGB'), 'float32'); var[y - y0, x - x0] = True
            if tur == 'h': a = (a[..., :1] * 256 + a[..., 1:2] + a[..., 2:] / 256) - 32768
            m[(y - y0) * 256:(y - y0 + 1) * 256, (x - x0) * 256:(x - x0 + 1) * 256] = a
    ok = var[ty - y0, tx - x0]; c = np.stack([py - y0 * 256 - .5, px - x0 * 256 - .5]); r = np.stack([ndi.map_coordinates(m[..., i], c, order=derece, mode='nearest') for i in range(k)], -1)
    if not ok.all() and z > 8: alt = ornek(tur, lon, lat, z - 1, derece); w = ndi.uniform_filter(ndi.binary_erosion(ok, iterations=4, border_value=1).astype('float32'), 7)[..., None]; r = r * w + alt * (1 - w)
    return r

def cekim(ad):
    t0 = time.time(); lon0, lat0, R = CEKIM[ad]; mx, my = 111320 * math.cos(math.radians(lat0)), 110574 + 1.0 * 0; D = CIK / ad; D.mkdir(parents=True, exist_ok=True)
    yer = lambda g: shp.transform(g, lambda c: np.stack([(c[:, 0] - lon0) * mx, (c[:, 1] - lat0) * my], -1))
    def izgara(r, n): a = np.linspace(-r, r, n); x, y = np.meshgrid(a, a[::-1]); return x, y, lon0 + x / mx, lat0 + y / my
    # Arazi: yakın 4-5 m, uzak 30 km
    _, _, lo, la = izgara(R, 1025); hy = ndi.gaussian_filter(ornek('h', lo, la, 12, 3)[..., 0], 2.2); _, _, lo, la = izgara(30000, 1201); hu = np.maximum(ndi.gaussian_filter(ornek('h', lo, la, 12)[..., 0], .6), 0)
    # Zemin rengi
    n = 8192; s = 2 * R / n; _, _, lo, la = izgara(R, 2048); z = np.clip(ornek('img', lo, la, 14, 1), 0, 255); _, _, lo, la = izgara(30000, 4096); u = np.clip(ornek('img', lo, la, 13, 1), 0, 255); Image.fromarray(u.astype('uint8')).save(D / 'uzak.jpg', quality=92)
    # Örtü (10 m)
    import rasterio; os.environ.setdefault('GDAL_DISABLE_READDIR_ON_OPEN', 'EMPTY_DIR'); e, b = int(lon0 // 3 * 3), int(lat0 // 3 * 3)
    with rasterio.open(f'/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N{b:02d}E{e:03d}_Map.tif') as src:
        w = rasterio.windows.from_bounds(lon0 - R / mx, lat0 - R / my, lon0 + R / mx, lat0 + R / my, src.transform); wc = src.read(1, window=w, out_shape=(round(2 * R / 10),) * 2, resampling=rasterio.enums.Resampling.nearest)
    kutu = shp.box(-R, -R, R, R); al = lambda f, kol: [r for r in pq.read_table(OV / f, columns=kol).to_pylist()]
    sec = lambda f, kol: [(r, g) for r in al(f, kol) for g in [shp.from_wkb(r['geometry'])] if g.bounds[0] < lon0 + R / mx and g.bounds[2] > lon0 - R / mx and g.bounds[1] < lat0 + R / my and g.bounds[3] > lat0 - R / my]
    with ThreadPoolExecutor(3) as p: bina, yol, su = p.map(lambda a: sec(*a), [('ov_bina.parquet', ['geometry', 'height', 'num_floors', 'class', 'names']), ('ov_yol.parquet', ['geometry', 'class', 'names']), ('ov_su.parquet', ['geometry', 'class', 'subtype'])])
    P = lambda c: [((x + R) / s, (R - y) / s) for x, y in np.asarray(c)[:, :2]]
    # Yol ve su maskeleri (piksel ~0,5 m)
    yolm, toprakm, serit, kaldirim, sum_ = [Image.new('L', (n, n)) for _ in range(5)]; dy, dt, ds, dk, dw = map(ImageDraw.Draw, (yolm, toprakm, serit, kaldirim, sum_))
    for r, g in yol:
        g = yer(g); w = GEN.get(r['class'], 4)
        for l in (g.geoms if g.geom_type.startswith('Multi') else [g]):
            if l.geom_type != 'LineString': continue
            c = P(l.coords); tp = r['class'] in TOPRAK or (r['class'] in ('unclassified', 'unknown') and ad != 'merkez')
            if not tp and ad == 'merkez': dk.line(c, fill=255, width=max(1, round((w + 3.4) / s)), joint='curve')
            (dt if tp else dy).line(c, fill=255, width=max(1, round(w / s)), joint='curve')
            if w >= 8 and not tp:
                q = np.arange(0, l.length, 9.)
                for a in q: ds.line(P([l.interpolate(a).coords[0], l.interpolate(a + 3.5).coords[0]]), fill=255, width=1)
    for r, g in su:
        g = yer(shp.make_valid(g)); wd = {'river': 22, 'canal': 9, 'stream': 3, 'drain': 3, 'ditch': 2}.get(r['class'], 0)
        for k in (g.geoms if hasattr(g, 'geoms') else [g]):
            if k.geom_type == 'Polygon': dw.polygon(P(k.exterior.coords), fill=255); [dw.polygon(P(i.coords), fill=0) for i in k.interiors]
            elif k.geom_type == 'LineString' and wd: dw.line(P(k.coords), fill=255, width=round(wd / s), joint='curve')
    yum = lambda im, k=.7: ndi.gaussian_filter(np.asarray(im, 'float32') / 255, k)[..., None]
    rs = np.random.default_rng(7); gur = lambda k: np.asarray(Image.fromarray(rs.normal(0, 1, (k, k)).astype('float32')).resize((n, n), Image.Resampling.BICUBIC))[..., None]
    zem = np.stack([np.asarray(Image.fromarray(z[..., i].astype('float32')).resize((n, n), Image.Resampling.BICUBIC)) for i in range(3)], -1)
    zem *= 1 + .07 * gur(256) + .08 * gur(1024) + .10 * gur(4096)
    def karis(m, renk): nonlocal zem; zem = zem * (1 - m) + np.float32(renk) * (1 + .05 * g2) * m
    g2 = gur(2048); karis(yum(toprakm, 1.3) * .8, (158, 139, 112))
    karis(yum(kaldirim), (150, 146, 138)); karis(yum(yolm), (82, 82, 84)); karis(yum(serit, .5) * .85, (214, 212, 204))
    Image.fromarray(np.clip(zem, 0, 255).astype('uint8')).save(D / 'yakin.jpg', quality=92); Image.fromarray((yum(sum_)[..., 0] * 255).astype('uint8')).resize((n // 2, n // 2)).save(D / 'su.png')
    # Binalar: dış halka, saat yönünün tersi
    hal, adet, yuk, tur, adlar = [], [], [], [], []
    for r, g in bina:
        for k in (g.geoms if hasattr(g, 'geoms') else [g]):
            if k.geom_type != 'Polygon': continue
            k = shp.orient_polygons(yer(k).simplify(.35)); c = k.centroid
            if k.area < 9 or not kutu.contains(c): continue
            kl = r['class']; A = k.area; dikd = k.minimum_rotated_rectangle; do = A / max(1, dikd.area)
            kat = r['num_floors'] or (1 if kl in ('greenhouse', 'roof', 'industrial') or A < 60 else None)
            if kat is None:   # kat verisi yok: taban alanına ve çevre yoğunluğuna göre temsilî
                rn = np.random.default_rng(abs(hash((round(c.x), round(c.y)))) % 2 ** 32); m = math.hypot(c.x, c.y + 700) if ad == 'merkez' else 1e9
                kat = (rn.choice([4, 5, 6, 7, 9], p=[.2, .3, .25, .15, .1]) if A > 220 else rn.choice([2, 3, 4, 5], p=[.35, .35, .2, .1])) if ad == 'merkez' and m > 450 and A < 1500 else rn.choice([1, 2, 3], p=[.4, .42, .18])
            co = np.asarray(k.exterior.coords)[:-1, :2]; hal.append(co); adet.append(len(co)); yuk.append(r['height'] or (kat * 3.0 + .6 if kl != 'industrial' else 8))
            tur.append({'mosque': 1, 'greenhouse': 2, 'industrial': 3, 'storage_tank': 4, 'church': 5}.get(kl, 6 if len(co) == 4 and do > .93 and A < 260 and kat <= 3 else 0)); adlar.append((r['names'] or {}).get('primary') or '')
    hal = np.concatenate(hal) if hal else np.zeros((0, 2)); adet = np.array(adet, int)
    # Ağaçlar: örtü verisinde ağaç olan 10 m'lik hücreler; bina, yol ve su üstüne düşmez
    dolu = Image.new('L', (n // 2, n // 2)); dd = ImageDraw.Draw(dolu); i = 0
    for a in adet: dd.polygon([((x + R) / s / 2, (R - y) / s / 2) for x, y in hal[i:i + a]], fill=255, outline=255); i += a
    engel = np.asarray(dolu) | np.asarray(yolm.resize(dolu.size)) | np.asarray(sum_.resize(dolu.size)) | np.asarray(toprakm.resize(dolu.size))
    def sac(maske, sik):
        yy, xx = np.nonzero(maske); k = rs.random(len(yy)) < sik; x = -R + (xx[k] + rs.random(k.sum())) * 10; y = R - (yy[k] + rs.random(k.sum())) * 10
        q = engel[np.clip(((R - y) / s / 2).astype(int), 0, n // 2 - 1), np.clip(((x + R) / s / 2).astype(int), 0, n // 2 - 1)] == 0; return np.stack([x[q], y[q]], -1)
    agac = np.concatenate([sac(wc == 10, 1)] * 1 + [sac(wc == 10, .7), sac(wc == 20, .5), sac(wc == 50, .10), sac(wc == 30, .06), sac(wc == 40, .015)])
    np.savez_compressed(D / 'sahne.npz', R=R, hy=hy.astype('float32'), hu=hu.astype('float32'), hal=hal.astype('float32'), adet=adet, yuk=np.float32(yuk), tur=np.int8(tur), agac=agac.astype('float32'), wc=wc)
    json.dump({'lon': lon0, 'lat': lat0, 'mx': mx, 'my': my, 'R': R, 'adlar': {str(i): a for i, a in enumerate(adlar) if a}}, open(D / 'bilgi.json', 'w'), ensure_ascii=False)
    print(ad, 'bina', len(adet), 'yol', len(yol), 'su', len(su), 'ağaç', len(agac), 'yükseklik', int(hy.min()), int(hy.max()), 'örtü', dict(zip(*[v.tolist() for v in np.unique(wc, return_counts=True)])), f'{time.time() - t0:.0f}s', flush=True)
if __name__ == '__main__':
    for a in sys.argv[3:] or CEKIM: cekim(a)
