import { bitmap } from './bitmap';
import * as T from 'three';
import { altToY, BOX, EXAG, tileSize, tileX, tileZ, U } from './geo';
import { COMMON, OUT } from './glsl';
import type { HeightReq, HeightRes } from './height.worker';

const N = 64, MINZ = 8, LOCAL_IMG = 14, MAXH = 12, FINE = 4;

export interface Manifest { img: Record<string, string[]>; h: Record<string, string[]> }

interface Tile {
  z: number; x: number; y: number; key: string; size: number; cx: number; cz: number;
  mesh: T.Mesh<T.BufferGeometry, T.ShaderMaterial> | null;
  grid: Float32Array | null; /** Yalnız en ince yükseklik karosunda: torunlar ayrıntıyı buradan alır. */ fine: Float32Array | null; img: T.Texture | null; shade: T.Texture | null;
  state: 'idle' | 'loading' | 'ready'; gain?: boolean; used: number; born: number; maxY: number;
  parent: Tile | null; kids: Tile[] | null;
}

const VERT = /* glsl */ `
varying vec3 vP; varying vec2 vUv;
void main(){ vUv = uv; vec4 w = modelMatrix * vec4(position, 1.); vP = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`;

const FRAG = /* glsl */ `
${COMMON}
varying vec3 vP; varying vec2 vUv;
uniform sampler2D uImg, uPrev, uBase, uShade, uMask, uNight, uBiome, uClouds, uRain, uSnow, uRelief;
uniform vec4 uPrevUv, uBaseUv, uShadeUv; // xy desplazamiento, zw escala
uniform float uOwn, uMatch, uFade, uBiomeOn, uCloudOn, uRainOn, uSnowOn, uCloudY, uShadowQ, uTexKm;
uniform vec3 uLut[14];
float dec(float v){ v = v * 2. - 1.; return sign(v) * v * v * 1.5; }

vec3 biomeAt(vec2 g, out float w){
  vec2 s = vec2(textureSize(uBiome, 0)), p = g * s - .5, f = fract(p); ivec2 i = ivec2(floor(p));
  vec3 c = vec3(0.); w = 0.;
  for (int k = 0; k < 4; k++){
    ivec2 o = ivec2(k & 1, k >> 1); int b = int(texelFetch(uBiome, i + o, 0).r * 255. + .5);
    float q = (o.x == 1 ? f.x : 1. - f.x) * (o.y == 1 ? f.y : 1. - f.y);
    if (b > 0 && b < 14){ c += uLut[b] * q; w += q; }
  }
  if (w > 0.) c /= w;
  return c;
}
/** El color de la ortofoto del IGN se ajusta al tono medio del satélite para que no se note el cambio. */
vec3 matched(sampler2D t, vec2 uv, vec3 baseLow){
  vec3 c = texture(t, uv).rgb;
  vec3 low = textureLod(t, uv, 5.).rgb;
  float blank = smoothstep(.93, .985, min(c.r, min(c.g, c.b))) * smoothstep(.9, .97, min(low.r, min(low.g, low.b)));
  vec3 k = clamp((baseLow + .015) / (low + .015), .45, 2.2);
  return mix(c * mix(vec3(1.), k, .7), baseLow, blank);
}
float waves(vec2 p, float t){
  return texture(uNoise, p * .9 + vec2(t, t * .6)).r + texture(uNoise, p * 1.7 - vec2(t * .8, -t * .5)).g;
}
void main(){
  vec2 g = boxUv(vP.xz); float box = inBox(g);
  vec4 mask = texture(uMask, g);
  vec4 sh = texture(uShade, uShadeUv.xy + vUv * uShadeUv.zw);
  vec2 slope = vec2(dec(sh.r), dec(sh.g));

  // --- Color del suelo
  vec3 alb;
  vec2 bUv = uBaseUv.xy + vUv * uBaseUv.zw;
  if (uMatch > .5){
    vec3 low = textureLod(uBase, bUv, 1.).rgb;
    vec3 prev = texture(uPrev, uPrevUv.xy + vUv * uPrevUv.zw).rgb;
    alb = mix(uMatch > 1.5 ? matched(uPrev, uPrevUv.xy + vUv * uPrevUv.zw, low) : prev, matched(uImg, vUv, low), uFade);
    alb *= 1. - .34 * smoothstep(.22, .62, dot(alb, vec3(.3, .6, .1))); // açık renkli şehir zemini patlamasın
  } else {
    alb = texture(uPrev, uPrevUv.xy + vUv * uPrevUv.zw).rgb;
    if (uOwn > .5) alb = mix(alb, texture(uImg, vUv).rgb, uFade);
  }
  float lum0 = dot(alb, vec3(.3, .6, .1));
  // grano fino cuando la imagen ya no da más de sí
  float grain = texture(uNoise, vP.xz * .9).a - .5;
  alb *= 1. + grain * .22 * smoothstep(120., 20., uCamKm) * step(uMatch, .5);

  // --- Costa: máscara global + nivel cero local
  float land = mask.r; float edge = smoothstep(.02, .3, land) * (1. - smoothstep(.7, .98, land));
  float water = mix(1. - smoothstep(.4, .6, land), smoothstep(.35, .65, sh.b), edge);
  water = mix(1., water, box);

  // --- Biomas
  float bw; vec3 bc = biomeAt(g, bw);
  if (uBiomeOn > .001) alb = mix(alb, bc * bc * (.62 + 1.1 * smoothstep(.02, .3, lum0)) * .9, uBiomeOn * bw * .82);

  // --- Nieve medida por satélite, más la que pide la pendiente
  float elev = vP.y / ${(EXAG * U).toFixed(2)}; // km
  float sn = texture(uSnow, g).r * uSnowOn * box;
  float snow = smoothstep(.16, .5, sn + (texture(uNoise, vP.xz * .11).g - .5) * .34 - length(slope) * .28) * smoothstep(.55, 1.05, elev);
  alb = mix(alb, vec3(.6, .66, .74), snow * .93);

  // Los vecinos se apagan un poco para que Tarsus destaque sin recortarlo
  float es = mask.g;
  vec3 gray = vec3(dot(alb, vec3(.35, .5, .15)));
  alb = mix(alb, mix(alb, gray, .5) * .72, (1. - es) * (1. - water) * .85);

  // algo más de color y contraste que la foto en bruto
  float l1 = dot(alb, vec3(.3, .59, .11)); alb = max(mix(vec3(l1), alb, 1.22), 0.); alb *= mix(.74, 1.02, smoothstep(.02, .42, l1));
  // --- Luz
  float boost = mix(1., 1.35, smoothstep(40., 900., uCamKm));
  vec3 Nn = normalize(vec3(-slope.x * ${EXAG.toFixed(2)} * boost, 1., -slope.y * ${EXAG.toFixed(2)} * boost));
  float ndl = max(dot(Nn, uSunDir), 0.);
  // sombras largas del relieve al amanecer y al atardecer
  float shadow = 1.;
  if (uShadowQ > .5 && uDay > .02 && uSunDir.y < .75){
    float st = mix(.5, 3.2, smoothstep(30., 700., uCamKm)); vec3 q = vP; q.y += .7;
    for (int i = 0; i < 8; i++){
      q += uSunDir * st; st *= 1.5;
      float h = texture(uRelief, boxUv(q.xz)).r;
      shadow = min(shadow, 1. - smoothstep(0., 2.2 + float(i) * .9, h - q.y));
    }
    shadow = mix(1., shadow, box);
  }
  // sombra de las bulut reales
  float cs = 0.;
  if (uCloudOn > .01){
    vec2 cg = boxUv(vP.xz + uSunDir.xz / max(uSunDir.y, .25) * uCloudY);
    cs = texture(uClouds, cg).r * uCloudOn * inBox(cg);
  }
  float ao = clamp(1. - (sh.a - .502) * 1.5, .62, 1.18);
  vec3 sunL = uSunCol * ndl * shadow * (1. - cs * .62);
  vec3 amb = uSkyAmb * (.62 + .38 * Nn.y) * ao;
  vec3 bounce = uSunCol * .05 * (1. - Nn.y);
  vec3 col = alb * (sunL + amb + bounce);

  // --- Luces de yer
  float nl = texture(uNight, g).r * box;
  float tex = mix(1., .35 + 2.6 * smoothstep(.02, .3, lum0), smoothstep(260., 40., uCamKm));
  float nightK = 1. - smoothstep(-.02, .45, uDay);
  col += (vec3(1., .52, .2) * pow(nl, 1.6) * .55 + vec3(1., .78, .48) * pow(nl, 3.6) * .7) * tex * nightK * (1. - cs * .35) * mix(.16, 1., smoothstep(25., 420., uCamKm)); // la foto nocturna es basta: de cerca quemaría la yer entera

  // --- Mar
  if (water > .003){
    float shal = mask.b * box;
    const vec3 abyss = vec3(.004, .02, .05), ocean = vec3(.007, .043, .088), shelf = vec3(.014, .092, .128), turq = vec3(.06, .25, .25);
    float big = texture(uNoise, vP.xz * .0019 + uTime * .0002).r;
    // profundidad real: 1 en la orilla, 0 a 4000 m
    float dep = pow(1. - shal, 2.) * 4000.;
    vec3 wc = mix(abyss, ocean, exp(-dep / 1500.));
    wc = mix(wc, shelf, exp(-dep / 105.) * .8);
    wc = mix(wc, turq, exp(-dep / 13.) * .5);
    wc *= .82 + .36 * big;
    float sc = 1. / mix(3.2, 210., smoothstep(8., 1000., uCamKm)); float e = .012, t = uTime * .0045;
    float wa = mix(.9, .3, smoothstep(200., 1000., uCamKm));
    vec2 wp = vP.xz * sc; float w0 = waves(wp, t);
    vec2 dw = vec2(waves(wp + vec2(e, 0.), t) - w0, waves(wp + vec2(0., e), t) - w0);
    vec3 Nw = normalize(vec3(-dw.x, 1. / wa, -dw.y));
    vec3 V = normalize(cameraPosition - vP), H = normalize(V + uSunDir);
    float fr = .02 + .98 * pow(1. - max(dot(V, Nw), 0.), 5.);
    float gl = pow(max(dot(Nw, H), 0.), 240.) * 5. + pow(max(dot(Nw, H), 0.), 28.) * .1;
    vec3 sky = mix(uHaze, uZenith, .55);
    vec3 lit = wc * (uSunCol * max(uSunDir.y, 0.) * (1. - cs * .5) + uSkyAmb * 1.15);
    vec3 sea = mix(lit, sky, fr * .8) + uSunCol * gl * mix(.05, 1., uDay) * (1. - cs);
    float foam = smoothstep(.965, 1., shal) * smoothstep(.5, .78, texture(uNoise, vP.xz * 1.6 + uTime * .01).r * .6 + texture(uNoise, vP.zx * .37 - uTime * .006).r * .4) * smoothstep(60., 12., uCamKm);
    sea += foam * .2 * (uSunCol * max(uSunDir.y, 0.) + uSkyAmb);
    sea += vec3(1., .6, .26) * textureLod(uNight, g, 3.5).r * .12 * nightK * box;
    col = mix(col, sea, water);
  }
  // --- Lluvia: el suelo se moja y se enfría
  if (uRainOn > .01){
    float r = (textureLod(uRain, g, 0.).r * .5 + textureLod(uRain, g, 2.5).r * .5) * uRainOn * box;
    col = mix(col, col * vec3(.5, .62, .78) + vec3(.01, .035, .07) * (.25 + uDay), min(r * 1.3, .8));
  }
  gl_FragColor = vec4(haze(col, vP), 1.);
  ${OUT}
}`;

export class Terrain {
  readonly group = new T.Group();
  readonly uniforms: Record<string, T.IUniform>;
  private roots: Tile[] = [];
  private tiles = new Map<string, Tile>();
  private index: T.BufferAttribute;
  private uv: T.BufferAttribute;
  /** El relieve lo baja un worker, que no sabe en qué carpeta está publicada la página. */
  private here = new URL('.', document.baseURI).pathname;
  private worker = new Worker(new URL('./height.worker.ts', import.meta.url), { type: 'module' });
  private waiting = new Map<number, (r: HeightRes) => void>();
  /** Teselas ya descargadas que esperan su fotograma: montar muchas a la vez da tirones. */
  private turns: (() => void)[] = [];
  /** Sube la textura a la tarjeta al montar la tesela, no al enseñarla. */
  upload: (t: T.Texture) => void = () => {};
  private seq = 0; private active = 0; private frame = 0;
  private hasImg: Set<string>; private hasH: Set<string>; private maxZ: number;
  private queue: { t: Tile; pri: number }[] = [];
  private frustum = new T.Frustum(); private box = new T.Box3(); private mat4 = new T.Matrix4();
  private blank = new T.DataTexture(new Uint8Array([20, 30, 38, 255]), 1, 1);
  loadedRoots = 0;

  constructor(shared: Record<string, T.IUniform>, manifest: Manifest, private aniso: number, private detail: number) {
    this.uniforms = shared;
    const set = (r: Record<string, string[]>) => new Set(Object.entries(r).flatMap(([z, l]) => l.map((k) => `${z}/${k}`)));
    this.hasImg = set(manifest.img); this.hasH = set(manifest.h); this.maxZ = Math.max(...Object.keys(manifest.img).map(Number));
    this.blank.needsUpdate = true;
    this.worker.onmessage = (e: MessageEvent<HeightRes>) => { this.waiting.get(e.data.id)?.(e.data); this.waiting.delete(e.data.id); };
    // Malla compartida: rejilla + faldón que tapa grietas entre niveles
    const W = N + 1, uv: number[] = [], idx: number[] = [];
    for (let j = 0; j < W; j++) for (let i = 0; i < W; i++) uv.push(i / N, j / N);
    for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) { const a = j * W + i; idx.push(a, a + W, a + 1, a + 1, a + W, a + W + 1); }
    const ring = this.ring(); const base = W * W;
    ring.forEach((v) => uv.push((v % W) / N, Math.floor(v / W) / N));
    for (let k = 0; k < ring.length; k++) { const a = ring[k]!, b = ring[(k + 1) % ring.length]!, c = base + k, d = base + ((k + 1) % ring.length); idx.push(a, b, c, b, d, c); }
    this.uv = new T.BufferAttribute(new Float32Array(uv), 2);
    this.index = new T.BufferAttribute(new Uint16Array(idx), 1);
    const s = tileSize(MINZ);
    const x0 = Math.floor((BOX.x0 - tileX(MINZ, 0)) / s), x1 = Math.floor((BOX.x1 - tileX(MINZ, 0)) / s);
    const y0 = Math.floor((BOX.z0 - tileZ(MINZ, 0)) / s), y1 = Math.floor((BOX.z1 - tileZ(MINZ, 0)) / s);
    for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) this.roots.push(this.make(MINZ, x, y, null));
    this.roots.forEach((t) => this.request(t, 0));
  }
  private ring() { const W = N + 1, r: number[] = []; for (let i = 0; i < N; i++) r.push(i); for (let j = 0; j < N; j++) r.push(j * W + N); for (let i = N; i > 0; i--) r.push(N * W + i); for (let j = N; j > 0; j--) r.push(j * W); return r; }
  get rootCount() { return this.roots.length; }

  private make(z: number, x: number, y: number, parent: Tile | null): Tile {
    const size = tileSize(z);
    const t: Tile = { z, x, y, key: `${z}/${x}/${y}`, size, cx: tileX(z, x) + size / 2, cz: tileZ(z, y) + size / 2, mesh: null, grid: null, fine: null, img: null, shade: null, state: 'idle', used: 0, born: 0, maxY: 9, parent, kids: null };
    this.tiles.set(t.key, t);
    return t;
  }
  private request(t: Tile, pri: number) {
    const q = this.queue.find((e) => e.t === t);
    if (q) q.pri = pri; else if (t.state === 'idle') this.queue.push({ t, pri });
  }
  private pump() {
    this.queue = this.queue.filter((q) => q.t.state === 'idle' && (q.t.parent === null || this.frame - q.t.used < 30));
    this.queue.sort((a, b) => a.pri - b.pri);
    while (this.active < 16 && this.queue.length) { const { t } = this.queue.shift()!; this.active++; t.state = 'loading'; void this.load(t).finally(() => { this.active--; }); }
  }
  private heightUrl(z: number, x: number, y: number): string | null {
    return this.hasH.has(`${z}/${x}/${y}`) ? `${this.here}geo/h/${z}/${x}/${y}.webp` : null;
  }
  private imgUrl(z: number, x: number, y: number): string | null {
    return this.hasImg.has(`${z}/${x}/${y}`) ? `${this.here}${z > LOCAL_IMG ? 'film' : 'geo'}/img/${z}/${x}/${y}.webp` : null;
  }
  /** ¿Dividir aporta imagen o relieve nuevos? Si no, en mar abierto se queda como está. */
  private gains(t: Tile) {
    return (t.gain ??= t.z < this.maxZ && [0, 1, 2, 3].some((k) => { const x = t.x * 2 + (k & 1), y = t.y * 2 + (k >> 1); return !!(this.imgUrl(t.z + 1, x, y) || this.heightUrl(t.z + 1, x, y)); }));
  }
  private async load(t: Tile) {
    const { z, x, y } = t;
    const imgUrl = this.imgUrl(z, x, y);
    const hUrl = this.heightUrl(z, x, y);
    const heights = hUrl ? new Promise<HeightRes>((res) => {
      const id = ++this.seq; this.waiting.set(id, res);
      const urls = []; for (let j = -1; j <= 1; j++) for (let i = -1; i <= 1; i++) urls.push(this.heightUrl(z, x + i, y + j));
      this.worker.postMessage({ id, z, x, y, kmPerTile: t.size / U, fine: z === MAXH, urls } satisfies HeightReq);
    }) : Promise.resolve<HeightRes>({ id: 0, error: 'heredar' });
    const image = imgUrl ? bitmap(imgUrl).catch(() => null) : null;
    const [bmp, h] = await Promise.all([image, heights]);
    if (t.parent) await new Promise<void>((go) => this.turns.push(go));
    if (bmp) {
      const tex = new T.Texture(bmp); tex.flipY = false; tex.colorSpace = T.SRGBColorSpace; tex.anisotropy = this.aniso;
      tex.minFilter = T.LinearMipmapLinearFilter; tex.needsUpdate = true; t.img = tex;
    }
    if (h.grid && h.shade) {
      t.grid = h.grid; t.fine = h.fine ?? null;
      const s = new T.DataTexture(h.shade, 256, 256, T.RGBAFormat); s.magFilter = T.LinearFilter; s.minFilter = T.LinearMipmapLinearFilter; s.generateMipmaps = true; s.anisotropy = this.aniso; s.needsUpdate = true; t.shade = s;
    } else t.grid = this.inherit(t);
    if (t.img) this.upload(t.img); if (t.shade) this.upload(t.shade);
    this.build(t);
    t.state = 'ready'; t.born = performance.now();
    if (!t.parent) this.loadedRoots++;
  }
  /** Remuestrea la rejilla del ancestro cuando no hay relieve propio. */
  private inherit(t: Tile): Float32Array {
    const W = N + 1, g = new Float32Array(W * W);
    let a: Tile | null = t.parent; while (a && !a.fine) a = a.parent;
    const src = a ?? t.parent, p = src?.fine ?? src?.grid; if (!src || !p) return g;
    const M = src.fine ? N * FINE : N, k = 2 ** (t.z - src.z), sx = ((t.x - src.x * k) * M) / k, sy = ((t.y - src.y * k) * M) / k, st = M / k / N;
    for (let j = 0; j < W; j++) for (let i = 0; i < W; i++) {
      const x = sx + i * st, y = sy + j * st, c = Math.min(M - 1, Math.floor(x)), b = Math.min(M - 1, Math.floor(y)), u = x - c, v = y - b;
      g[j * W + i] = (p[b * (M + 1) + c]! * (1 - u) + p[b * (M + 1) + c + 1]! * u) * (1 - v) + (p[(b + 1) * (M + 1) + c]! * (1 - u) + p[(b + 1) * (M + 1) + c + 1]! * u) * v;
    }
    return g;
  }
  private from(t: Tile, pick: (a: Tile) => T.Texture | null, start: Tile | null): { tex: T.Texture; uv: T.Vector4; z: number } {
    for (let a = start; a; a = a.parent) {
      const tex = pick(a);
      if (tex) { const k = 2 ** (t.z - a.z); return { tex, uv: new T.Vector4((t.x - a.x * k) / k, (t.y - a.y * k) / k, 1 / k, 1 / k), z: a.z }; }
    }
    return { tex: this.blank, uv: new T.Vector4(0, 0, 1, 1), z: 0 };
  }
  private build(t: Tile) {
    const W = N + 1, ring = this.ring(), pos = new Float32Array((W * W + ring.length) * 3);
    let max = 0;
    for (let j = 0; j < W; j++) for (let i = 0; i < W; i++) {
      const o = (j * W + i) * 3, h = altToY(t.grid![j * W + i]!); if (h > max) max = h;
      pos[o] = (i / N - 0.5) * t.size; pos[o + 1] = h; pos[o + 2] = (j / N - 0.5) * t.size;
    }
    ring.forEach((v, k) => { const o = (W * W + k) * 3; pos[o] = pos[v * 3]!; pos[o + 1] = pos[v * 3 + 1]! - t.size * 0.05; pos[o + 2] = pos[v * 3 + 2]!; });
    t.maxY = max;
    const g = new T.BufferGeometry();
    g.setAttribute('position', new T.BufferAttribute(pos, 3)); g.setAttribute('uv', this.uv); g.setIndex(this.index);
    const prev = this.from(t, (a) => a.img, t.parent), base = this.from(t, (a) => (a.z <= LOCAL_IMG ? a.img : null), t), shade = this.from(t, (a) => a.shade, t);
    const photo = t.z > LOCAL_IMG && !!t.img;
    // sin ortofoto propia pero con ancestro ortofoto: se comporta como el ancestro
    const m = new T.ShaderMaterial({
      vertexShader: VERT, fragmentShader: FRAG,
      uniforms: {
        ...this.uniforms,
        uImg: { value: t.img ?? prev.tex }, uPrev: { value: prev.z ? prev.tex : t.img ?? this.blank }, uPrevUv: { value: prev.z ? prev.uv : new T.Vector4(0, 0, 1, 1) },
        uBase: { value: base.tex }, uBaseUv: { value: base.uv }, uShade: { value: shade.tex }, uShadeUv: { value: shade.uv },
        uOwn: { value: t.img ? 1 : 0 }, uMatch: { value: photo ? (prev.z > LOCAL_IMG ? 2 : 1) : 0 }, uFade: { value: t.parent ? 0 : 1 },
      },
    });
    const mesh = new T.Mesh(g, m);
    mesh.position.set(t.cx, 0, t.cz); mesh.frustumCulled = false; mesh.visible = false; mesh.matrixAutoUpdate = false; mesh.updateMatrix();
    this.group.add(mesh); t.mesh = mesh;
  }

  /** `ahead`: cámara del destino de un vuelo. Se recorre antes que la real para pedir sus teselas; lo visible lo decide la última. */
  update(cam: T.PerspectiveCamera, ahead: T.PerspectiveCamera | null = null) {
    this.frame++; this.turns.shift()?.(); this.turns.shift()?.();
    for (const c of ahead ? [ahead, cam] : [cam]) {
      this.mat4.multiplyMatrices(c.projectionMatrix, c.matrixWorldInverse); this.frustum.setFromProjectionMatrix(this.mat4);
      for (const t of this.tiles.values()) if (t.mesh) t.mesh.visible = false;
      for (const r of this.roots) this.visit(r, c);
    }
    this.pump();
    if (this.frame % 60 === 0) this.evict();
  }
  private visit(t: Tile, cam: T.PerspectiveCamera) {
    t.used = this.frame;
    const h = t.size / 2;
    this.box.min.set(t.cx - h, -0.5, t.cz - h); this.box.max.set(t.cx + h, Math.max(t.maxY, 0.1) + 0.5, t.cz + h);
    if (!this.frustum.intersectsBox(this.box)) return;
    const dist = Math.max(this.box.distanceToPoint(cam.position), 0.05);
    if (t.size / dist > this.detail && t.state === 'ready' && this.gains(t)) {
      if (!t.kids) t.kids = [0, 1, 2, 3].map((k) => { const x = t.x * 2 + (k & 1), y = t.y * 2 + (k >> 1); return this.tiles.get(`${t.z + 1}/${x}/${y}`) ?? this.make(t.z + 1, x, y, t); });
      let ok = 0;
      for (const c of t.kids) { c.used = this.frame; if (c.state === 'idle') this.request(c, dist / t.size + t.z * 0.01); if (c.state === 'ready') ok++; }
      if (ok === 4) { for (const c of t.kids) this.visit(c, cam); return; }
    }
    if (t.mesh) { t.mesh.visible = true; t.mesh.material.uniforms.uFade!.value = t.parent ? Math.min(1, (performance.now() - t.born) / 450) : 1; }
  }
  private evict() {
    if (this.tiles.size < 420) return;
    const old = [...this.tiles.values()].filter((t) => t.parent && this.frame - t.used > 240 && t.state !== 'loading' && ![0, 1, 2, 3].some((k) => this.tiles.has(`${t.z + 1}/${t.x * 2 + (k & 1)}/${t.y * 2 + (k >> 1)}`))).sort((a, b) => a.used - b.used);
    for (const t of old.slice(0, 80)) {
      if (t.mesh) { this.group.remove(t.mesh); t.mesh.geometry.deleteAttribute('uv'); t.mesh.geometry.dispose(); t.mesh.material.dispose(); }
      (t.img?.image as ImageBitmap | undefined)?.close?.(); t.img?.dispose(); t.shade?.dispose();
      this.tiles.delete(t.key); if (t.parent) t.parent.kids = null;
    }
  }
  /** Altitud (m) en el punto, de la tesela más fina cargada. null si aún no hay ninguna. */
  height(x: number, z: number): number | null {
    let t = this.roots.find((r) => Math.abs(x - r.cx) <= r.size / 2 && Math.abs(z - r.cz) <= r.size / 2);
    if (!t?.grid) return null;
    for (;;) { const k: Tile | undefined = t.kids?.find((c) => c.grid && Math.abs(x - c.cx) <= c.size / 2 && Math.abs(z - c.cz) <= c.size / 2); if (!k) break; t = k; }
    const W = N + 1, u = Math.min(N - 1e-4, Math.max(0, ((x - t.cx) / t.size + 0.5) * N)), v = Math.min(N - 1e-4, Math.max(0, ((z - t.cz) / t.size + 0.5) * N));
    const a = Math.floor(u), b = Math.floor(v), fu = u - a, fv = v - b, g = t.grid!;
    return (g[b * W + a]! * (1 - fu) + g[b * W + a + 1]! * fu) * (1 - fv) + (g[(b + 1) * W + a]! * (1 - fu) + g[(b + 1) * W + a + 1]! * fu) * fv;
  }
  stats() { let vis = 0; for (const t of this.tiles.values()) if (t.mesh?.visible) vis++; return { tiles: this.tiles.size, visible: vis, queue: this.queue.length + this.active }; }
}
