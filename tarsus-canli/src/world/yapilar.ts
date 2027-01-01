import * as T from 'three';
import { altToY, latToZ, lonToX, U } from './geo';
import { COMMON, OUT } from './glsl';

/** public/geo/yapilar.json + yapilar.bin: bina başına 10 bayt (tools/bake/mahalle.py). */
interface Dizin { kutu: [number, number, number, number]; bayt: number; toplam: number; hucreler: [lon: number, lat: number, ilk: number, adet: number][] }
interface Hucre { x: number; z: number; ilk: number; adet: number; mesh: T.Mesh<T.InstancedBufferGeometry, T.ShaderMaterial> | null; olculen: number; son: number }

const YAKIN = 125, HUCRE_R = 15;
const VERT = /* glsl */ `
${COMMON}
attribute vec3 yer; attribute vec4 olcu; // olcu: en, boy, açı, yükseklik
varying vec3 vP, vN; varying vec4 vK; varying vec2 vM;
void main(){
  float k = 1. - smoothstep(78., 118., uCamKm);
  if (k < .01) { gl_Position = vec4(2., 2., 2., 1.); return; }
  float c = cos(olcu.z), s = sin(olcu.z);
  vec3 p = position * vec3(olcu.x, olcu.w * k, olcu.y);
  // açı doğudan kuzeye; sahnede kuzey -z
  p.xz = vec2(c * p.x + s * p.z, -s * p.x + c * p.z);
  vN = vec3(c * normal.x + s * normal.z, normal.y, -s * normal.x + c * normal.z);
  float h = fract(sin(dot(yer.xz, vec2(12.9898, 78.233))) * 43758.5453);
  vK = vec4(h, position.y, uv);
  vM = uv * vec2(abs(normal.x) > .5 ? olcu.y : olcu.x, olcu.w / 1.4) * 100.; // duvarda metre
  vP = yer + p; vP.y -= (1. - position.y) * .05;
  gl_Position = projectionMatrix * viewMatrix * vec4(vP, 1.);
}`;
const FRAG = /* glsl */ `
${COMMON}
varying vec3 vP, vN; varying vec4 vK; varying vec2 vM;
void main(){
  float h = vK.x;
  vec3 cati = h < .30 ? vec3(.30, .125, .075) : h < .62 ? vec3(.40, .385, .36) : h < .80 ? vec3(.47, .43, .37) : h < .9 ? vec3(.34, .19, .13) : vec3(.27, .29, .31);
  vec3 duvar = mix(vec3(.62, .56, .47), vec3(.50, .47, .43), fract(h * 7.)); duvar = mix(duvar, vec3(.60, .47, .36), step(.82, fract(h * 17.)));
  vec3 n = normalize(vN); float yan = step(n.y, .5);
  // Pencereler: 3 m kat, 3,1 m ara; uzakta titremesin diye ortalamaya erir
  vec2 g = vM / vec2(3.1, 3.), f = fract(g); float ince = 1. - smoothstep(.25, .7, max(fwidth(g.x), fwidth(g.y)));
  float pen = step(.27, f.x) * step(f.x, .73) * step(.3, f.y) * step(f.y, .8); pen = mix(.23, pen, ince) * yan * step(3., vM.y / max(vK.y, .01));
  float oda = fract(sin(dot(floor(g) + h * 91., vec2(12.9898, 78.233))) * 43758.5453);
  vec3 alb = mix(cati * (.85 + .3 * fract(h * 13.)), duvar * mix(.62, 1., smoothstep(0., .35, vK.y)), yan);
  float kenar = (1. - yan) * (1. - smoothstep(.03, .07, min(min(vK.z, 1. - vK.z), min(vK.w, 1. - vK.w)))); alb = mix(alb, alb * 1.25, kenar);
  alb = mix(alb, vec3(.07, .09, .11), pen * .8);
  vec3 c = alb * (uSunCol * max(dot(n, uSunDir), 0.) * .95 + uSkyAmb * (.95 + .25 * n.y) + uSunCol * .07 * yan);
  c += pen * ince * mix(uHaze, uZenith, .4) * .10 * (.5 + oda);
  float gece = 1. - smoothstep(-.02, .45, uDay);
  c += vec3(1., .62, .26) * mix(.25, step(.55, oda), ince) * pen * .9 * gece;
  gl_FragColor = vec4(haze(c, vP), 1.);
  ${OUT}
}`;

/** İlçedeki binalar: taban izi OpenStreetMap ve açık veri, yükseklik veride yok (temsilî). Yalnız yakın bakışta, hücre hücre çizilir. */
export class Yapilar {
  readonly group = new T.Group();
  private dizin: Dizin | null = null; private veri: DataView | null = null; private hucreler: Hucre[] = [];
  private istendi = 0; private mat: T.ShaderMaterial; private kutu = new T.BoxGeometry(1, 1, 1).translate(0, 0.5, 0); private saat = 0;
  constructor(private d: { uniforms: Record<string, T.IUniform>; groundXZ(x: number, z: number): number }) {
    this.mat = new T.ShaderMaterial({ uniforms: d.uniforms, vertexShader: VERT, fragmentShader: FRAG }); this.group.visible = false;
  }
  private async getir() {
    const [j, b] = await Promise.all([fetch('geo/yapilar.json').then((r) => { if (!r.ok) throw new Error(String(r.status)); return r.json() as Promise<Dizin>; }), fetch('geo/yapilar.bin').then((r) => { if (!r.ok) throw new Error(String(r.status)); return r.arrayBuffer(); })]);
    this.veri = new DataView(b); this.hucreler = j.hucreler.map(([lon, lat, ilk, adet]) => ({ x: lonToX(lon), z: latToZ(lat), ilk, adet, mesh: null, olculen: 0, son: -1 })); this.dizin = j;
  }
  private kur(h: Hucre) {
    const { kutu: [w, s, e, n], bayt } = this.dizin!, v = this.veri!, yer = new Float32Array(h.adet * 3), olcu = new Float32Array(h.adet * 4);
    for (let i = 0; i < h.adet; i++) {
      const o = (h.ilk + i) * bayt, a = v.getUint16(o + 4, true) / 10, b = v.getUint16(o + 6, true) / 10, m = v.getUint8(o + 9) / 2;
      yer[i * 3] = lonToX(w + (v.getUint16(o, true) / 65535) * (e - w)); yer[i * 3 + 2] = latToZ(s + (v.getUint16(o + 2, true) / 65535) * (n - s));
      olcu[i * 4] = (a / 1000) * U; olcu[i * 4 + 1] = (b / 1000) * U; olcu[i * 4 + 2] = (v.getUint8(o + 8) / 255) * Math.PI;
      // Yükseklik verisi yoksa taban alanından temsilî bir değer
      olcu[i * 4 + 3] = altToY(m || 3.4 + Math.min(9, Math.sqrt(a * b) * 0.3));
    }
    const g = new T.InstancedBufferGeometry(); g.index = this.kutu.index; for (const k of ['position', 'normal', 'uv'] as const) g.setAttribute(k, this.kutu.getAttribute(k));
    g.setAttribute('yer', new T.InstancedBufferAttribute(yer, 3)); g.setAttribute('olcu', new T.InstancedBufferAttribute(olcu, 4)); g.instanceCount = h.adet;
    h.mesh = new T.Mesh(g, this.mat); h.mesh.frustumCulled = false; h.olculen = 0; this.group.add(h.mesh); this.oturt(h, h.adet);
  }
  /** Binaları zemine oturtur; arazi inceldikçe yinelenir. */
  private oturt(h: Hucre, butce: number) {
    const a = h.mesh!.geometry.getAttribute('yer') as T.InstancedBufferAttribute, son = Math.min(h.adet, h.olculen + butce);
    for (let i = h.olculen; i < son; i++) a.setY(i, altToY(this.d.groundXZ(a.getX(i), a.getZ(i))));
    a.needsUpdate = true; h.olculen = son >= h.adet ? 0 : son; if (!h.olculen) h.son = this.saat;
  }
  tick(dt: number, hedef: T.Vector3, km: number) {
    this.saat += dt; this.group.visible = km < YAKIN && !!this.dizin;
    if (km < 190 && !this.dizin && this.saat >= this.istendi) { this.istendi = this.saat + 45; void this.getir().catch((e) => console.warn('Binalar gelmedi:', String(e))); }
    if (!this.group.visible) return;
    const r = Math.min(95, km * 1.25) + HUCRE_R; let yeni = 2, butce = 1500;
    for (const h of this.hucreler) {
      const uzak = Math.hypot(h.x - hedef.x, h.z - hedef.z);
      if (uzak > r * 1.6 && h.mesh) { this.group.remove(h.mesh); for (const k of ['position', 'normal', 'uv']) h.mesh.geometry.deleteAttribute(k); h.mesh.geometry.setIndex(null); h.mesh.geometry.dispose(); h.mesh = null; continue; }
      if (uzak < r && !h.mesh && yeni > 0) { yeni--; this.kur(h); }
      if (h.mesh) { h.mesh.visible = uzak < r * 1.15; if (butce > 0 && h.mesh.visible && (h.olculen || this.saat - h.son > 1.6)) { const n = Math.min(butce, h.adet); butce -= n; this.oturt(h, n); } }
    }
  }
}
