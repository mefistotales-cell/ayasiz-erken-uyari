# /// script
# requires-python = ">=3.11"
# dependencies = ["numpy","shapely>=2.1","pyproj","pyarrow","rasterio","fiona"]
# ///
"""Poster haritanın çizgilerini ve noktalarını tek dosyada toplar (poster.gpkg, EPSG:32636).
Kullanım: python veri.py <overture klasörü> <çalışma klasörü>     önce kabartma.py çalışmış olmalı"""
import json, sys
from pathlib import Path
import fiona, numpy as np, pyarrow.parquet as pq, rasterio, shapely as shp
from pyproj import Transformer
from rasterio.features import rasterize

KOK = Path(__file__).resolve().parents[2]; OV, IS = Path(sys.argv[1]), Path(sys.argv[2]); P = json.load(open(IS / 'pafta.json')); K = P['kutu']
utm = Transformer.from_crs(4326, 32636, always_xy=True).transform; T = lambda g: shp.transform(g, utm, interleaved=False)
cerceve = shp.box(*K).buffer(1500); OUT = IS / 'poster.gpkg'; OUT.unlink(missing_ok=True)
def yaz(ad, tur, satir, alan):
    with fiona.open(OUT, 'w', driver='GPKG', layer=ad, crs='EPSG:32636', schema={'geometry': tur, 'properties': alan}) as d:
        for g, o in satir:
            if g.geom_type == 'GeometryCollection': g = shp.union_all([p for p in shp.get_parts(g) if p.geom_type in tur])
            if tur.startswith('Multi') and not g.geom_type.startswith('Multi'): g = getattr(shp, 'Multi' + g.geom_type)([g])
            d.write({'type': 'Feature', 'geometry': shp.geometry.mapping(g), 'properties': {k: o.get(k) for k in alan}})
    print(ad, len(satir))
cog = Transformer.from_crs(32636, 4326, always_xy=True).transform
def oku(ad, sart, kutu=None):
    """Yalnız pafta (ya da verilen kutu) içine düşen ve şarta uyan kayıtları okur."""
    t = pq.read_table(OV / f'ov_{ad}.parquet'); g = shp.from_wkb(t['geometry'].to_numpy(zero_copy_only=False)); L = shp.transform(shp.segmentize(shp.box(*(kutu or cerceve).bounds), 5000), cog, interleaved=False).bounds
    b = shp.bounds(g); al = np.flatnonzero((b[:, 0] < L[2]) & (b[:, 2] > L[0]) & (b[:, 1] < L[3]) & (b[:, 3] > L[1])); g = g[al]; t = t.take(al).to_pydict(); n = len(al)
    for i in range(n):
        if sart(t['subtype'][i], t['class'][i]): yield T(g[i]), {'ad': (t['names'][i] or {}).get('primary') if 'names' in t else None, 'alt': t['subtype'][i], 'sinif': t['class'][i], 'kot': (t.get('elevation') or [None] * n)[i]}
def kes(it, kutu=cerceve, tur=None):
    shp.prepare(kutu); c = []
    for g, o in it:
        if not g.intersects(kutu): continue
        g = shp.make_valid(g).intersection(kutu)
        if tur: g = shp.union_all([p for p in shp.get_parts(g) if p.geom_type == tur] or [shp.Point()])
        if not g.is_empty and (tur is None or tur in g.geom_type): c.append((g, o))
    return c

ilce = T(shp.Polygon(json.load(open(KOK / 'public/geo/ilce.json'))[0])); yaz('ilce', 'Polygon', [(ilce, {'ad': 'Tarsus'})], {'ad': 'str'})
yaz('maske', 'Polygon', [(shp.box(*K).buffer(3000).difference(ilce), {})], {'ad': 'str'})
mah = json.load(open(KOK / 'public/geo/mahalleler.json'))['mahalleler']; M = [(T(shp.make_valid(shp.union_all([shp.Polygon(r) for r in m['rings']]))), {'ad': m['name'], 'sinir': m['sinir']}) for m in mah]
yaz('mahalle', 'MultiPolygon', M, {'ad': 'str', 'sinir': 'str'})
kenar = lambda t: shp.union_all([g.boundary for g, o in M if o['sinir'] == t]); osm = kenar('osm'); koyk = kenar('yaklasik').difference(ilce.boundary.buffer(40)).difference(osm.buffer(25))   # ortak kenar bir kez
parca = lambda g, en_az: shp.union_all([p for p in shp.get_parts(shp.line_merge(shp.union_all([q for q in shp.get_parts(g) if q.geom_type == 'LineString']))) if p.length > en_az])
yaz('sinir', 'MultiLineString', [(parca(koyk, 150), {'sinir': 'yaklasik'}), (parca(osm, 0), {'sinir': 'osm'})], {'sinir': 'str'}); BUYUK = lambda t: t.replace('i', 'İ').replace('ı', 'I').upper()
yer = json.load(open(KOK / 'public/data/yerler.json')); yaz('koy', 'Point', [(T(shp.Point(y['lon'], y['lat'])), {'ad': y['name'], 'bina': y['bina'], 'kot': y['rakim']}) for y in yer if y['tur'] == 'koy'], {'ad': 'str', 'bina': 'int', 'kot': 'int'})
yaz('sehir', 'Point', [(g.representative_point() if not g.contains(c := T(shp.Point(y['lon'], y['lat']))) else c, {'ad': BUYUK(y['name'])}) for y in yer if y['tur'] == 'sehir' for g, o in M if o['ad'] == y['name'] and o['sinir'] == 'osm'], {'ad': 'str'})
SIRA = ['kleopatra', 'pavlus-kuyu', 'ulu-cami', 'kirkkasik', 'pavlus-kilise', 'gozlukule', 'donuktas', 'selale', 'eshab', 'taskuyu', 'gulek-kalesi']
tar = {t['id']: t for t in json.load(open(KOK / 'public/data/tur.json')) if t['tur'] == 'tarih'}
yaz('tarih', 'Point', [(T(shp.Point(tar[k]['lon'], tar[k]['lat'])), {'no': i + 1, 'ad': tar[k]['ad'], 'alt': tar[k]['alt']}) for i, k in enumerate(SIRA)], {'no': 'int', 'ad': 'str', 'alt': 'str'})

ALAN = {'ad': 'str', 'alt': 'str', 'sinif': 'str', 'buyuk': 'int', 'icerde': 'int'}
gol = [(g, {**o, 'buyuk': int(g.area > 3e5)}) for g, o in kes(oku('su', lambda s, c: s in ('reservoir', 'lake', 'water', 'river', 'pond')), tur='Polygon') if g.area > 12_000]; yaz('gol', 'MultiPolygon', gol, ALAN)
akar = kes(oku('su', lambda s, c: s in ('river', 'stream') or c == 'canal'), tur='LineString'); yaz('akarsu', 'MultiLineString', [(g, {**o, 'buyuk': int(o['alt'] == 'river')}) for g, o in akar], ALAN)
yol = kes(oku('anayol', lambda s, c: True), tur='LineString'); yaz('yol', 'MultiLineString', yol, ALAN)
zir = [(g.centroid, {**o, 'icerde': int(ilce.contains(g.centroid)), 'kot': int(o['kot'])}) for g, o in kes(oku('zirve', lambda s, c: c in ('peak', 'saddle'))) if o['ad'] and o['kot']]; yaz('zirve', 'Point', zir, {**ALAN, 'kot': 'int'})
kom = [(g.centroid, {**o, 'nufus': 0}) for g, o in kes(oku('nokta', lambda s, c: c in ('city', 'town'))) if not ilce.contains(g.centroid)]; yaz('komsu', 'Point', kom, ALAN); print([(o['ad'], o['sinif']) for _, o in kom])

# havalimanı Overture'dan; kampüsün adı kaynakta yok, yeri binaların ağırlık merkezi, adı kurumun adresinden (Alifakı Mahallesi)
hava = kes(oku('altyapi', lambda s, c: s == 'airport' and c in ('airport', 'runway'))); hava = [(g, o) for g, o in hava if ilce.contains(g.centroid)]
yaz('pist', 'MultiLineString', [(g, o) for g, o in hava if o['sinif'] == 'runway'], {'ad': 'str'}); alan = [g for g, o in hava if o['sinif'] == 'airport']; yaz('havaalani', 'MultiPolygon', [(g, {}) for g in alan], {'ad': 'str'})
yaz('onemli', 'Point', [(alan[0].centroid, {'ad': 'Çukurova Uluslararası\nHavalimanı', 'tur': 'hava'}), (T(shp.Point(35.02312, 36.85004)), {'ad': 'Ceza İnfaz Kurumları\nKampüsü', 'tur': 'kurum'})], {'ad': 'str', 'tur': 'str'})

# şehir merkezi büyütmesi
c = shp.union_all([T(shp.Point(tar[k]['lon'], tar[k]['lat'])) for k in SIRA[:8]]).bounds; SM = (114, 138, 21_000)   # mm, mm, ölçek
w, b = SM[0] / 1000 * SM[2], SM[1] / 1000 * SM[2]; mx, my = (c[0] + c[2]) / 2, (c[1] + c[3]) / 2; merkez = shp.box(mx - w / 2, my - b / 2, mx + w / 2, my + b / 2); gen = merkez.buffer(100)
yaz('bina', 'MultiPolygon', kes(oku('bina', lambda s, c: True, gen), gen, 'Polygon'), {'ad': 'str', 'sinif': 'str'})
yaz('sokak', 'MultiLineString', kes(oku('yol', lambda s, c: s in ('road', 'rail'), gen), gen, 'LineString'), {'ad': 'str', 'sinif': 'str', 'alt': 'str'})
yaz('merkezsu', 'MultiPolygon', kes(oku('su', lambda s, c: c not in ('swimming_pool',), gen), gen, 'Polygon'), {'ad': 'str', 'sinif': 'str'}); yaz('merkezcerceve', 'Polygon', [(merkez, {'ad': 'Şehir merkezi'})], {'ad': 'str'})
P['merkez'] = {'kutu': merkez.bounds, 'mm': SM[:2], 'olcek': SM[2]}
with rasterio.open(IS / 'yukseklik.tif') as d: a = d.read(1); i = rasterize([(ilce, 1)], out_shape=a.shape, transform=d.transform) > 0
P['ilce'] = {'en_yuksek_m': round(float(a[i].max())), 'alan_km2': round(ilce.area / 1e6), 'mahalle': len(M), 'yaklasik': sum(o['sinir'] != 'osm' for _, o in M)}; json.dump(P, open(IS / 'pafta.json', 'w'), ensure_ascii=False, indent=1); print(P)
