# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy","pillow","scipy","shapely>=2.1","rasterio","pyproj","pyarrow"]
# ///
"""Tarsus'un mahalle ve köylerini, binalarını ve ana yollarını public/ altına yazar.
Kullanım: python mahalle.py <overture klasörü> <ilçe geojson> <istasyonlar.json>
- Şehir mahalleleri: sınır OpenStreetMap'ten (sinir = "osm").
- Köyler: açık veride sınır yok, yalnız konum var. Alan, her noktayı yürüme maliyeti en düşük köye veren
  bölüşümle hesaplanır (Tobler yürüme hızı, yükseklik: terrarium z11) ve "yaklasik" işaretlenir. Resmî sınır DEĞİLDİR."""
import heapq, json, math, re, sys, unicodedata
from pathlib import Path
import numpy as np, pyarrow.parquet as P, shapely as S
from PIL import Image
from pyproj import Transformer
from rasterio.features import rasterize, shapes
from rasterio.transform import Affine
KOK = Path(__file__).resolve().parents[2]; GEO, VERI = KOK / 'public/geo', KOK / 'public/data'; OV = Path(sys.argv[1]); VERI.mkdir(parents=True, exist_ok=True)
ileri = Transformer.from_crs(4326, 32636, always_xy=True).transform; geri = Transformer.from_crs(32636, 4326, always_xy=True).transform
utm = lambda g: S.transform(g, ileri, interleaved=False); wgs = lambda g: S.transform(g, geri, interleaved=False)
ilce = utm(S.make_valid(S.from_geojson(json.dumps(json.load(open(sys.argv[2]))[0]['geojson'])))); S.prepare(ilce)
def ascii_(s): return re.sub(r'[^a-z0-9]+', '-', unicodedata.normalize('NFD', s.replace('ı', 'i').replace('İ', 'I')).encode('ascii', 'ignore').decode().lower()).strip('-')
oku = lambda ad: P.read_table(OV / f'ov_{ad}.parquet').to_pylist()

# --- birimler
alan, sehir, koy, kent = oku('alan'), [], [], None
for r in alan:
    if r['subtype'] != 'macrohood' or not r['names']: continue
    g = utm(S.make_valid(S.from_wkb(r['geometry'])))
    if ilce.covers(g.representative_point()): sehir.append({'name': re.sub(r' Mahallesi$', '', r['names']['primary']), 'g': g, 'tur': 'sehir', 'sinir': 'osm', 'kaynak': r['sources'][0]['record_id'].split('@')[0]})
for r in oku('nokta'):
    if r['subtype'] != 'locality' or not r['names']: continue
    p = utm(S.from_wkb(r['geometry']))
    if not ilce.covers(p): continue
    if r['class'] == 'village': koy.append({'name': r['names']['primary'], 'p': p, 'tur': 'koy', 'sinir': 'yaklasik', 'kaynak': r['sources'][0]['record_id'].split('@')[0]})
    elif r['class'] == 'town': kent = p
print('şehir mahallesi', len(sehir), 'köy', len(koy), 'toplam', len(sehir) + len(koy))

# --- yükseklik ve maliyet
H = 50; x0, y0, x1, y1 = ilce.bounds; x0 -= 500; y1 += 500; w, h = int((x1 + 500 - x0) / H), int((y1 - y0 + 500) / H); tf = Affine(H, 0, x0, 0, -H, y1)
yy, xx = np.mgrid[0:h, 0:w]; lon, lat = geri(x0 + (xx + .5) * H, y1 - (yy + .5) * H); z = 11; n = 2 ** z * 256
px = (lon + 180) / 360 * n; py = (1 - np.arcsinh(np.tan(np.radians(lat))) / np.pi) / 2 * n; dem = np.zeros((h, w), 'float32')
for tx in range(int(px.min() // 256), int(px.max() // 256) + 1):
    for ty in range(int(py.min() // 256), int(py.max() // 256) + 1):
        f = GEO / f'h/{z}/{tx}/{ty}.webp'; m = (px // 256 == tx) & (py // 256 == ty)
        if f.exists() and m.any(): a = np.asarray(Image.open(f).convert('RGB')).astype('float32'); k = a[..., 0] * 256 + a[..., 1] - 32768; dem[m] = k[(py[m] % 256).astype(int), (px[m] % 256).astype(int)]
ic = rasterize([(ilce, 1)], out_shape=(h, w), transform=tf, dtype='uint8') > 0
kent_ras = rasterize([(s['g'], i + 1) for i, s in enumerate(sehir)], out_shape=(h, w), transform=tf, dtype='int32', all_touched=False)
su = S.union_all([utm(g) for g in (S.make_valid(S.from_wkb(r['geometry'])) for r in oku('su') if r['subtype'] in ('reservoir', 'lake', 'river', 'water')) if 'Polygon' in g.geom_type and g.intersects(S.box(34.5, 36.7, 35.2, 37.46))])
suda = rasterize([(su, 1)], out_shape=(h, w), transform=tf, dtype='uint8', all_touched=True) > 0
mal = np.full((h, w), np.inf); et = np.full((h, w), -1, 'int32'); q = []
for i, k in enumerate(koy):
    r, c = int((y1 - k['p'].y) / H), int((k['p'].x - x0) / H); mal[r, c] = 0; et[r, c] = i; heapq.heappush(q, (0., r, c))
D = dem.tolist(); U = (ic & (kent_ras == 0)).tolist(); Su = suda.tolist(); M = mal.tolist(); E = et.tolist()
K = [(-1, -1, H * 2 ** .5), (-1, 0, H), (-1, 1, H * 2 ** .5), (0, -1, H), (0, 1, H), (1, -1, H * 2 ** .5), (1, 0, H), (1, 1, H * 2 ** .5)]
while q:
    m, r, c = heapq.heappop(q)
    if m > M[r][c]: continue
    for a, b, d in K:
        s, t = r + a, c + b
        if 0 <= s < h and 0 <= t < w and U[s][t]:
            e = abs(D[s][t] - D[r][c]) / d; v = m + d * math.exp(3.5 * abs(e + .05)) * (6 if Su[s][t] else 1)
            if v < M[s][t]: M[s][t] = v; E[s][t] = E[r][c]; heapq.heappush(q, (v, s, t))
et = np.array(E, 'int32')

# --- çokgenler: ortak kenarlar birlikte sadeleşsin diye coverage_simplify
par = {}
for g, v in shapes(et, mask=et >= 0, transform=tf, connectivity=4): par.setdefault(int(v), []).append(S.from_geojson(json.dumps(g)))
ham = [S.union_all(par[i]) for i in range(len(koy))]
duz = S.coverage_simplify(np.array(ham, dtype=object), 90)
kentg = S.union_all([s['g'] for s in sehir])
def parcalar(g): return [p for p in S.get_parts(g) if p.geom_type == 'Polygon']
for k, g in zip(koy, duz):
    g = S.make_valid(g.buffer(H * .8, join_style='mitre')).intersection(ilce).difference(kentg)   # kente ve ilçe sınırına otursun
    k['g0'] = g
# tampon payının üst üste binen kısmı: raster bölüşümüne göre kesilmiş sınır esas
temiz = S.make_valid(S.union_all(duz)); dolu = None
for k, g in zip(koy, duz):
    dis = k['g0'].difference(temiz); k['g'] = S.make_valid(S.union_all([g.intersection(ilce).difference(kentg), dis if dolu is None else dis.difference(dolu)])); dolu = dis if dolu is None else S.union_all([dolu, dis])
    pr = parcalar(k['g']); ana = [p for p in pr if p.area > 1.5e5 or p.distance(k['p']) < 1]; k['g'] = S.MultiPolygon(ana or [max(pr, key=lambda p: p.area)])
birim = sehir + koy
for b in birim:
    b['g'] = S.MultiPolygon(parcalar(S.simplify(b['g'], 12 if b['tur'] == 'sehir' else 1, preserve_topology=True)))
    b['p'] = b.get('p') or b['g'].representative_point()
top = sum(b['g'].area for b in birim); print('kapsama %', round(top / ilce.area * 100, 2), 'km²', round(ilce.area / 1e6))

# --- binalar
B = P.read_table(OV / 'ov_bina.parquet'); g = S.from_wkb(B['geometry'].to_numpy(zero_copy_only=False)); gu = S.transform(g, ileri, interleaved=False); mrk = S.centroid(gu); icde = S.covers(ilce, mrk); gu, mrk = gu[icde], mrk[icde]; yuk = np.array([v or 0 for v in B['height'].to_pylist()], 'float32')[icde]; kat = np.array([v or 0 for v in B['num_floors'].to_pylist()], 'float32')[icde]; ta = S.area(gu)
print('ilçedeki bina', len(gu), 'yüksekliği bilinen', int((yuk > 0).sum()), 'katı bilinen', int((kat > 0).sum()))
agac = S.STRtree([b['g'] for b in birim]); ii, jj = agac.query(mrk, predicate='within'); say = np.bincount(jj, minlength=len(birim)); tab = np.bincount(jj, weights=ta[ii], minlength=len(birim))
say_kaynak = {}
# --- örtü payı
ort = np.asarray(Image.open(GEO / 'ortu.webp').convert('RGB'))[..., 0]; W = (33.7, 35.95, 36.15, 37.85); my = lambda v: np.arcsinh(np.tan(np.radians(v)))
oi = np.clip(((lon - W[0]) / (W[2] - W[0]) * ort.shape[1]).astype(int), 0, ort.shape[1] - 1); oj = np.clip(((my(W[3]) - my(lat)) / (my(W[3]) - my(W[1])) * ort.shape[0]).astype(int), 0, ort.shape[0] - 1); oz = ort[oj, oi]
bras = rasterize([(b['g'], i + 1) for i, b in enumerate(birim)], out_shape=(h, w), transform=tf, dtype='int32')
# --- Ayaz noktaları
ayaz = {}
_ist = json.load(open(sys.argv[3]))
for a in next(v for v in _ist.values() if isinstance(v, list) and v and isinstance(v[0], dict) and 'ilce' in v[0]):
    if a.get('ilce') != 'Tarsus': continue
    p = S.Point(ileri(a['lon' if 'lon' in a else 'boylam'], a['lat' if 'lat' in a else 'enlem'])); ayaz[a['id']] = p
yer, sinir, gor = [], [], set()
deniz = utm(S.union_all([S.make_valid(S.from_wkb(r['geometry'])) for r in oku('su') if r['subtype'] == 'ocean' and 'Polygon' in S.from_wkb(r['geometry']).geom_type]))
for i, b in enumerate(birim):
    kod = ascii_(b['name']); kod = kod if kod not in gor else kod + '-koy'; assert kod not in gor, kod; gor.add(kod); b['kod'] = kod
    lo, la = geri(b['p'].x, b['p'].y); m = bras == i + 1; pay = np.bincount(oz[m], minlength=14) / max(1, m.sum()); r, c = int((y1 - b['p'].y) / H), int((b['p'].x - x0) / H)
    yakin = min(ayaz, key=lambda a: ayaz[a].distance(b['p'])); km = ayaz[yakin].distance(b['p']) / 1000
    yer.append({'id': kod, 'name': b['name'], 'mah': kod, 'lon': round(float(lo), 5), 'lat': round(float(la), 5), 'tur': b['tur'], 'sinir': b['sinir'], 'osm': b['kaynak'], 'bina': int(say[i]), 'binaM2': int(tab[i]),
                'alanKm2': round(b['g'].area / 1e6, 2), 'rakim': int(dem[r, c]), 'merkezKm': round(b['p'].distance(kent) / 1000, 1), 'denizKm': round(b['p'].distance(deniz) / 1000, 1), 'ortu': {str(k): round(float(v) * 100) for k, v in enumerate(pay) if k and v >= .05}, 'ayaz': yakin, 'ayazKm': round(km, 1), 'onem': 0})
    halka = [[[round(float(a), 5), round(float(o), 5)] for a, o in S.get_coordinates(wgs(p.exterior))] for p in parcalar(b['g'])]
    sinir.append({'code': kod, 'name': b['name'], 'sinir': b['sinir'], 'rings': halka})
for a, p in ayaz.items():
    if a == 'tarsus': continue
    y = next((y for y in yer if y['id'] == a), None) or min(yer, key=lambda y: p.distance(S.Point(ileri(y['lon'], y['lat'])))); y['onem'] = 1; print('Ayaz', a, '→', y['name'], round(p.distance(S.Point(ileri(y['lon'], y['lat']))) / 1000, 1), 'km')
ev = next(b for b in birim if b['g'].covers(kent)); lo, la = geri(kent.x, kent.y); ev_y = next(y for y in yer if y['id'] == ev['kod'])
sy = [y for y in yer if y['tur'] == 'sehir']
yer.append({**ev_y, 'id': 'tarsus', 'name': 'Tarsus', 'mah': ev['kod'], 'lon': round(lo, 5), 'lat': round(la, 5), 'tur': 'merkez', 'osm': 'n173106356', 'bina': sum(y['bina'] for y in sy), 'binaM2': sum(y['binaM2'] for y in sy), 'alanKm2': round(sum(y['alanKm2'] for y in sy), 2), 'merkezKm': 0, 'ayaz': 'tarsus', 'ayazKm': round(ayaz['tarsus'].distance(kent) / 1000, 1), 'onem': 3})
yer.sort(key=lambda y: (-y['onem'] if y['onem'] == 3 else 0, -y['bina']))
json.dump(yer, open(VERI / 'yerler.json', 'w'), ensure_ascii=False, separators=(',', ':')); json.dump({'mahalleler': sinir}, open(GEO / 'mahalleler.json', 'w'), ensure_ascii=False, separators=(',', ':'))
json.dump([[[round(float(a), 5), round(float(o), 5)] for a, o in S.get_coordinates(wgs(S.simplify(p.exterior, 30)))] for p in parcalar(ilce)], open(GEO / 'ilce.json', 'w'), separators=(',', ':'))

# --- yapilar.bin: bina başına 12 bayt (lon, lat uint16 çifti ilçe kutusunda; en, boy dm; açı; yükseklik)
kutu = S.oriented_envelope(gu) if hasattr(S, 'oriented_envelope') else S.minimum_rotated_rectangle(gu); tut = (S.get_type_id(kutu) == 3) & (ta > 12); kk, mm, hh, aa = kutu[tut], mrk[tut], yuk[tut], ta[tut]; kf = kat[tut]
c = S.get_coordinates(S.get_exterior_ring(kk)).reshape(-1, 5, 2); e1, e2 = c[:, 1] - c[:, 0], c[:, 2] - c[:, 1]; a, b_ = np.hypot(*e1.T), np.hypot(*e2.T); ang = np.arctan2(e1[:, 1], e1[:, 0]) % np.pi
dolg = np.sqrt(np.clip(aa / np.maximum(a * b_, 1), .3, 1)); mx, my_ = S.get_x(mm), S.get_y(mm); lo, la = geri(mx, my_)
yk = np.where(hh > 0, hh, np.where(kf > 0, kf * 3, 0)); IB = (34.50, 36.70, 35.20, 37.46)
hucre = (np.floor((la - IB[1]) / .02).astype(int) * 1000 + np.floor((lo - IB[0]) / .025).astype(int)); sira = np.argsort(hucre, kind='stable')
dt = np.dtype([('x', '<u2'), ('y', '<u2'), ('a', '<u2'), ('b', '<u2'), ('t', 'u1'), ('h', 'u1')]); d = np.zeros(len(kk), dt)
d['x'] = np.round((lo - IB[0]) / (IB[2] - IB[0]) * 65535); d['y'] = np.round((la - IB[1]) / (IB[3] - IB[1]) * 65535); d['a'] = np.clip(a * dolg * 10, 20, 65535); d['b'] = np.clip(b_ * dolg * 10, 20, 65535); d['t'] = np.round(ang / np.pi * 255); d['h'] = np.clip(yk * 2, 0, 255); d = d[sira]
hs, ilk, adet = np.unique(hucre[sira], return_index=True, return_counts=True); (GEO / 'yapilar.bin').write_bytes(d.tobytes()); json.dump({'kutu': IB, 'bayt': dt.itemsize, 'toplam': len(d), 'hucreler': [[round(IB[0] + (int(k) % 1000 + .5) * .025, 4), round(IB[1] + (int(k) // 1000 + .5) * .02, 4), int(i), int(n_)] for k, i, n_ in zip(hs, ilk, adet)]}, open(GEO / 'yapilar.json', 'w'), separators=(',', ':'))
print('yapı', len(d), 'hücre', len(hs), 'bayt', d.nbytes, 'adet köy bina', sorted(((y['bina'], y['name']) for y in yer if y['tur'] == 'koy'))[:6])
