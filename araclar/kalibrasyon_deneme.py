# Geriye dönük test kayıtları üzerinde yayılım kalibrasyonu denemesi: kış 1 (2024-25) ile ayar, kış 2 (2025-26) ile test.
# Çalıştır: python3 araclar/kalibrasyon_deneme.py (depo kökünden)
import json, math, sys
sys.path.insert(0,'.')
from erken_uyari.dogrulama import duzeltme_uygula
K=[json.loads(l) for l in open('veri/dogrulama/geriye_test_kayitlar.jsonl')]
K=[k for k in K if k['olcum_c'] is not None]
K=duzeltme_uygula(K)
Phi=lambda z:0.5*(1+math.erf(z/math.sqrt(2)))
def dagilim(k,a,s):
    d=k.get('duzeltme_c') or 0.0
    m=sorted(u-d for u in k['uyeler']); med=m[len(m)//2]
    return [med+a*(x-med) for x in m], s
def P(x,s,esik): return sum(Phi((esik-xi)/s) for xi in x)/len(x)
def ceyrek(x,s,q):
    lo,hi=-30,40
    for _ in range(40):
        mid=(lo+hi)/2
        if P(x,s,mid)<q: lo=mid
        else: hi=mid
    return mid
def olc(Ks,a,s,esikP=0.5):
    br=0;kap=0;r={}
    for e in (2,0):
        r[e]=[0,0,0]
    for k in Ks:
        x,s_=dagilim(k,a,s); o=k['olcum_c']
        lo,hi=ceyrek(x,s_,0.1),ceyrek(x,s_,0.9); kap+=lo<=o<=hi
        for e in (2,0):
            p=P(x,s_,e); g=o<=e; br+=(p-g)**2
            r[e][0]+=g; r[e][1]+=g and p>=esikP; r[e][2]+=(not g) and p>=esikP
    return br/len(Ks)/2, kap/len(Ks), r
k1=[k for k in K if k['gece']<'2025-06']; k2=[k for k in K if k['gece']>'2025-06']
print('egitim',len(k1),'test',len(k2))
en=None
for a in (1,1.5,2,2.5,3):
    for s in (0.3,0.6,0.9,1.2,1.5):
        b,_,_=olc(k1,a,s)
        if en is None or b<en[0]: en=(b,a,s)
print('en iyi (kış 1):',en)
for ad,(a,s) in {'ham-düzeltilmiş (a=1,s=0.05)':(1,0.05),'kalibre':(en[1],en[2])}.items():
    for P_ in (0.5,0.3,0.2):
        b,kap,r=olc(k2,a,s,P_)
        f=lambda e: f"yakalanan {r[e][1]}/{r[e][0]} yanlış alarm {r[e][2]} (YA oranı %{round(100*r[e][2]/max(1,r[e][1]+r[e][2]))})"
        print(f"KIŞ 2 {ad} eşik %{int(P_*100)}: brier {b:.3f} kapsama %{round(100*kap)} | ≤0 {f(0)} | ≤2 {f(2)}")
