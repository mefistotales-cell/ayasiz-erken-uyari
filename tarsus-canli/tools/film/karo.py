"""Filmin yakın zemin karoları (public/film, git dışı): z15-16, şehirde z17.
Renk EOxCloudless 10 m görüntüsüdür; kenarlar keskinleştirilir, üstüne gerçek yol, su ve bina gölgesi çizilir, ağaç ve çalı dokusu WorldCover sınıfına göre eklenir.
Doku temsilîdir: 10 metreden küçük ayrıntı ölçüm değildir.   Kullanım: python karo.py <overture klasörü> [yalnız: z14x z14y]"""
import json, math, os, sys, time
from multiprocessing import Pool
from pathlib import Path
import cv2, numpy as np, pyarrow.parquet as pq, shapely as shp
from PIL import Image
cv2.setNumThreads(1); KOK = Path(__file__).resolve().parents[2]; G, F, OV = KOK / 'public/geo/img/14', KOK / 'public/film', Path(sys.argv[1]); N14 = 256 * 2 ** 14; PAY = 24
def px(lon, lat): r = np.radians(lat); return (np.asarray(lon) + 180) / 360 * N14, (1 - np.log(np.tan(r) + 1 / np.cos(r)) / math.pi) / 2 * N14
MPP = 156543.034 * math.cos(math.radians(37)) / 2 ** 14
GEN = {'motorway': 22, 'trunk': 16, 'primary': 13, 'secondary': 9, 'tertiary': 7.5, 'residential': 5.5, 'living_street': 5, 'unclassified': 5, 'service': 4, 'track': 3.2, 'pedestrian': 5, 'path': 1.6, 'footway': 1.5}
RENK = {'track': (176, 158, 128), 'path': (172, 155, 128), 'unknown': (164, 150, 126), 'unclassified': (140, 134, 124), 'residential': (128, 125, 120), 'service': (138, 134, 128)}
SEHIR = (34.845, 36.885, 34.935, 36.948)
def geo(f, kol): t = pq.read_table(OV / f, columns=['geometry'] + kol); g = shp.from_wkb(t['geometry'].to_pylist()); return shp.transform(g, lambda c: np.stack(px(c[:, 0], c[:, 1]), -1)), t
def ortu():
    f = OV / 'wc.npz'
    if not f.exists():
        import rasterio; os.environ['GDAL_DISABLE_READDIR_ON_OPEN'] = 'EMPTY_DIR'; b = (34.48, 36.70, 35.22, 37.47)
        with rasterio.open('/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_N36E033_Map.tif') as s: np.savez_compressed(f, a=s.read(1, window=rasterio.windows.from_bounds(*b, s.transform)), b=b)
    z = np.load(f); return z['a'], z['b']
def gunes(lon, lat, saat):
    """1 Ocak 2027, `saat` UTC: güneşin yönü (doğu, kuzey) ve yüksekliğinin tanjantı."""
    n = 9861.5 + saat / 24 + 0; L = math.radians((280.46 + .9856474 * n) % 360); g = math.radians((357.528 + .9856003 * n) % 360); la = L + math.radians(1.915) * math.sin(g) + math.radians(.02) * math.sin(2 * g); ep = math.radians(23.435)
    ra = math.atan2(math.cos(ep) * math.sin(la), math.cos(la)); de = math.asin(math.sin(ep) * math.sin(la)); ha = math.radians((280.46062 + 360.98564737 * n + lon) % 360) - ra; f = math.radians(lat)
    u = math.sin(f) * math.sin(de) + math.cos(f) * math.cos(de) * math.cos(ha); e = -math.cos(de) * math.sin(ha); k = math.cos(f) * math.sin(de) - math.sin(f) * math.cos(de) * math.cos(ha); y = math.hypot(e, k); return e / y, k / y, max(u, .06) / y
def hazirla():
    global ZX, ZT, BY, YOL, YC, SU, SC, BINA, TY, TS, TB, WC, WB, GUR
    YOL, t = geo('ov_yol.parquet', ['class']); YC = t['class'].to_pylist(); SU, t = geo('ov_su.parquet', ['class']); SC = t['class'].to_pylist(); BINA, t = geo('ov_bina.parquet', ['height'])
    # Yükseklik: veride varsa o, yoksa haritadaki temsilî kural (src/world/yapilar.ts)
    d = shp.minimum_rotated_rectangle(BINA); al = shp.area(d) * MPP ** 2; BY = np.array([h or 0 for h in t['height'].to_pylist()]); BY = np.where(BY > 0, BY, 3.4 + np.minimum(9, np.sqrt(al) * .3))
    z = json.load(open(OV / 'film/zaman.json')); ad = {q['ad']: q for q in json.load(open(KOK / 'public/data/tur.json'))}; ZX = np.stack(px([ad[a]['lon'] for _, a in z['durak']], [ad[a]['lat'] for _, a in z['durak']]), -1); ZT = np.array([f / z['toplam'] * 7.6 + 5 + 50 / 60 for f, _ in z['durak']])
    TY, TS, TB = shp.STRtree(YOL), shp.STRtree(SU), shp.STRtree(BINA); WC, WB = ortu(); r = np.random.default_rng(3)
    def gur(s): a = cv2.GaussianBlur(np.tile(r.normal(0, 1, (1024, 1024)).astype('float32'), (3, 3)), (0, 0), s)[1024:2048, 1024:2048]; return (a - a.mean()) / a.std()
    GUR = {'ince': gur(.6), 'tac': gur(1.5), 'obek': gur(5), 'genis': gur(22)}
def karo(a):
    tx, ty, K = a; n = (256 + 2 * PAY) * K; im = np.zeros((256 + 2 * PAY,) * 2 + (3,), 'float32')
    for j in (-1, 0, 1):
        for i in (-1, 0, 1):
            f = G / f'{tx + i}/{ty + j}.webp'; f = f if f.exists() else G / f'{tx}/{ty}.webp'; b = np.asarray(Image.open(f).convert('RGB'), 'float32'); x, y = PAY + i * 256, PAY + j * 256
            sx, sy, ex, ey = max(0, x), max(0, y), min(256 + 2 * PAY, x + 256), min(256 + 2 * PAY, y + 256); im[sy:ey, sx:ex] = b[sy - y:ey - y, sx - x:ex - x]
    u = cv2.resize(cv2.GaussianBlur(im, (0, 0), .55), (n, n), interpolation=cv2.INTER_CUBIC)
    for _ in range(int(2.1 * K)):   # şok süzgeci: geçişi kenara toplar, tarla sınırı belirir
        l = cv2.GaussianBlur(u @ np.float32([.3, .59, .11]), (0, 0), .9 * K); m = (cv2.Laplacian(l, cv2.CV_32F, ksize=5) < 0)[..., None]; k = cv2.getStructuringElement(cv2.MORPH_CROSS, (3, 3)); u += (np.where(m, cv2.dilate(u, k), cv2.erode(u, k)) - u) * .55
    u = cv2.GaussianBlur(u, (0, 0), .22 * K); x0, y0 = tx * 256 - PAY, ty * 256 - PAY; ox, oy = x0 * K % 1024, y0 * K % 1024; yx = np.arange(n); gr = {k: v[np.ix_((yx + oy) % 1024, (yx + ox) % 1024)][..., None] for k, v in GUR.items()}
    # Örtü sınıfı; kenarları gürültüyle hafifçe dalgalandırılır ki 10 m'lik basamak görünmesin
    X = x0 + (np.arange(n) + .5) / K; Y = y0 + (np.arange(n) + .5) / K; lon = X / N14 * 360 - 180; lat = np.degrees(np.arctan(np.sinh(math.pi * (1 - 2 * Y / N14)))); w, s, e, t = WB; H, W = WC.shape
    c = np.clip(((lon - w) / (e - w) * W)[None] + gr['tac'][..., 0] * .35, 0, W - 1).astype(int); r = np.clip(((t - lat) / (t - s) * H)[:, None] + gr['obek'][..., 0] * .35, 0, H - 1).astype(int); wc = WC[r, c]
    mas = lambda *k: cv2.GaussianBlur(np.isin(wc, k).astype('float32'), (0, 0), .35 * K)[..., None]
    tac = np.tanh(gr['tac'] * 1.1); u *= 1 + mas(10) * (.26 * tac - .10 + .06 * gr['obek']); cali = np.clip(gr['tac'] - .75, 0, 2); u *= 1 - mas(20, 30) * np.clip(cali * .30, 0, .45); u *= 1 + mas(20, 30, 60) * .07 * gr['ince'] + .035 * gr['obek'] * mas(20, 30, 60)
    u *= 1 + mas(40) * (.03 * gr['ince'] + .035 * gr['genis']) + mas(50) * .05 * gr['ince']
    kutu = shp.box(x0, y0, x0 + n / K, y0 + n / K); P = lambda q: np.round((np.asarray(q.coords)[:, :2] - (x0, y0)) * K * 16).astype('int32').reshape(-1, 1, 2); parca = lambda q: q.geoms if hasattr(q, 'geoms') else [q]
    def bas(m, renk, g=1.): nonlocal u; m = (m.astype('float32') / 255 * g)[..., None]; u = u * (1 - m) + np.float32(renk) * (1 + .05 * gr['ince']) * m
    m = np.zeros((n, n), 'uint8')
    for i in TS.query(kutu):
        g = {'river': 16, 'canal': 8, 'stream': 2.2, 'drain': 2.5, 'ditch': 1.8}.get(SC[i])
        for q in parca(SU[i]):
            if q.geom_type == 'LineString' and g: cv2.polylines(m, [P(q)], False, 255, max(1, round(g / MPP * K)), cv2.LINE_AA, 4)
            elif q.geom_type == 'Polygon' and q.area * MPP ** 2 < 1.4e5 and SC[i] != 'swimming_pool': cv2.fillPoly(m, [P(q.exterior)] + [P(h) for h in q.interiors], 255, cv2.LINE_AA, 4)
    bas(cv2.GaussianBlur(m, (0, 0), .6), (46, 74, 74), .82); sira = sorted(TY.query(kutu), key=lambda i: GEN.get(YC[i], 3)); kat = {}
    for i in sira: kat.setdefault(RENK.get(YC[i], (112, 111, 110)), []).append(i)
    for rk, l in kat.items():
        m[:] = 0; ken = np.zeros_like(m)
        for i in l:
            g = GEN.get(YC[i], 3) / MPP * K
            for q in parca(YOL[i]): cv2.polylines(m, [P(q)], False, 255 if g >= 1 else int(255 * max(.35, g)), max(1, round(g)), cv2.LINE_AA, 4); g > 4 and cv2.polylines(ken, [P(q)], False, 255, round(g + 2.2), cv2.LINE_AA, 4)
        bas(ken, (168, 158, 138), .45); bas(m, rk, .88)
    m[:] = 0; b = np.zeros_like(m); go = np.zeros_like(m); saat = ZT[np.argmin(np.hypot(*(ZX - (x0 + n / K / 2, y0 + n / K / 2)).T))]; ge, gk, gt = gunes(float(lon[n // 2]), float(lat[n // 2]), saat)
    for i in TB.query(kutu.buffer(60 / MPP)):
        boy = min(BY[i] * 1.4 / gt, 70) / MPP * K * 16; kay = np.int32([round(-ge * boy), round(gk * boy)])
        for q in parca(BINA[i]): p = P(q.exterior); cv2.fillPoly(b, [p], 255, cv2.LINE_AA, 4); h = cv2.convexHull(p); cv2.fillConvexPoly(go, cv2.convexHull(np.concatenate([h, h + kay])), 255, cv2.LINE_AA, 4)
    avlu = cv2.GaussianBlur(b, (0, 0), 7 / MPP * K / 2).astype('float32') / 255; u = u * (1 - .30 * avlu[..., None]) + np.float32((172, 160, 140)) * .30 * avlu[..., None]; gl = cv2.GaussianBlur(go, (0, 0), .7).astype('float32')[..., None] / 255; u *= 1 - gl * np.float32((.58, .52, .44)); u *= 1 - .25 * (cv2.GaussianBlur(b, (0, 0), 1.2 * K / 4).astype('float32') / 255)[..., None]
    o = np.clip(u[PAY * K:-PAY * K, PAY * K:-PAY * K] + .5, 0, 255).astype('uint8'); k = K
    while k > 1:
        z = 14 + round(math.log2(k))
        for j in range(k):
            for i in range(k): f = F / f'img/{z}/{tx * k + i}/{ty * k + j}.webp'; f.parent.mkdir(parents=True, exist_ok=True); Image.fromarray(o[j * 256:j * 256 + 256, i * 256:i * 256 + 256]).save(f, quality=84, method=2)
        o = cv2.resize(o, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA); k //= 2
    return 1
if __name__ == '__main__':
    t0 = time.time(); hazirla(); d = json.load(open(KOK / 'public/data/tur.json')); x, y = px([q['lon'] for q in d], [q['lat'] for q in d]); rota = shp.LineString(np.stack([x, y], -1)); shp.prepare(rota)
    x0, y0 = px(SEHIR[0], SEHIR[3]); x1, y1 = px(SEHIR[2], SEHIR[1]); se = shp.box(x0, y0, x1, y1); var = [(int(a.parent.name), int(a.stem)) for a in G.glob('*/*.webp')]
    is_ = [(a, b, 8 if k.intersects(se) else 4) for a, b in var for k in [shp.box(a * 256, b * 256, a * 256 + 256, b * 256 + 256)] if shp.dwithin(rota, k, 2600 / MPP)]
    if len(sys.argv) > 3: is_ = [q for q in is_ if q[:2] == (int(sys.argv[2]), int(sys.argv[3]))] or [(int(sys.argv[2]), int(sys.argv[3]), 4)]
    print('hazır', f'{time.time() - t0:.0f}s', len(is_), 'karo', flush=True); n = 0
    with Pool(4) as p:
        for _ in p.imap_unordered(karo, is_, chunksize=2): n += 1; n % 60 == 0 and print(n, f'{time.time() - t0:.0f}s', flush=True)
    json.dump({z.name: [f'{q.name}/{f.stem}' for q in z.iterdir() for f in q.glob('*.webp')] for z in (F / 'img').iterdir()}, open(F / 'tiles.json', 'w'), separators=(',', ':')); print('bitti', f'{time.time() - t0:.0f}s')
