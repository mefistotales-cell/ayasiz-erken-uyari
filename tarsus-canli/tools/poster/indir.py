# /// script
# requires-python = ">=3.11"
# dependencies = ["pyarrow"]
# ///
"""Posterin Overture Maps verisini indirir (su, yollar, binalar, havalimanı, zirveler, yer adları).
Kullanım: python indir.py <overture klasörü> [sürüm, ör. 2026-12-16.0] [katman…]"""
import os, sys, time
from pathlib import Path
import pyarrow.compute as C, pyarrow.dataset as D, pyarrow.fs as F, pyarrow.parquet as P
OUT = Path(sys.argv[1]); OUT.mkdir(parents=True, exist_ok=True); SURUM = sys.argv[2] if len(sys.argv) > 2 else '2026-12-16.0'
GENIS, PAFTA, ILCE = (33.4, 35.9, 36.4, 38.0), (34.42, 36.54, 35.27, 37.49), (34.50, 36.70, 35.20, 37.46); AD = ['id', 'geometry', 'class', 'subtype', 'names']
KATMAN = {'su': ('base', 'water', GENIS, AD, None), 'nokta': ('divisions', 'division', GENIS, AD, None), 'bina': ('buildings', 'building', ILCE, AD, None), 'yol': ('transportation', 'segment', ILCE, AD, None),
          'altyapi': ('base', 'infrastructure', ILCE, AD, None),
          'anayol': ('transportation', 'segment', PAFTA, AD, C.field('class').isin(['motorway', 'trunk', 'primary', 'secondary']) | (C.field('subtype') == 'rail')),
          'zirve': ('base', 'land', PAFTA, AD + ['elevation'], C.field('class').isin(['peak', 'saddle']))}
s3 = F.S3FileSystem(anonymous=True, region='us-west-2', request_timeout=60, connect_timeout=20, **({'proxy_options': os.environ['HTTPS_PROXY']} if os.environ.get('HTTPS_PROXY') else {}))
for k in sys.argv[3:] or KATMAN:
    tema, tur, (x0, y0, x1, y1), kolon, ek = KATMAN[k]; t = time.time(); b = lambda a: C.field('bbox', a)
    f = (b('xmin') < x1) & (b('xmax') > x0) & (b('ymin') < y1) & (b('ymax') > y0)
    r = D.dataset(f'overturemaps-us-west-2/release/{SURUM}/theme={tema}/type={tur}/', filesystem=s3, format='parquet').to_table(columns=kolon, filter=f if ek is None else f & ek)
    P.write_table(r, OUT / f'ov_{k}.parquet'); print(k, r.num_rows, f'{time.time() - t:.0f}s', flush=True)
