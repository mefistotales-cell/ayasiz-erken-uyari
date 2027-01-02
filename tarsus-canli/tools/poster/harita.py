"""Posteri QGIS ile dizer: katmanlar, yazılar, şehir merkezi büyütmesi, gösterge; PDF ve PNG verir.
Kullanım (QGIS'in Python'u ile): QT_QPA_PLATFORM=offscreen python3.12 harita.py <çalışma klasörü> <çıktı adı> [dpi]
Önce kabartma.py ve veri.py çalışmış olmalı. Yazı tipleri: Montserrat, TP Cinzel, TP Cormorant (yazitipi.py)."""
import json, sys
from pathlib import Path
from qgis.core import *
from qgis.PyQt.QtCore import QPointF, QRectF, QSizeF, Qt
from qgis.PyQt.QtGui import QColor, QFont, QPolygonF

IS, CIKTI, DPI = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), int(sys.argv[3]) if len(sys.argv) > 3 else 300
app = QgsApplication([], False); app.initQgis(); P = json.load(open(IS / 'pafta.json')); R = json.load(open(IS / 'renk.json')); MM = QgsUnitTypes.RenderMillimeters
prj = QgsProject.instance(); crs = QgsCoordinateReferenceSystem('EPSG:32636'); prj.setCrs(crs); prj.setTitle('Tarsus')
KOYU, KAGIT, KIZIL, SUYU, MURKEP = '#2c2620', '#f7f2e7', '#8c2f1b', '#3f88a3', '#0f3446'

_kaynak = {}
def katman(ad, etiket=None, sart=None):
    """Katmanı bir kez okur, bellekte çoğaltır: aynı dosyayı 20 kez açık tutmaya gerek kalmaz."""
    if ad not in _kaynak: _kaynak[ad] = QgsVectorLayer(f'{IS}/poster.gpkg|layername={ad}', ad, 'ogr'); assert _kaynak[ad].isValid(), ad
    v = _kaynak[ad].materialize(QgsFeatureRequest().setFilterExpression(sart) if sart else QgsFeatureRequest()); v.setName(etiket or ad); prj.addMapLayer(v, False); return v
cizgi = lambda r, w, **k: QgsLineSymbol.createSimple({'line_color': r, 'line_width': str(w), 'capstyle': 'round', 'joinstyle': 'round', **k})
dolgu = lambda r, c='no', w=0, **k: QgsFillSymbol.createSimple({'color': r, 'outline_style': 'no' if c == 'no' else 'solid', 'outline_color': c if c != 'no' else r, 'outline_width': str(w), **k})
nokta = lambda r, s, c='#ffffff', w=.2, sekil='circle': QgsMarkerSymbol.createSimple({'name': sekil, 'color': r, 'size': str(s), 'outline_color': c, 'outline_width': str(w)})
def cift(alt, a, ust, b, **k):
    s = cizgi(alt, a); s.appendSymbolLayer(QgsSimpleLineSymbolLayer.create({'line_color': ust, 'line_width': str(b), 'capstyle': 'round', 'joinstyle': 'round', **k})); return s
def tek(v, s, saydam=1): v.setRenderer(QgsSingleSymbolRenderer(s)); v.setOpacity(saydam); return v
def kurallar(v, liste):
    kok = QgsRuleBasedRenderer.Rule(None)
    for sart, s in liste: kok.appendChild(QgsRuleBasedRenderer.Rule(s, 0, 0, sart))
    v.setRenderer(QgsRuleBasedRenderer(kok)); return v
def bicim(aile, pt, renk, kalin=False, egik=False, hale=None, hr='#ffffff', ho=.75, aralik=0, satir=1.0):
    f = QFont(aile); f.setItalic(egik); f.setLetterSpacing(QFont.AbsoluteSpacing, aralik)
    if kalin: f.setWeight(QFont.DemiBold)
    t = QgsTextFormat(); t.setFont(f); t.setNamedStyle(('SemiBold' if kalin else 'Medium') + (' Italic' if egik else '') if aile == 'Montserrat' else ('Italic' if egik else 'Regular'))
    t.setSize(pt); t.setSizeUnit(QgsUnitTypes.RenderPoints); t.setColor(QColor(renk)); t.setLineHeight(satir)
    if hale: b = QgsTextBufferSettings(); b.setEnabled(True); b.setSize(hale); b.setSizeUnit(MM); b.setColor(QColor(hr)); b.setOpacity(ho); t.setBuffer(b)
    return t
def yazi(v, alan, t, uzak=.9, oncelik=5, ifade=False, yer='cevre', hepsi=True, konum=None, engel=True, sart=None, sar=None, kay=None):
    s = QgsPalLayerSettings(); s.fieldName = alan; s.isExpression = ifade; s.setFormat(t); s.priority = oncelik; s.distUnits = MM; s.dist = uzak
    if yer == 'cevre': s.placement = QgsPalLayerSettings.OrderedPositionsAroundPoint; s.offsetType = QgsPalLayerSettings.FromSymbolBounds
    elif yer == 'cizgi': s.placement = QgsPalLayerSettings.Curved; s.repeatDistance = 120; s.repeatDistanceUnit = MM; s.lineSettings().setPlacementFlags(QgsLabeling.LinePlacementFlags(QgsLabeling.AboveLine)) if False else None
    elif yer == 'ust': s.placement = QgsPalLayerSettings.OverPoint; s.quadOffset = konum if konum is not None else QgsPalLayerSettings.QuadrantOver
    elif yer == 'alan': s.placement = QgsPalLayerSettings.Horizontal
    if kay: s.offsetUnits = MM; s.dataDefinedProperties().setProperty(QgsPalLayerSettings.OffsetXY, QgsProperty.fromExpression(kay))
    if hepsi: p = s.placementSettings(); p.setOverlapHandling(Qgis.LabelOverlapHandling.AllowOverlapIfRequired); s.setPlacementSettings(p)
    if oncelik and sart: s.dataDefinedProperties().setProperty(QgsPalLayerSettings.Priority, QgsProperty.fromExpression(sart))
    o = s.obstacleSettings(); o.setIsObstacle(engel); s.setObstacleSettings(o)
    v.setLabeling(QgsVectorLayerSimpleLabeling(s)); v.setLabelsEnabled(True); return v

# ---------------------------------------------------------------- ana harita
zemin = QgsRasterLayer(f'{IS}/pafta.tif', 'Kabartma'); assert zemin.isValid(); prj.addMapLayer(zemin, False); zemin.resampleFilter().setZoomedInResampler(QgsCubicRasterResampler())
akar = kurallar(katman('akarsu'), [("buyuk=1", cizgi(SUYU, .55)), ("sinif='stream'", cizgi(SUYU, .2)), ("sinif in ('canal')", cizgi(SUYU, .16))]); akar.setOpacity(.85)
yazi(akar, "case when buyuk=1 and \"ad\" is not null then \"ad\" end", bicim('TP Cormorant 600', 10.5, '#1f5f78', egik=True, hale=.5, ho=.55, aralik=.5), ifade=True, yer='cizgi', hepsi=False, uzak=.5, engel=False)
gol = tek(katman('gol'), dolgu('#5fa9bd', '#3f88a3', .15))
yazi(gol, "case when buyuk=1 and \"ad\" is not null then replace(\"ad\",' Baraj Gölü','\nBaraj Gölü') end", bicim('TP Cormorant 600', 10, '#134c63', egik=True, hale=.5, ho=.6, satir=.8), ifade=True, yer='alan', hepsi=False, oncelik=8)
yol = kurallar(katman('yol'), [("alt='rail'", cift('#4b4540', .32, '#f4efe4', .14, line_style='dash', use_custom_dash='1', customdash='1.1;1.1', customdash_unit='MM')),
    ("sinif='primary'", cift('#8b6a4a', .42, '#fbe7b8', .24)), ("sinif='trunk'", cift('#8b5a35', .6, '#f7cf84', .38)), ("sinif='motorway'", cift('#7d3a1e', .85, '#ef9f52', .55))]); yol.setOpacity(.92)
mah = kurallar(katman('sinir'), [("sinir='yaklasik'", cizgi('255,255,255,225', .26, use_custom_dash='1', customdash='1.5;.9', customdash_unit='MM', capstyle='flat')), ("sinir='osm'", cizgi('120,45,25,180', .16))])
ilce = katman('ilce')
s = QgsFillSymbol.createSimple({'style': 'no', 'outline_color': '255,250,240,200', 'outline_width': '1.5', 'joinstyle': 'round'}); s.appendSymbolLayer(QgsSimpleFillSymbolLayer.create({'style': 'no', 'outline_color': KIZIL, 'outline_width': '0.7', 'joinstyle': 'round'})); tek(ilce, s)
koy = tek(katman('koy'), nokta(KOYU, 1.15, '#ffffff', .22)); yazi(koy, 'ad', bicim('Montserrat', 6.6, KOYU, hale=.42, hr='#fdf9ef', ho=.78), uzak=.45, sart='scale_linear("bina",0,800,3,9)')
TS = nokta(KIZIL, 4.5, '#ffffff', .4); TT = lambda: bicim('Montserrat', 6.6, '#ffffff', kalin=True)
tarn = tek(katman('tarih', 'tarihno', '"no">8'), TS); yazi(tarn, 'to_string("no")', TT(), ifade=True, yer='ust', uzak=0, oncelik=10)
tara = tek(katman('tarih', 'tarihad', '"no">8'), nokta('0,0,0,0', 4.5, '0,0,0,0', 0)); yazi(tara, 'ad', bicim('Montserrat', 7.6, KIZIL, kalin=True, hale=.55, hr='#fdf9ef', ho=.88), uzak=.5, oncelik=10)
zir = tek(katman('zirve', sart="(\"kot\">=2100 and \"ad\" not in ('Kopükgöl Tepesi','Koyunaşağı Zirve','Göllücebaşı Zirve','Gökboyun Zirve','Pilottepe','Toptepe Zirve','Arpalığın Tepesi','Aktaş Tepesi')) or \"ad\" in ('Gülek Boğazı')"), nokta('#4a3a30', 1.7, '#ffffff', .2, 'triangle'))
yazi(zir, "\"ad\" || '\n' || format_number(\"kot\",0,'tr') || ' m'", bicim('Montserrat', 6, '#2f241c', egik=True, hale=.45, hr='#f4efe6', ho=.72, satir=.9), ifade=True, uzak=.4, hepsi=False, oncelik=6)
kom = tek(katman('komsu', sart="\"ad\" in ('Mersin','Çamlıyayla','Karaisalı','Pozantı')"), nokta('#5b534a', 2, '#ffffff', .3, 'square')); yazi(kom, 'ad', bicim('Montserrat', 11, '#4a433b', kalin=True, hale=.6, hr='#f7f2e7', ho=.7, aralik=.4), uzak=1, oncelik=9)
LACI = '#27435c'; hava = tek(katman('havaalani'), dolgu('#d9dccb', '#8e9a8c', .15), .75); pist = tek(katman('pist'), cift('#6b747c', .95, '#f2f4f2', .5, capstyle='flat'))
U = QgsSvgMarkerSymbolLayer('/usr/share/qgis/svg/transport/transport_airport.svg', 2.9); U.setFillColor(QColor('#ffffff')); U.setStrokeColor(QColor('#ffffff')); ucak = nokta(LACI, 4.3, '#ffffff', .35); ucak.appendSymbolLayer(U)
one = kurallar(katman('onemli'), [("tur='hava'", ucak), ("tur='kurum'", nokta(LACI, 1.9, '#ffffff', .28, 'square'))]); yazi(one, 'ad', bicim('Montserrat', 6.6, LACI, kalin=True, hale=.5, hr='#fdf9ef', ho=.85, satir=.9), uzak=.55, oncelik=10)
mcer = tek(katman('merkezcerceve'), QgsFillSymbol.createSimple({'style': 'no', 'outline_color': KOYU, 'outline_width': '0.45'}))
ANA = [mcer, tarn, tara, one, koy, zir, kom, ilce, mah, yol, pist, hava, gol, akar, zemin]

# ---------------------------------------------------------------- şehir merkezi
kagit = tek(katman('merkezcerceve', etiket='kagit'), dolgu('#efe7d6'))
msu = tek(katman('merkezsu'), dolgu('#8fc4d2', '#5fa9bd', .15)); makar = tek(katman('akarsu', etiket='makar'), cizgi('#8fc4d2', .5))
sok = kurallar(katman('sokak'), [("alt='rail'", cizgi('#8a8178', .3, line_style='dash')), ("sinif in ('residential','living_street','unclassified','service','pedestrian','footway','steps','track','path','unknown')", cizgi('#ffffff', .5)), ("sinif in ('tertiary','secondary')", cift('#d8c7a8', 1.15, '#ffffff', .85)), ("sinif in ('primary','trunk','motorway')", cift('#c79a5f', 1.5, '#fbe0a6', 1.15))])
bin = tek(katman('bina'), dolgu('#cdb9a0', '#b39c80', .05)); mmah = tek(katman('sinir', 'mmah', "sinir='osm'"), cizgi('120,45,25,165', .25, use_custom_dash='1', customdash='1.4;.8', customdash_unit='MM', capstyle='flat'))
seh = tek(katman('sehir'), nokta('0,0,0,0', .1, '0,0,0,0', 0)); yazi(seh, 'ad', bicim('Montserrat', 6.4, '#7d5a48', hale=.5, hr='#efe7d6', ho=.8, aralik=.5), yer='ust', hepsi=False, oncelik=3, engel=False)
mtn = tek(katman('tarih', etiket='mtarihno'), nokta(KIZIL, 5, '#ffffff', .4)); KAY = "case when \"no\"=4 then '-1.7,-0.5' when \"no\"=3 then '1.7,0.5' else '0,0' end"; mtn.renderer().symbol().symbolLayer(0).setDataDefinedProperty(QgsSymbolLayer.PropertyOffset, QgsProperty.fromExpression(KAY)); yazi(mtn, 'to_string("no")', bicim('Montserrat', 7.4, '#ffffff', kalin=True), ifade=True, yer='ust', uzak=0, oncelik=10, kay=KAY)
mta = tek(katman('tarih', 'mtarihad', '"no" in (1,2,5,6,7,8)'), nokta('0,0,0,0', 5.4, '0,0,0,0', 0)); yazi(mta, 'ad', bicim('Montserrat', 8, KIZIL, kalin=True, hale=.65, hr='#fdf9ef', ho=.92), uzak=.6, oncelik=10)
yan = []
for no, q, k in ((3, QgsPalLayerSettings.QuadrantRight, '5,1.1'), (4, QgsPalLayerSettings.QuadrantLeft, '-5,-1.1')):                 # yan yana iki yer: adları iki yana
    yan.append(tek(katman('tarih', f'yan{no}', f'"no"={no}'), nokta('0,0,0,0', .1, '0,0,0,0', 0))); yazi(yan[-1], 'ad', bicim('Montserrat', 8, KIZIL, kalin=True, hale=.65, hr='#fdf9ef', ho=.92), yer='ust', konum=q, kay=f"'{k}'", oncelik=10)
MERKEZ = [mtn, *yan, mta, seh, mmah, bin, sok, msu, makar, kagit]
for l in reversed(ANA + MERKEZ): prj.layerTreeRoot().insertLayer(0, l)

# ---------------------------------------------------------------- sayfa
L = QgsPrintLayout(prj); L.initializeDefaults(); L.setName('Tarsus posteri'); prj.layoutManager().addLayout(L); L.pageCollection().page(0).setPageSize(QgsLayoutSize(420, 594)); L.renderContext().setDpi(DPI)
yerles = lambda o, x, y, w, h: (o.attemptMove(QgsLayoutPoint(x, y)), o.attemptResize(QgsLayoutSize(w, h)), L.addLayoutItem(o), o)[-1]
def harita(x, y, w, h, kutu, katmanlar, cerceve=None):
    m = QgsLayoutItemMap(L); yerles(m, x, y, w, h); m.setLayers(katmanlar); m.setCrs(crs); m.setExtent(QgsRectangle(*kutu)); m.setBackgroundEnabled(False)
    if cerceve: m.setFrameEnabled(True); m.setFrameStrokeColor(QColor(cerceve)); m.setFrameStrokeWidth(QgsLayoutMeasurement(.7))
    return m
def metin(t, x, y, w, h, b, hiza=Qt.AlignLeft, dikey=Qt.AlignTop, don=0):
    l = QgsLayoutItemLabel(L); l.setText(t); l.setTextFormat(b); l.setHAlign(hiza); l.setVAlign(dikey); l.setMarginX(0); l.setMarginY(0); yerles(l, x, y, w, h)
    if don: l.setReferencePoint(QgsLayoutItem.Middle); l.setItemRotation(don)
    return l
def kutu(x, y, w, h, s, yuv=0):
    k = QgsLayoutItemShape(L); k.setShapeType(QgsLayoutItemShape.Rectangle); k.setSymbol(s); k.setCornerRadius(QgsLayoutMeasurement(yuv)); return yerles(k, x, y, w, h)
def hat(noktalar, s): p = QgsLayoutItemPolyline(QPolygonF([QPointF(*n) for n in noktalar]), L); p.setSymbol(s); L.addLayoutItem(p); return p
M = lambda pt, r=KOYU, **k: bicim('Montserrat', pt, r, **k); C = lambda pt, r=KOYU, **k: bicim('TP Cormorant 600', pt, r, **k); Z = lambda pt, r=KOYU, a=600, **k: bicim(f'TP Cinzel {a}', pt, r, **k)

ana = harita(0, 0, 420, 594, P['kutu'], ANA)
for t, x, y, w, pt, d, ar, r in (('AKDENİZ', 30, 456, 190, 28, 0, 14, '#e8f6f7'), ('ÇUKUROVA', 305, 462, 106, 19, 0, 6, '#6f6a55'), ('BOLKAR  DAĞLARI', 2, 24, 122, 17, -24, 4, '#5a463b')):
    metin(t, x, y, w, 14, bicim('TP Cinzel 400', pt, r, aralik=ar), Qt.AlignHCenter, Qt.AlignVCenter, d)

metin('Tarsus', 208, 355.5, 24.5, 8, bicim('Montserrat', 15, KOYU, kalin=True, hale=.8, hr='#fdf9ef', ho=.85), Qt.AlignRight, Qt.AlignVCenter)

# başlık
metin('TARSUS', 21, 481, 200, 48, Z(112, MURKEP, aralik=5)); metin('Akdeniz’den Toroslar’a', 24, 530, 190, 17, C(35, MURKEP, egik=True))
hat([(24.5, 551), (190, 551)], cizgi(MURKEP, .35)); metin(f"{P['ilce']['mahalle']} mahalle ve köy   ·   11 tarihî yer   ·   deniz kıyısından yaklaşık 3.500 metreye", 24.5, 555, 200, 6, M(8.6, MURKEP, kalin=True))

# şehir merkezi büyütmesi
MX, MY, MW, MH = 292, 26, *P['merkez']['mm']; pnl = kutu(MX - 3, MY - 12, MW + 6, MH + 75, dolgu('247,242,231,240', '#cdbfa6', .25), 1.5)
metin('ŞEHİR MERKEZİ', MX, MY - 8.5, 80, 7, Z(15, KOYU, aralik=1.2)); metin(f"1 : {P['merkez']['olcek']:,}".replace(',', '.'), MX + 64, MY - 7, 50, 6, M(7, '#6b5f52'), Qt.AlignRight)
mer = harita(MX, MY, MW, MH, P['merkez']['kutu'], MERKEZ, '#8a7a66')
metin('TARİHÎ YERLER', MX, MY + MH + 4.5, 80, 7, Z(12.5, KOYU, aralik=1)); tl = [f for f in katman('tarih', etiket='liste').getFeatures()]; tl.sort(key=lambda f: f['no'])
for i, f in enumerate(tl):
    x, y = MX + (0 if i < 6 else 59), MY + MH + 13 + (i if i < 6 else i - 6) * 8.1; k = QgsLayoutItemShape(L); k.setShapeType(QgsLayoutItemShape.Ellipse); k.setSymbol(dolgu(KIZIL, '#ffffff', .3)); yerles(k, x, y, 5.2, 5.2)
    metin(str(f['no']), x, y, 5.2, 5.2, M(7, '#ffffff', kalin=True), Qt.AlignHCenter, Qt.AlignVCenter); metin(f['ad'], x + 7, y - .6, 52, 4.5, M(7.6, KOYU, kalin=True)); metin(f['alt'], x + 7, y + 2.9, 52, 4.5, C(8.6, '#6b5a4c', egik=True))

# gösterge
GX, GY = 232, 519; gst = kutu(GX - 5, GY - 6, 182, 63, dolgu('247,242,231,236', '#cdbfa6', .25), 1.5); metin('GÖSTERGE', GX, GY - 2, 60, 7, Z(12.5, KOYU, aralik=1))
n = 60
for i in range(n):                                                     # yükseklik şeridi, haritadaki renklerle
    v = 3500 * i / (n - 1); r = R['ramp']; j = max(k for k in range(len(r)) if r[k][0] <= v); j = min(j, len(r) - 2); u = (v - r[j][0]) / (r[j + 1][0] - r[j][0]); a, b = QColor(r[j][1]), QColor(r[j + 1][1])
    c = QColor(*[round(getattr(a, q)() * (1 - u) + getattr(b, q)() * u) for q in ('red', 'green', 'blue')]); kutu(GX + i, GY + 8, n - i, 5, dolgu(c.name()))
for v in (0, 1000, 2000, 3000, 3500): metin(f'{v:,}'.replace(',', '.') + (' m' if v == 3500 else ''), GX + 59 * v / 3500 - 6 + (1.5 if v == 3500 else 0), GY + 13.8, 13, 4, M(6), Qt.AlignHCenter) if v != 3000 else None
metin('Yükseklik', GX + 64.5, GY + 8.6, 30, 4, M(7))
def satir(x, y, ciz, t): ciz(x, y); metin(t, x + 12, y - 2, 55, 4, M(7), dikey=Qt.AlignVCenter)
H = lambda s: lambda x, y: hat([(x, y), (x + 9, y)], s)
def yama(r): return lambda x, y: kutu(x, y - 1.8, 9, 3.6, dolgu(r, '#a89a84', .1))
def isaret(s): 
    def f(x, y): m = QgsLayoutItemMarker(L); m.setSymbol(s); L.addLayoutItem(m); m.setReferencePoint(QgsLayoutItem.Middle); m.attemptMove(QgsLayoutPoint(x + 4.5, y))
    return f
sut = [[(H(cizgi(KIZIL, .7)), 'İlçe sınırı'), (lambda x, y: (yama('#d3a58c')(x, y), hat([(x + .3, y), (x + 8.7, y)], cizgi('#782d19', .25))), 'Mahalle sınırı, şehir'), (lambda x, y: (yama('#aebf86')(x, y), hat([(x + .5, y), (x + 8.9, y)], cizgi('#ffffff', .35, use_custom_dash='1', customdash='1.5;.9', customdash_unit='MM', capstyle='flat'))), 'Köy sınırı, yaklaşık'), (yama(R['orman']), 'Orman'), (yama(R['yerlesim']), 'Yerleşim')],
       [(H(cift('#7d3a1e', .85, '#ef9f52', .55)), 'Otoyol'), (H(cift('#8b5a35', .6, '#f7cf84', .38)), 'Ana yol'), (H(cift('#4b4540', .32, '#f4efe4', .14, line_style='dash', use_custom_dash='1', customdash='1.1;1.1', customdash_unit='MM')), 'Demiryolu'), (H(cizgi(SUYU, .55)), 'Akarsu'), (yama('#5fa9bd'), 'Göl, baraj')],
       [(isaret(nokta(KIZIL, 4, '#ffffff', .35)), 'Tarihî yer'), (isaret(nokta(KOYU, 1.3, '#ffffff', .2)), 'Köy merkezi'), (isaret(nokta('#4a3a30', 2, '#ffffff', .2, 'triangle')), 'Zirve')]]
for x, s in zip((GX, GX + 61, GX + 112), sut):
    for i, (c, t) in enumerate(s): satir(x, GY + 23 + i * 6.3, c, t)
ob = QgsLayoutItemScaleBar(L); ob.setStyle('Single Box'); ob.setLinkedMap(ana); ob.setUnits(QgsUnitTypes.DistanceKilometers); ob.setUnitLabel('km'); ob.setNumberOfSegments(2); ob.setNumberOfSegmentsLeft(0); ob.setUnitsPerSegment(5); ob.setHeight(1.6); ob.setTextFormat(M(7)); ob.setFillColor(QColor(KOYU)); ob.setLineWidth(.15); ob.setBoxContentSpace(0); ob.setLabelBarSpace(1)
L.addLayoutItem(ob); ob.attemptMove(QgsLayoutPoint(GX + 104, GY + 1.5)); metin(f"1 : {P['olcek']:,}".replace(',', '.') + '  (A2)', GX + 104, GY + 12.5, 60, 4, M(7)); 
ok = QPolygonF([QPointF(GX + 110, GY + 51), QPointF(GX + 113.5, GY + 42), QPointF(GX + 117, GY + 51), QPointF(GX + 113.5, GY + 48.7)]); pg = QgsLayoutItemPolygon(ok, L); pg.setSymbol(dolgu(KOYU)); L.addLayoutItem(pg); metin('K', GX + 119, GY + 43.5, 6, 6, Z(12))
metin('Köy sınırları resmî değildir:\nen yakın köy merkezine göre hesaplandı.', GX + 124.5, GY + 43, 50, 9, C(8.4, '#6b5a4c', egik=True, satir=.85))

metin('Yükseklik: Terrain Tiles (Mapzen/Tilezen; SRTM, GMTED, ETOPO1). Arazi örtüsü: © ESA WorldCover 2021, değiştirilmiş\nCopernicus Sentinel verisi içerir (CC BY 4.0). Sınırlar, yollar, sular, binalar, yerler: © OpenStreetMap katkıcıları, Overture Maps (ODbL).\nDenizin renk geçişi temsilîdir. Resmî belge değildir. QGIS ile hazırlandı, Ocak 2027.', 24.5, 577.5, 200, 9, M(5.4, MURKEP, satir=1.05))
kutu(0, 0, 420, 594, QgsFillSymbol.createSimple({'style': 'no', 'outline_color': KAGIT, 'outline_width': '14'}))

ana.setLabelMargin(QgsLayoutMeasurement(9)); [ana.addLabelBlockingItem(k) for k in (pnl, gst)]; ana.refresh(); mer.refresh()
def denetle(m, v):
    """Adı haritaya sığmayan ya da başka yazıya değen yer kaldı mı?"""
    j = QgsMapRendererParallelJob(m.mapSettings(m.extent(), QSizeF(m.rect().width() * DPI / 25.4, m.rect().height() * DPI / 25.4), DPI, True)); j.start(); j.waitForFinished(); e = j.takeLabelingResults().allLabels()
    var = {k.labelText for k in e if k.layerID == v.id() and not k.isUnplaced}; kutular = [(k.labelText, k.labelGeometry) for k in e if not k.isUnplaced and k.layerID not in (tarn.id(), mtn.id())]
    pay = -.25 * m.scale() / 1000                                       # yarım milimden az değme sayılmaz
    return [f['ad'] for f in v.getFeatures() if f['ad'] not in var], [(a, b) for n, (a, g) in enumerate(kutular) for b, h in kutular[:n] if a != b and g.buffer(pay, 2).intersects(h.buffer(pay, 2))]
print('köy adları   eksik / çakışan:', *denetle(ana, koy)); print('tarihî yerler eksik / çakışan:', *denetle(mer, mta))
ex = QgsLayoutExporter(L); CIKTI.parent.mkdir(parents=True, exist_ok=True)
i = QgsLayoutExporter.ImageExportSettings(); i.dpi = DPI; print('png', ex.exportToImage(f'{CIKTI}.png', i))
if DPI >= 300: p = QgsLayoutExporter.PdfExportSettings(); p.dpi = DPI; p.rasterizeWholeImage = False; p.forceVectorOutput = False; p.appendGeoreference = False; p.exportMetadata = False; print('pdf', ex.exportToPdf(f'{CIKTI}.pdf', p))
sys.stdout.flush()
import os; os._exit(0)                                                 # QGIS'in kapanış çökmesini atla
