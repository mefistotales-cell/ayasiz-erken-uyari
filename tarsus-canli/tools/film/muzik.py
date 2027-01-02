"""Filmin müziği: baştan üretilir (örnek ses kullanılmaz, telif gerektirmez). Ağır, geniş yaylı zemin + seyrek çalınan telli ses.
Kullanım: python muzik.py <saniye> <çıktı.wav>"""
import sys
import numpy as np
from scipy import signal
from scipy.io import wavfile

SR = 48000; sure = float(sys.argv[1]); N = int(SR * sure); rs = np.random.default_rng(7); t = np.arange(N) / SR
hz = lambda m: 440 * 2 ** ((m - 69) / 12); yum = lambda s: s * s * (3 - 2 * s)
# re minör çevresinde dört akor, her biri 8 sn; süre kadar yinelenir, son akor re'de kalır
AKOR = [(38, 50, 57, 62, 65), (34, 46, 58, 62, 65), (41, 48, 57, 60, 65), (36, 48, 55, 60, 64)]; BOY = 8.0
ses = np.zeros((N, 2)); n_akor = int(np.ceil(sure / BOY))
def ekle(x, bas, sol, sag):
    a = int(bas * SR); b = min(N, a + len(x))
    if a < N: ses[a:b, 0] += x[:b - a] * sol; ses[a:b, 1] += x[:b - a] * sag
for i in range(n_akor):
    notalar = AKOR[0] if i == n_akor - 1 else AKOR[i % 4]; L = BOY + 3.0; u = np.arange(int(L * SR)) / SR
    zarf = yum(np.clip(u / 2.6, 0, 1)) * yum(np.clip((L - u) / 3.0, 0, 1)); guc = .55 + .45 * min(1, i / 3)
    for k, m in enumerate(notalar):
        for kanal in (-1, 1):  # iki yana hafif ayrık akortlu yaylı
            x = np.zeros_like(u)
            for d in (-5, 3, 7):
                f = hz(m) * 2 ** ((d + kanal * 2) / 1200); faz = 2 * np.pi * f * u + .0035 * f / 5 * np.sin(2 * np.pi * (4.6 + .3 * k) * u + rs.uniform(0, 6)) + rs.uniform(0, 6)
                for h in range(1, 9):
                    if f * h < 7000: x += np.sin(h * faz) / h ** 1.75
            g = (.085 if k == 0 else .05) * guc; ekle(x * zarf * g, i * BOY, *((1, .35) if kanal < 0 else (.35, 1)))
# telli ses (Karplus–Strong): re minör ezgi, seyrek
def tel(m, sn=4.5):
    f = hz(m); p = SR / f; n = int(p); b = signal.lfilter([1, 1], [2], rs.uniform(-1, 1, n)); L = int(sn * SR); x = np.zeros(L); x[:n] = b
    a = np.zeros(n + 2); a[0] = 1; a[n] = -.4985; a[n + 1] = -.4985; return signal.lfilter([1], a, x) * np.minimum(1, np.arange(L) / 60) * yum(np.clip((L - np.arange(L)) / (SR * .6), 0, 1))
EZGI = [(1.0, 74), (2.0, 77), (3.0, 76), (4.0, 74), (6.0, 69), (9.0, 70), (10.0, 74), (11.0, 72), (12.0, 70), (14.0, 65), (17.0, 69), (18.0, 72), (19.0, 77), (20.0, 76), (22.0, 72), (25.0, 72), (26.0, 76), (27.0, 74), (28.0, 72), (30.0, 67)]
for tur in range(int(sure // 32) + 1):
    for b, m in EZGI:
        q = b + 32 * tur + 8
        if q < sure - 6: s = tel(m); y = rs.uniform(-.25, .25); ekle(s / (np.abs(s).max() + 1e-9) * .13 * rs.uniform(.8, 1), q + rs.uniform(-.015, .015), 1 - y, 1 + y)
# derin vuruş: her akorun başında
for i in range(1, n_akor):
    u = np.arange(int(2.6 * SR)) / SR; ekle(np.sin(2 * np.pi * (46 * u + 14 * (1 - np.exp(-u * 9)) / 9)) * np.exp(-u * 2.3) * np.minimum(1, u * 120) * .24, i * BOY, 1, 1)
# geniş salon yankısı
L = int(3.6 * SR); u = np.arange(L) / SR; oda = np.stack([signal.sosfilt(signal.butter(2, [180, 5200], 'band', fs=SR, output='sos'), rs.normal(size=L) * np.exp(-u * 1.9)) for _ in range(2)], 1); oda /= np.sqrt((oda ** 2).sum(0)); oda[:int(.02 * SR)] = 0
islak = np.stack([signal.fftconvolve(ses[:, c], oda[:, c])[:N] for c in range(2)], 1); m = .78 * ses + .5 * islak
m = signal.sosfiltfilt(signal.butter(2, 28, 'high', fs=SR, output='sos'), m, axis=0); m *= (yum(np.clip(t / 2.5, 0, 1)) * yum(np.clip((sure - t) / 5, 0, 1)))[:, None]
m = np.tanh(m / np.percentile(np.abs(m), 99.9) * .8); m *= .82 / np.abs(m).max(); wavfile.write(sys.argv[2], SR, (m * 32767).astype(np.int16)); print(f'{sure:.1f} sn, tepe {np.abs(m).max():.2f}, ortalama {20 * np.log10(np.sqrt((m ** 2).mean())):.1f} dB')
