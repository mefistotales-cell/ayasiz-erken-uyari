# /// script
# requires-python = ">=3.11"
# dependencies = ["fonttools","brotli"]
# ///
"""Fontsource'un parçalı woff2 dosyalarını (latin + latin-ext) tek TTF yapar; QGIS woff2 okumaz, parça halinde ğ ş İ eksik kalır.
Kullanım: python yazitipi.py <içinde fontsource-cinzel* ve fontsource-cormorant-garamond* olan klasör>     sonra: fc-cache -f
Cinzel ve Cormorant Garamond, SIL Open Font License 1.1."""
import sys, tempfile
from pathlib import Path
from fontTools.merge import Merger
from fontTools.ttLib import TTFont
KAYNAK = Path(sys.argv[1]); HEDEF = Path.home() / '.local/share/fonts/poster'; HEDEF.mkdir(parents=True, exist_ok=True)
for aile, ad, agir in (('cinzel', 'TP Cinzel', (400, 600)), ('cormorant-garamond', 'TP Cormorant', (500, 600))):
    for a in agir:
        for st in ('normal', 'italic'):
            with tempfile.TemporaryDirectory() as g:
                yol = []
                for s in ('latin', 'latin-ext'):
                    for f in KAYNAK.glob(f'fontsource-{aile}*/package/files/{aile}-{s}-{a}-{st}.woff2'): t = TTFont(f); t.flavor = None; yol.append(f'{g}/{s}.ttf'); t.save(yol[-1])
                if len(yol) != 2: continue
                m = Merger().merge(yol); eksik = [k for k in 'ĞğŞşİıÇçÖöÜüÂâÎî·’' if ord(k) not in m.getBestCmap()]; n = m['name']; n.names = [r for r in n.names if r.nameID not in (1, 2, 3, 4, 6, 16, 17, 21, 22)]; alt = 'Italic' if st == 'italic' else 'Regular'; kod = f'{aile}-{a}-{st}'
                for i, v in ((1, f'{ad} {a}'), (2, alt), (3, kod), (4, f'{ad} {a} {alt}'), (6, kod)): n.setName(v, i, 3, 1, 0x409); n.setName(v, i, 1, 0, 0)
                m.save(HEDEF / f'{kod}.ttf'); print(kod, 'eksik harf:', eksik or 'yok')
