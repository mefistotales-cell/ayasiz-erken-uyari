"""Cami ve kiliselerin yeri, yönü, boyu → public/film/cami.json. Yer ve taban gerçek kayıttır (Overture/OpenStreetMap); kubbe ve minare çizimi temsilîdir."""
import json, math, sys; from pathlib import Path
import numpy as np, pyarrow.parquet as pq, shapely as shp
OV = Path(sys.argv[1]); CIK = Path(__file__).resolve().parents[2] / 'public/film/cami.json'; o = []
for r in pq.read_table(OV / 'ov_bina.parquet', columns=['geometry', 'class', 'names']).to_pylist():
    if r['class'] not in ('mosque', 'church'): continue
    g = shp.from_wkb(r['geometry']); c = g.centroid
    if not (34.5 < c.x < 35.2 and 36.7 < c.y < 37.46): continue
    mx, my = 111320 * math.cos(math.radians(c.y)), 111000; k = shp.transform(g, lambda a: (a - [c.x, c.y]) * [mx, my]).minimum_rotated_rectangle
    if k.geom_type != 'Polygon': continue
    p = np.asarray(k.exterior.coords); a, b = p[1] - p[0], p[2] - p[1]; en, boy = np.hypot(*a), np.hypot(*b); a = a if en >= boy else b; q = k.centroid
    o.append([round(c.x + q.x / mx, 6), round(c.y + q.y / my, 6), round(max(en, boy), 1), round(min(en, boy), 1), round(math.atan2(a[1], a[0]), 3), int(r['class'] == 'church')])
json.dump(o, open(CIK, 'w'), separators=(',', ':')); print(len(o), 'yapı', sum(x[5] for x in o), 'kilise')
