/** Tanıtım filmi: bütün mahalle ve köylerden geçen uçuş, kare kare. Yalnız geliştirme sunucusunda `?film` ile yüklenir (tools/film/cek.mjs). */
import * as T from 'three';
import type { Mahalle, Yer } from '../shared/contract';
import type { createStage } from './world/index';
import { altToY, latToZ, lonToX } from './world/geo';
import { COMMON, OUT } from './world/glsl';
import { SILUETA, project } from './ui/silueta';

type Stage = Awaited<ReturnType<typeof createStage>>;
interface Durak { id: string; ad: string; tur: 'koy' | 'sehir' | 'tarih'; lon: number; lat: number; rakim?: number | null; no?: number; alt?: string }
interface Kare { x: number; z: number; km: number; az: number; tilt: number; durak: number }
const FPS = 24, ACILIS = 7, KAPANIS = 8;
const yumusak = (a: number, b: number, v: number) => { const t = Math.min(1, Math.max(0, (v - a) / (b - a))); return t * t * (3 - 2 * t); };
/** Gauss yumuşatma: köşeli rotayı süzülen bir uçuşa çevirir. */
function suz(a: Float64Array, sigma: number): Float64Array {
  const s = sigma * FPS, r = Math.ceil(s * 2.6), w = Array.from({ length: 2 * r + 1 }, (_, i) => Math.exp(-0.5 * ((i - r) / s) ** 2)), o = new Float64Array(a.length);
  for (let i = 0; i < a.length; i++) { let t = 0, n = 0; for (let k = -r; k <= r; k++) { const v = a[Math.min(a.length - 1, Math.max(0, i + k))]!; t += v * w[k + r]!; n += w[k + r]!; } o[i] = t / n; }
  return o;
}
function rota(d: Durak[]): Kare[] {
  const X = d.map((p) => lonToX(p.lon)), Z = d.map((p) => latToZ(p.lat)), t = [0], dur: number[] = [];
  const hiz = { koy: 17, sehir: 7, tarih: 4.5 }, bekle = { koy: 0, sehir: 0, tarih: 2.6 };
  d.forEach((p, i) => { dur[i] = bekle[p.tur]; if (i) { const L = Math.hypot(X[i]! - X[i - 1]!, Z[i]! - Z[i - 1]!), h = (hiz[p.tur] + hiz[d[i - 1]!.tur]) / 2; t[i] = t[i - 1]! + dur[i - 1]! + Math.max(p.tur === 'sehir' ? 1.15 : 1.5, L / h); } });
  const n = Math.ceil((t[d.length - 1]! + 4) * FPS), x = new Float64Array(n), z = new Float64Array(n), k = new Float64Array(n), no = new Int32Array(n);
  const uz = { koy: 27, sehir: 13, tarih: 7.5 };
  for (let f = 0, i = 0; f < n; f++) {
    const s = f / FPS; while (i < d.length - 1 && s >= t[i + 1]!) i++;
    const j = Math.min(d.length - 1, i + 1), c = t[i]! + dur[i]!, q = j === i || s <= c ? 0 : (s - c) / (t[j]! - c);
    x[f] = X[i]! + (X[j]! - X[i]!) * q; z[f] = Z[i]! + (Z[j]! - Z[i]!) * q; k[f] = Math.log(uz[d[i]!.tur] + (uz[d[j]!.tur] - uz[d[i]!.tur]) * q); no[f] = q > 0.5 ? j : i;
  }
  const xs = suz(x, 0.8), zs = suz(z, 0.8), ks = suz(k, 1.1), xg = suz(x, 2.6), zg = suz(z, 2.6), az = new Float64Array(n); let son = 0;
  for (let f = 0; f < n; f++) {
    const a = Math.max(0, f - FPS), b = Math.min(n - 1, f + FPS), dx = xg[b]! - xg[a]!, dz = zg[b]! - zg[a]!; let h = Math.atan2(-dx, -dz);
    if (Math.hypot(dx, dz) < 1.5) h = son + 0.004; // dururken yavaşça çevresinde döner
    while (h - son > Math.PI) h -= 2 * Math.PI; while (h - son < -Math.PI) h += 2 * Math.PI;
    son += Math.max(-0.016, Math.min(0.016, h - son)); az[f] = son;
  }
  const as = suz(az, 1.2); return Array.from({ length: n }, (_, f) => ({ x: xs[f]!, z: zs[f]!, km: Math.exp(ks[f]!), az: as[f]!, tilt: 0.1, durak: no[f]! }));
}

/** Camilere kubbe ve minare: yer ve taban gerçek, biçim temsilî. Kiliseler çizilmez. */
async function camiler(stage: Stage): Promise<(km: number) => void> {
  const c = ((await (await fetch('film/cami.json')).json()) as [number, number, number, number, number, number][]).filter((q) => !q[5] && q[3] > 7), m = 0.01;
  const mat = new T.ShaderMaterial({ uniforms: stage.uniforms as unknown as Record<string, T.IUniform>, vertexShader: `varying vec3 vP, vN; attribute vec3 color; varying vec3 vC;
    void main(){ vec4 w = modelMatrix * instanceMatrix * vec4(position, 1.); vP = w.xyz; vC = color; vN = normalize(mat3(modelMatrix * instanceMatrix) * (normal / vec3(dot(instanceMatrix[0].xyz, instanceMatrix[0].xyz), dot(instanceMatrix[1].xyz, instanceMatrix[1].xyz), dot(instanceMatrix[2].xyz, instanceMatrix[2].xyz)))); gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: `${COMMON}\nvarying vec3 vP, vN, vC; void main(){ vec3 n = normalize(vN); vec3 c = vC * (uSunCol * max(dot(n, uSunDir), 0.) * .95 + uSkyAmb * (.95 + .25 * n.y) + uSunCol * .06); gl_FragColor = vec4(haze(c, vP), 1.); ${OUT} }` });
  const boya = (g: T.BufferGeometry, r: number, gg: number, b: number) => { const n = g.getAttribute('position').count, a = new Float32Array(n * 3); for (let i = 0; i < n; i++) a.set([r, gg, b], i * 3); g.setAttribute('color', new T.BufferAttribute(a, 3)); return g; };
  const kubbe = boya(new T.SphereGeometry(1, 28, 12, 0, Math.PI * 2, 0, Math.PI / 2), 0.33, 0.37, 0.4), kasnak = boya(new T.CylinderGeometry(1, 1, 1, 28, 1, true).translate(0, 0.5, 0), 0.6, 0.57, 0.5), pro: [number, number][] = [[1.5, 0], [1.5, 0.16], [1, 0.2], [0.95, 0.62], [1.55, 0.64], [1.55, 0.68], [0.85, 0.69], [0.82, 0.84], [1, 0.845], [0, 1]];
  const min = new T.LatheGeometry(pro.map(([r, y]) => new T.Vector2(r, y)), 14), mn = min.getAttribute('position'), mc = new Float32Array(mn.count * 3); for (let i = 0; i < mn.count; i++) mc.set(mn.getY(i) > 0.845 ? [0.25, 0.29, 0.32] : [0.66, 0.63, 0.56], i * 3); min.setAttribute('color', new T.BufferAttribute(mc, 3)); min.computeVertexNormals();
  const K = new T.InstancedMesh(kubbe, mat, c.length * 5), A = new T.InstancedMesh(kasnak, mat, c.length), M = new T.InstancedMesh(min, mat, c.length); for (const q of [K, A, M]) { q.frustumCulled = false; stage.scene.add(q); }
  const o = new T.Object3D(), koy = (q: T.InstancedMesh, i: number, x: number, y: number, z: number, sx: number, sy: number, sz = sx) => { o.position.set(x, y, z); o.scale.set(sx, sy, sz); o.updateMatrix(); q.setMatrixAt(i, o.matrix); };
  return (km) => {
    const gor = km < 125; for (const q of [K, A, M]) q.visible = gor; if (!gor) return;
    c.forEach(([lon, lat, en, boy, ac], i) => {
      const x = lonToX(lon), z = latToZ(lat), dam = altToY(stage.groundAt(lon, lat) + 3.4 + Math.min(9, Math.sqrt(en * boy) * 0.3)), r = Math.min(boy * 0.34, 9), v = altToY(1), ca = Math.cos(ac), sa = Math.sin(ac);
      koy(A, i, x, dam, z, r * m, 1.8 * v); koy(K, i * 5, x, dam + 1.8 * v, z, r * m, r * 0.86 * v);
      [[1, 1], [1, -1], [-1, 1], [-1, -1]].forEach(([a, b], k) => { const e = (en * 0.36) * a! * m, f = (boy * 0.33) * b! * m, kr = r * 0.3; koy(K, i * 5 + 1 + k, x + ca * e - sa * f, dam, z - (sa * e + ca * f), kr * m, kr * v); });
      const e = (en / 2 + 1) * m, f = (boy / 2 - 1) * m; koy(M, i, x + ca * e - sa * f, altToY(stage.groundAt(lon, lat)), z - (sa * e + ca * f), 1.25 * m, Math.min(34, 20 + boy * 0.5) * v);
    });
    for (const q of [K, A, M]) q.instanceMatrix.needsUpdate = true;
  };
}

export async function film(stage: Stage, katman: { mahalleler: { select(f: unknown): void }; yerler: { object: { visible: boolean } }; tik(dt: number): void }, mah: () => Mahalle[], yer: () => Yer[]) {
  const d = (await (await fetch('data/tur.json')).json()) as Durak[], yol = rota(d), A = ACILIS * FPS, K = KAPANIS * FPS, toplam = A + yol.length + K;
  const r = stage.rig as unknown as { target: { x: number; y: number; z: number }; km: number; az: number; tilt: number; sync(): void }, ilk = yol[0]!, sonk = yol[yol.length - 1]!;
  const genis = { x: lonToX(34.85), z: latToZ(37.03), km: 1120, az: 0, tilt: 0 };
  const kar = (a: typeof genis, b: Kare, q: number): typeof genis => ({ x: a.x + (b.x - a.x) * q, z: a.z + (b.z - a.z) * q, km: Math.exp(Math.log(a.km) + (Math.log(b.km) - Math.log(a.km)) * q), az: a.az + (b.az - a.az) * q, tilt: a.tilt + (b.tilt - a.tilt) * q });
  const W = innerWidth, H = innerHeight, tuval = document.createElement('canvas'), g = tuval.getContext('2d')!, u = H / 1080; tuval.width = W; tuval.height = H;
  await Promise.all(['64px Marcellus', '400 30px "Alegreya Sans"', '700 30px "Alegreya Sans"'].map((f) => document.fonts.load(f, 'ĞÜŞİÖÇğüşıöç')));
  const sil = new Path2D(SILUETA.d.join(' ')), nok = d.map((p) => project([p.lon, p.lat]).split(' ').map(Number) as [number, number]);
  const yaz = (s: string, x: number, y: number, font: string, renk = '#f7f1e1', hiza: CanvasTextAlign = 'left') => { g.font = font; g.textAlign = hiza; g.fillStyle = renk; g.fillText(s, x, y); };
  let secili = -2, gectigi = 0;
  const ustYazi = (f: number, durak: number) => {
    const t = f / FPS, T = toplam / FPS; g.shadowColor = 'rgba(3,14,20,.85)'; g.shadowBlur = 18 * u;
    const ac = yumusak(0.5, 1.6, t) * (1 - yumusak(ACILIS - 2.6, ACILIS - 1.4, t)), kp = yumusak(T - KAPANIS + 2.2, T - KAPANIS + 3.6, t) * (1 - yumusak(T - 0.9, T - 0.1, t));
    if (ac > 0) { g.globalAlpha = ac; yaz('Tarsus', W / 2, H * 0.47, `${150 * u}px Marcellus`, '#f7f1e1', 'center'); yaz('180 mahalle ve köy, tek uçuş', W / 2, H * 0.47 + 66 * u, `400 ${40 * u}px "Alegreya Sans"`, '#ffc061', 'center'); }
    if (kp > 0) {
      g.globalAlpha = kp * 0.55; g.shadowBlur = 0; g.fillStyle = '#05111a'; g.fillRect(0, 0, W, H); g.globalAlpha = kp;
      yaz('Tarsus', W / 2, H * 0.4, `${120 * u}px Marcellus`, '#f7f1e1', 'center');
      ['Uydu görüntüsü: EOxCloudless 2016 (EOX, değiştirilmiş Copernicus Sentinel verisi), CC BY 4.0', 'Yerler ve şehir sınırları: © OpenStreetMap katkıcıları, Overture Maps   ·   Yükseklik: AWS Terrain Tiles', 'Köy sınırları yaklaşıktır, resmî değildir. Bina ve cami çizimleri, yükseklikler ve ince zemin dokusu temsilîdir.', 'Harita motoru: España viva (ManuFrauca, MIT)'].forEach((s, i) => yaz(s, W / 2, H * 0.52 + i * 38 * u, `400 ${25 * u}px "Alegreya Sans"`, '#cfdcdc', 'center'));
    }
    const on = yumusak(ACILIS - 0.6, ACILIS + 0.4, t) * (1 - yumusak(T - KAPANIS, T - KAPANIS + 1, t)); if (on <= 0) return;
    g.globalAlpha = on; g.shadowBlur = 0; const pr = g.createLinearGradient(0, H * 0.7, 0, H); pr.addColorStop(0, 'rgba(4,15,22,0)'); pr.addColorStop(1, 'rgba(4,15,22,.62)'); g.fillStyle = pr; g.fillRect(0, H * 0.7, W, H * 0.3); g.shadowBlur = 14 * u;
    const p = d[durak]!, tar = p.tur === 'tarih'; if (tar) isaret(p, on * yumusak(0, 0.5, (f - gectigi) / FPS));
    const x = 74 * u, y = H - 104 * u, gir = yumusak(0, 0.3, (f - gectigi) / FPS); g.globalAlpha = on * gir; g.shadowColor = 'rgba(3,14,20,.85)'; g.shadowBlur = 14 * u;
    g.fillStyle = tar ? '#ffc061' : '#82e6ee'; g.fillRect(x, y - 62 * u, 5 * u, 112 * u);
    yaz(p.ad, x + 26 * u + (1 - gir) * 14 * u, y, `${(tar ? 78 : 70) * u}px Marcellus`);
    yaz(tar ? p.alt! : `${p.tur === 'koy' ? 'Köy' : 'Mahalle'}${p.rakim != null ? ` · ${p.rakim} m` : ''}`, x + 28 * u, y + 42 * u, `400 ${31 * u}px "Alegreya Sans"`, tar ? '#ffc061' : '#cfe6e6');
    // Küçük harita: geçilen yerler yanar
    g.globalAlpha = on; g.shadowBlur = 8 * u; g.save(); const o = (250 * u) / 404; g.translate(W - 289 * o - 56 * u, H - 404 * o - 92 * u); g.scale(o, o);
    g.fillStyle = 'rgba(5,17,24,.5)'; g.fill(sil); g.lineWidth = 2.2; g.strokeStyle = 'rgba(247,241,225,.75)'; g.stroke(sil); g.shadowBlur = 0;
    nok.forEach((n, i) => { if (i > durak) return; g.beginPath(); g.arc(n[0], n[1], i === durak ? 9 : 3, 0, 7); g.fillStyle = d[i]!.tur === 'tarih' || i === durak ? '#ffc061' : '#82e6ee'; g.fill(); }); g.restore();
    const no = [...d.slice(0, durak + 1)].reverse().find((q) => q.no)?.no ?? 0; yaz(`${no} / 180`, W - 56 * u, H - 50 * u, `400 ${30 * u}px "Alegreya Sans"`, '#f7f1e1', 'right');
  };
  const cami = await camiler(stage), v3 = new T.Vector3();
  const isaret = (p: Durak, gir: number) => {
    stage.onGround(p.lon, p.lat, 14, v3).project(stage.camera); if (v3.z > 1) return; const x = (v3.x / 2 + 0.5) * W, y = (0.5 - v3.y / 2) * H, h = 150 * u * gir; if (x < 0 || x > W || y < 40 || y > H) return;
    g.save(); g.globalAlpha = gir; g.shadowColor = 'rgba(3,14,20,.9)'; g.shadowBlur = 10 * u; g.strokeStyle = '#ffc061'; g.lineWidth = 3 * u; g.beginPath(); g.ellipse(x, y, 30 * u, 13 * u, 0, 0, 7); g.stroke(); g.beginPath(); g.moveTo(x, y); g.lineTo(x, y - h); g.stroke();
    g.fillStyle = '#ffc061'; g.beginPath(); g.arc(x, y, 5 * u, 0, 7); g.fill(); yaz(p.ad, x, y - h - 14 * u, `${34 * u}px Marcellus`, '#fff3da', 'center'); g.restore();
  };
  const bekle = () => new Promise<void>((c) => { const m = new MessageChannel(); m.port1.onmessage = () => c(); m.port2.postMessage(0); });
  const kur = (f: number): number => {
    const q = f < A ? yumusak(2.2, ACILIS, f / FPS) : f >= A + yol.length ? 1 - yumusak(0, KAPANIS - 2, (f - A - yol.length) / FPS) : 1, i = Math.min(yol.length - 1, Math.max(0, f - A)), k = f < A ? ilk : f >= A + yol.length ? sonk : yol[i]!;
    const c = q < 1 ? kar(genis, k, q) : k; r.target.x = c.x; r.target.z = c.z; r.km = c.km; r.az = c.az; r.tilt = c.tilt; r.sync();
    // Gün film boyunca ilerler: sabah ışığından ikindiye. Kış güneşi alçaktır, gölgeler uzun ve ışık sıcak kalır.
    stage.clock = () => new Date(Date.UTC(2027, 0, 1, 5, 50) + (f / toplam) * 7.6 * 3600e3); return k.durak;
  };
  const b = { toplam, fps: FPS, sure: toplam / FPS, durak: d.length, hazir: () => mah().length > 0 && yer().length > 0,
    /** f. kareyi çizer ve JPEG olarak döndürür. `atla`: önceki kare çizilmediyse kamera ve ışık önce yerine oturtulur. */
    async kare(f: number, atla = false): Promise<string> {
      const s = kur(f); if (s !== secili) { if (secili >= 0) gectigi = f; secili = s; const m = mah().find((x) => x.code === d[s]!.id); katman.mahalleler.select(m ? { kind: 'nokta', data: { mahalle: m } } : null); }
      const c = stage.camera, yerlestir = async (tur: number) => { for (let i = 0, bos = 0; i < tur && bos < 2; i++) { stage.terrain.update(c, null); if (stage.terrain.stats().queue) { bos = 0; await new Promise((q) => setTimeout(q, 12)); } else { bos++; await bekle(); } } };
      if (atla) { gectigi = f - FPS; for (let i = 0; i < 4; i++) { stage.frame(0.6); katman.tik(0.6); await yerlestir(1500); } await new Promise((q) => setTimeout(q, 500)); }
      else await yerlestir(400);
      katman.tik(1 / FPS); katman.yerler.object.visible = f / FPS > ACILIS - 1.2 && f < A + yol.length + FPS; cami(r.km); stage.frame(1 / FPS); g.globalAlpha = 1; g.shadowBlur = 0; g.drawImage(stage.renderer.domElement, 0, 0, W, H); ustYazi(f, s); g.globalAlpha = 1;
      return tuval.toDataURL('image/jpeg', 0.95).slice(23);
    },
    zaman: () => yol.map((k, i) => [i + A, k.durak] as const).filter(([, s], i, a) => !i || a[i - 1]![1] !== s).map(([f, s]) => [f, d[s]!.ad] as const) };
  (window as unknown as { film: typeof b }).film = b;
}
