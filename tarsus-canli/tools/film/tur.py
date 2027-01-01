"""Bütün mahalle, köy ve tarihî yerlerden geçen uçuş rotası → public/data/tur.json (sıra en kısa açık tur: en yakın komşu + 2-opt + taşıma).
Tarihî yerlerin konumu OpenStreetMap kaydıdır (ODbL); `osm` alanı kaydın kimliğidir."""
import json, math
from pathlib import Path
import numpy as np
KOK = Path(__file__).resolve().parents[2]; Y = json.load(open(KOK / 'public/data/yerler.json'))
TARIH = [('kleopatra', 'Kleopatra Kapısı', 'Tarihî şehir kapısı', 34.892008, 36.913050, 'n7685210140'), ('pavlus-kuyu', 'St. Paul Kuyusu', 'Eski Tarsus evlerinin yanında', 34.893472, 36.919138, 'n3050723723'),
  ('pavlus-kilise', 'St. Paul Kilisesi', 'Anıt müze', 34.89778, 36.91411, 'overture'), ('ulu-cami', 'Tarsus Ulu Camii', 'Şehrin büyük camisi', 34.897609, 36.915599, 'r17596272'),
  ('kirkkasik', 'Kırkkaşık Bedesteni', 'Kapalı çarşı', 34.896901, 36.915809, 'n6853130674'), ('donuktas', 'Donuktaş', 'Roma tapınağı kalıntısı', 34.903339, 36.916453, 'w962335203'),
  ('gozlukule', 'Gözlükule Höyüğü', 'Arkeolojik yerleşim', 34.895989, 36.912397, 'w279725033'), ('selale', 'Tarsus Şelalesi', 'Berdan Çayı', 34.898350, 36.933214, 'n13844593021'),
  ('eshab', 'Eshab-ı Kehf', 'Yedi Uyurlar Mağarası', 34.796928, 36.957877, 'n3732045688'), ('taskuyu', 'Taşkuyu Mağarası', 'Yer altı mağarası', 34.787478, 36.949332, 'n4021071765'),
  ('gulek-kalesi', 'Gülek Kalesi', 'Gülek Boğazı’na bakan kale', 34.790964, 37.269825, 'n13201586516')]
N = [dict(id=y['id'], ad=y['name'], tur=y['tur'], lon=y['lon'], lat=y['lat'], rakim=y.get('rakim'), sinir=y.get('sinir')) for y in Y if y['tur'] != 'merkez']
N += [dict(id=i, ad=a, tur='tarih', alt=b, lon=x, lat=y, osm=o) for i, a, b, x, y, o in TARIH]
P = np.array([((n['lon'] - 34.9) * 88.9, (n['lat'] - 36.9) * 111.0) for n in N]); n = len(N); D = np.hypot(*(P[:, None] - P[None]).transpose(2, 0, 1))
bas = int(np.argmin(P[:, 1])); son = int(np.argmax(P[:, 1])); kalan = set(range(n)) - {bas, son}; r = [bas]
while kalan: j = min(kalan, key=lambda k: D[r[-1], k]); r.append(j); kalan.remove(j)
r.append(son); iyi = True
while iyi:
    iyi = False
    for i in range(1, n - 2):
        for j in range(i + 1, n - 1):
            if D[r[i - 1], r[j]] + D[r[i], r[j + 1]] < D[r[i - 1], r[i]] + D[r[j], r[j + 1]] - 1e-9: r[i:j + 1] = r[i:j + 1][::-1]; iyi = True
    for L in (1, 2, 3):
        for i in range(1, n - 1 - L):
            p = r[i:i + L]; k = r[:i] + r[i + L:]; kaz = D[r[i - 1], p[0]] + D[p[-1], r[i + L]] - D[r[i - 1], r[i + L]]
            e, j, t = min(((D[k[m], q[0]] + D[q[-1], k[m + 1]] - D[k[m], k[m + 1]], m, q) for m in range(len(k) - 1) for q in (p, p[::-1])), key=lambda a: a[0])
            if e < kaz - 1e-9: r = k[:j + 1] + t + k[j + 1:]; iyi = True
say = 0
for k in r:
    if N[k]['tur'] != 'tarih': say += 1; N[k]['no'] = say
json.dump([N[k] for k in r], open(KOK / 'public/data/tur.json', 'w'), ensure_ascii=False, separators=(',', ':'))
u = sum(D[r[i], r[i + 1]] for i in range(n - 1)); print(n, 'durak', say, 'mahalle/köy', f'{u:.0f} km', 'baş', N[r[0]]['ad'], 'son', N[r[-1]]['ad']); print(' > '.join(N[k]['ad'] for k in r))
