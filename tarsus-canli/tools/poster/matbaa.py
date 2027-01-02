# /// script
# requires-python = ">=3.11"
# dependencies = ["pypdf"]
# ///
"""A2 posterin çevresine 3 mm taşma payı ekler (matbaa için); kesim yeri TrimBox ile işaretlidir.
Kullanım: python matbaa.py <poster.pdf> <çıktı.pdf>     girdiyi önce `pdftocairo -pdf` ile temizle"""
import sys
from pypdf import PdfReader, PdfWriter, Transformation, PageObject
from pypdf.generic import RectangleObject, StreamObject, NameObject
mm=72/25.4; p=3*mm; k=PdfReader(sys.argv[1]).pages[0]; w,h=420*mm,594*mm; W,H=w+2*p,h+2*p
y=PageObject.create_blank_page(width=W,height=H); z=StreamObject(); z.set_data(f"q {247/255:.5f} {242/255:.5f} {231/255:.5f} rg 0 0 {W:.3f} {H:.3f} re f Q\n".encode()); o=PdfWriter(); s=o.add_page(y); s[NameObject('/Contents')]=o._add_object(z)
bw,bh=float(k.mediabox.width),float(k.mediabox.height); s.merge_transformed_page(k,Transformation().scale(w/bw,h/bh).translate(p,p))
r=p+5*mm; u=StreamObject(); u.set_data((f"q {247/255:.5f} {242/255:.5f} {231/255:.5f} rg 0 0 {W:.3f} {r:.3f} re 0 {H-r:.3f} {W:.3f} {r:.3f} re 0 0 {r:.3f} {H:.3f} re {W-r:.3f} 0 {r:.3f} {H:.3f} re f Q\n").encode())   # kenar çerçevesi en üste
ust=PageObject.create_blank_page(width=W,height=H); ust[NameObject('/Contents')]=u; s.merge_page(ust)
for kutu in ('mediabox','cropbox','bleedbox'): setattr(s,kutu,RectangleObject((0,0,W,H)))
for kutu in ('trimbox','artbox'): setattr(s,kutu,RectangleObject((p,p,p+w,p+h)))
o.add_metadata({'/Title':'Tarsus poster haritasi, A2, 3 mm tasma payli'}); o.write(sys.argv[2])
