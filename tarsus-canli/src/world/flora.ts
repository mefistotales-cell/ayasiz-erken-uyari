import * as T from 'three';
import { altToY } from './geo';
import { COMMON, OUT } from './glsl';

export interface FloraDeps {
  uniforms: Record<string, T.IUniform>;
  groundXZ(x: number, z: number): number;
  biomeXZ(x: number, z: number): number;
  reduced: boolean;
  coarse: boolean;
}

const OAK = 0, LEAF = 1, PINE = 2, OLIVE = 3, GRASS = 4;
const TAU = Math.PI * 2;

// El pie de cada planta está en el origen. El cuarto canal distingue madera,
// follaje y el pequeño plano de sombra que comparte la llamada de dibujo.
function plant(kind: number) {
  const pos: number[] = [], paint: number[] = [];
  function part(g: T.BufferGeometry, color: number, tag = 1) {
    const p = g.getAttribute('position'), c = new T.Color(color);
    for (let n = 0; n < (g.index?.count ?? p.count); n++) {
      const i = g.index ? g.index.getX(n) : n;
      pos.push(p.getX(i), p.getY(i), p.getZ(i));
      paint.push(c.r, c.g, c.b, tag);
    }
    g.dispose();
  }
  function trunk(h: number, w: number, lean: number) {
    part(new T.CylinderGeometry(w * .6, w, h + .15, 5, 1, true)
      .translate(0, (h - .15) / 2, 0).rotateZ(lean), 0x68442d, 0);
  }
  function crown(x: number, y: number, z: number, w: number, h: number, color: number) {
    part(new T.IcosahedronGeometry(1).rotateY(2 * y).scale(w, h, w * .89).translate(x, y, z), color);
  }
  if (kind === OAK) {
    trunk(.63, .078, -.1);
    crown(-.26, .59, .04, .4, .265, 0x42633a);
    crown(.27, .61, -.08, .39, .29, 0x567439);
    crown(.03, .74, .06, .46, .32, 0x708c40);
  } else if (kind === LEAF) {
    trunk(.63, .065, .04);
    crown(-.16, .55, .08, .33, .34, 0x30623d);
    crown(.16, .61, -.06, .32, .35, 0x478244);
    crown(-.045, .81, 0, .35, .37, 0x689e45);
  } else if (kind === PINE) {
    trunk(.64, .053, 0);
    for (let j = 0; j < 3; j++) {
      const r = .355 - .062 * j;
      part(new T.ConeGeometry(r, .61 - .04 * j, 7).rotateY(.53 * j)
        .translate(0, .53 + j * .25, 0), [0x204d40, 0x306649, 0x51814a][j]!);
    }
  } else if (kind === OLIVE) {
    trunk(.52, .083, .16);
    crown(-.21, .53, 0, .34, .33, 0x4c693e);
    crown(.19, .54, .02, .38, .31, 0x718848);
    crown(-.02, .7, -.06, .33, .25, 0x899957);
  } else if (kind === GRASS) {
    for (let j = 0; j < 7; j++) {
      const h = j === 0 ? 1 : .57 + .27 * ((j * .61) % 1);
      part(new T.ConeGeometry(.116, h, 4, 1, true).translate(0, h * .5 - .08, 0)
        .rotateZ(j === 0 ? .04 : .4 + (j % 2) * .46).rotateY(2.4 * j), j % 2 ? 0x947336 : 0xd9ad50);
    }
  } else {
    trunk(.89, .054, -.08);
    // Frondas plegadas a lo largo del nervio central.
    for (let j = 0; j < 10; j++) {
      const y = j % 2 ? .18 : .31, len = j % 2 ? .64 : .43;
      const g = new T.BufferGeometry();
      g.setAttribute('position', new T.Float32BufferAttribute([
        0, 0, 0, .31, y - .1, -.135, .31, y, 0, .31, y - .1, .135, len, 2 * y - .47, 0,
      ], 3));
      g.setIndex([0, 2, 1, 0, 3, 2, 2, 4, 1, 2, 3, 4]);
      part(g.rotateY(j * 2.4).translate(.07, .83, 0), j % 2 ? 0x467039 : 0x91aa43);
    }
  }
  const r = kind === PINE ? .44 : .65;
  part(new T.PlaneGeometry(2 * r, 2 * r).rotateX(-Math.PI / 2), 0, -r);
  const g = new T.BufferGeometry();
  g.setAttribute('position', new T.Float32BufferAttribute(pos, 3));
  g.setAttribute('paint', new T.Float32BufferAttribute(paint, 4));
  g.computeVertexNormals();
  return g;
}

const VERT = /* glsl */ `
uniform float uTime, uCamKm, uPixel, uSpacing;
uniform vec2 uFocus;
attribute vec4 paint;
varying vec3 vP, vN;
varying vec4 vColor;
void main(){
  vec4 a = instanceMatrix[0]; // giro, altura en píxeles, lado de celda
  vec4 b = instanceMatrix[1]; // nacimiento, semilla, pendiente local
  vec3 root = instanceMatrix[3].xyz;
  float zoom = uCamKm * uSpacing / a.w;
  float shift = (b.y - .5) * 2.;
  float lod = smoothstep(15., 21., zoom + shift) * (1. - smoothstep(30., 42., zoom + 2. * shift));
  float radius = min(uCamKm * 1.04, a.w * 25. / uSpacing);
  float d = distance(root.xz, uFocus) / radius;
  float k = sqrt(lod) * (1. - smoothstep(.67, 1., d)) * (1. - smoothstep(102., 155., uCamKm));
  vec4 eye = viewMatrix * vec4(root, 1.);
  vec4 clip = projectionMatrix * eye;
  if (k < .005 || any(greaterThan(abs(clip.xy), vec2(clip.w * 1.15)))) {
    gl_Position = vec4(2.,2.,2.,1.); return;
  }
  #ifndef STILL
    float t = clamp((uTime - b.x) * 2., 0., 1.) - 1.;
    k *= 1. + t*t*(2.45*t + 1.45);
  #endif
  float h = a.z * uPixel * clamp(uCamKm, -.81 * eye.z, -1.26 * eye.z) * k;
  vec3 p = position;
  vColor = paint;
  if (paint.a < 0.) {
    vColor.xy = p.xz / -paint.a;
    p.y = dot(p.xz, b.zw) + .022;
    vN = vec3(0.,1.,0.);
  } else {
    mat2 rot = mat2(a.x, a.y, -a.y, a.x);
    p.xz = rot * p.xz;
    vN = normal; vN.xz = rot * vN.xz;
    vColor.rgb *= instanceMatrix[2].rgb;
    #ifndef STILL
      float breeze = sin(dot(root.xz, vec2(.78,.33)) + 1.65*uTime + b.y);
      p.x += (.025*breeze + .009*sin(2.8*uTime + 6.*b.y)) * p.y*p.y;
    #endif
  }
  vP = root + p*h;
  gl_Position = projectionMatrix * viewMatrix * vec4(vP,1.);
}`;

const FRAG = /* glsl */ `
${COMMON}
uniform sampler2D uSnow;
uniform float uSnowOn;
varying vec3 vP, vN;
varying vec4 vColor;
void main(){
  if (vColor.a < 0.) {
    float a = 1. - smoothstep(.02, 1., dot(vColor.xy, vColor.xy));
    if (a < .025) discard;
    gl_FragColor = vec4(.002,.004,.003,.68*a);
    return;
  }
  vec3 albedo = vColor.rgb;
  if (uSnowOn > .001 && vColor.a > .5){
    float sn = smoothstep(.16, .5, texture2D(uSnow, boxUv(vP.xz)).r * uSnowOn);
    albedo = mix(albedo, vec3(.64,.72,.81), sn * smoothstep(.22,.74,vN.y));
  }
  vec3 lit = uSkyAmb * (.82 + .28*vN.y) + uSunCol * (.065 + .82*max(dot(vN,uSunDir),0.));
  gl_FragColor = vec4(haze(albedo*lit, vP),1.);
  ${OUT}
}`;

function hash(x: number, z: number, seed: number) {
  let n = Math.imul(x, 0x1f1f1f1f) ^ Math.imul(z, 0x5f356495) ^ Math.imul(seed, 0x9e3779b9);
  n = Math.imul(n ^ (n >>> 16), 0x7feb352d);
  n = Math.imul(n ^ (n >>> 15), 0x846ca68b);
  return ((n ^ (n >>> 16)) >>> 0) / 4294967296;
}

function grove(x: number, z: number) {
  const i = Math.floor(x), j = Math.floor(z);
  const a = T.MathUtils.smootherstep(x - i, 0, 1), b = T.MathUtils.smootherstep(z - j, 0, 1);
  return T.MathUtils.lerp(
    T.MathUtils.lerp(hash(i, j, 51), hash(i + 1, j, 51), a),
    T.MathUtils.lerp(hash(i, j + 1, 51), hash(i + 1, j + 1, 51), a), b,
  );
}

// Densidad, silueta y altura media según los índices de BIOMES.
const density = [0, .58, .05, .34, .74, .10, .62, .10, .40, .03, 0, 0, 0, 0];
const species = [-1, OAK, PINE, OLIVE, PINE, GRASS, LEAF, GRASS, GRASS, OLIVE, -1, -1, -1, -1];
const heights = [0, 15, 12, 10, 17, 9, 11, 8, 12, 8, 0, 0, 0, 0];
const C = Math.cos(.37), S = Math.sin(.37);

export class Flora {
  readonly group = new T.Group();
  visible = true;
  private focus = new T.Vector2();
  private pixel = { value: 0 };
  private spacing: number;
  private limit: number;
  private total = 0;
  private samples = 0;
  private meshes: T.InstancedMesh[] = [];
  private owners: Int32Array[] = [];
  private dirty = new Uint8Array(6);

  // Dos rejillas circulares, una por paridad del nivel. Al desplazar la cámara
  // solo se sobrescriben las filas y columnas que entran por los bordes.
  private width: number;
  private offsets: number[] = [];
  private keys: Float64Array;
  private slots: Int32Array;
  private checked: Float32Array;
  private cursor = 0;
  private clock = 0;
  private centerX = Infinity;
  private centerZ = Infinity;
  private level = Infinity;
  private moving = true;
  private lastKm = 0;

  constructor(private d: FloraDeps) {
    this.limit = d.coarse ? 2500 : 5000;
    this.spacing = d.coarse ? Math.SQRT2 : 1;
    this.width = d.coarse ? 40 : 56;
    const count = this.width * this.width * 2;
    this.keys = new Float64Array(count).fill(NaN);
    this.slots = new Int32Array(count * 4).fill(-1);
    this.checked = new Float32Array(count);
    const half = this.width / 2;
    for (let j = -half; j < half; j++) for (let i = -half; i < half; i++) this.offsets.push((j + half) * this.width + i + half);
    const radius = (i: number) => (i % this.width - half) ** 2 + (Math.floor(i / this.width) - half) ** 2;
    this.offsets.sort((a, b) => radius(a) - radius(b));

    const mat = new T.ShaderMaterial({
      uniforms: { ...d.uniforms, uFocus: { value: this.focus }, uPixel: this.pixel, uSpacing: { value: this.spacing } },
      defines: d.reduced ? { STILL: 1 } : {},
      vertexShader: VERT, fragmentShader: FRAG,
      // Cola opaca, con mezcla solo para el borde difuso de la sombra.
      blending: T.CustomBlending, blendSrc: T.SrcAlphaFactor, blendDst: T.OneMinusSrcAlphaFactor, blendSrcAlpha: T.OneFactor,
    });
    this.group.visible = false;
    for (let kind = 0; kind < 6; kind++) {
      const mesh = new T.InstancedMesh(plant(kind), mat, this.limit);
      mesh.instanceMatrix.setUsage(T.DynamicDrawUsage);
      mesh.count = 0;
      mesh.frustumCulled = false;
      mesh.renderOrder = 1;
      this.meshes.push(mesh);
      this.owners.push(new Int32Array(this.limit));
      this.group.add(mesh);
    }
  }

  // Los índices de instancia se mantienen compactos intercambiando con el último.
  private remove(slot: number) {
    const id = this.slots[slot]!;
    if (id < 0) return;
    const kind = id % 6, i = (id - kind) / 6;
    const mesh = this.meshes[kind]!, last = --mesh.count;
    if (last !== i) {
      const owner = this.owners[kind]!, data = mesh.instanceMatrix.array;
      data.copyWithin(i * 16, last * 16, last * 16 + 16);
      this.slots[owner[last]!] = id;
      owner[i] = owner[last]!;
      this.dirty[kind] = 1;
    }
    this.slots[slot] = -1;
    this.total--;
  }

  private plantAt(slot: number, x: number, z: number, step: number, biome: number, seed: number, size: number) {
    this.samples++;
    const alt = this.d.groundXZ(x, z);
    if (alt <= 0 || alt >= 2300) { this.remove(slot); return; }
    const high = biome === 3 && alt > 1000 + 500 * seed;
    const kind = high || (biome === 1 && seed < .7) ? PINE : species[biome]!;
    const mesh = this.meshes[kind]!, data = mesh.instanceMatrix.array;
    if (this.slots[slot]! >= 0 && this.slots[slot]! % 6 !== kind) this.remove(slot);
    let offset: number;
    const y = altToY(alt);
    if (this.slots[slot]! < 0) {
      if (this.total >= this.limit) return;
      this.total++;
      const i = mesh.count++;
      this.slots[slot] = i * 6 + kind;
      this.owners[kind]![i] = slot;
      offset = i * 16;
      const yaw = seed * TAU, tint = (seed * 7.3) % 1;
      data[offset] = Math.cos(yaw);
      data[offset + 1] = Math.sin(yaw);
      data[offset + 2] = heights[biome]! * size;
      data[offset + 3] = step;
      data[offset + 4] = this.d.uniforms.uTime!.value + seed * .21;
      data[offset + 5] = seed;
      const green = biome === 8 || biome === 6;
      data[offset + 8] = (.72 + .57 * tint) * (green ? .37 : 1);
      data[offset + 9] = (.81 + .33 * tint) * (green ? .84 : biome === 7 ? .64 : 1);
      data[offset + 10] = 1.14 - .33 * tint;
      data[offset + 12] = x;
      data[offset + 14] = z;
      data[offset + 15] = 1;
    } else {
      offset = Math.floor(this.slots[slot]! / 6) * 16;
      if (Math.abs(data[offset + 13]! - y) < .0001) return;
    }
    const r = step * .12;
    this.samples += 2;
    data[offset + 6] = (altToY(this.d.groundXZ(x + r, z)) - y) / r;
    data[offset + 7] = (altToY(this.d.groundXZ(x, z + r)) - y) / r;
    data[offset + 13] = y;
    this.dirty[kind] = 1;
  }

  private visit(i: number, j: number, level: number, step: number, inside: boolean) {
    const w = this.width, cell = ((level & 1) * w + (j % w + w) % w) * w + (i % w + w) % w;
    const key = ((level + 10) * 65536 + j) * 65536 + i;
    const first = cell * 4;
    if (!inside && Number.isNaN(this.keys[cell])) return;
    if (this.keys[cell] !== key || !inside) {
      for (let n = first; n < first + 4; n++) this.remove(n);
      this.keys[cell] = inside ? key : NaN;
      if (!inside) return;
    } else if (this.clock - this.checked[cell]! < 1.2) return;
    this.checked[cell] = this.clock;

    const x = step * (C * i - S * j), z = step * (S * i + C * j);
    const biome = this.d.biomeXZ(x, z);
    if (!density[biome]) return;
    const patch = grove(i * .24, j * .24);
    const chance = density[biome]! * T.MathUtils.smoothstep(patch, .17, .72) * 1.55;
    if (hash(i, j, 7) > chance) return;
    const rows = biome === 6;
    const count = rows ? 4 : 1 + Math.floor(hash(i, j, 8) * (biome === 5 || biome === 9 ? 2 : 4));
    const dx = (hash(i, j, 9) - .5) * .76, dz = (hash(i, j, 10) - .5) * .76;
    for (let n = 0; n < count; n++) {
      const seed = hash(i, j, n + 11), scale = hash(i, j, n + 16);
      // Los olivos siguen hileras diagonales. Los árboles silvestres forman
      // pequeñas familias alrededor de un ejemplar de mayor porte.
      const a = rows ? (n & 1) * .5 - .25 + seed * .04 : dx + (n ? Math.cos(seed * TAU) * .36 : 0);
      const b = rows ? (n >> 1) * .5 - .25 + scale * .04 : dz + (n ? Math.sin(seed * TAU) * .36 : 0);
      const px = x + step * (C * a - S * b), pz = z + step * (S * a + C * b);
      if (this.d.biomeXZ(px, pz) !== biome) { this.remove(first + n); continue; }
      this.plantAt(first + n, px, pz, step, biome, seed, rows ? .86 + scale * .25 : .72 + scale * .49 - (n ? .1 : 0));
    }
  }

  tick(dt: number, target: T.Vector3, km: number, camera: T.PerspectiveCamera) {
    this.group.visible = this.visible && km < 155;
    if (!this.group.visible) return;
    const end = performance.now() + .4;
    this.samples = 0;
    this.clock += dt;
    this.focus.set(target.x, target.z);
    const height = camera.view?.height ?? globalThis.innerHeight ?? 900;
    this.pixel.value = 2 / (Math.max(600, height) * camera.projectionMatrix.elements[5]!);

    const level = Math.floor(Math.log2(km / 14)), step = 2 ** level * this.spacing;
    const x = (C * target.x + S * target.z) / step, z = (C * target.z - S * target.x) / step;
    const distance = Math.max(Math.abs(this.centerX - x), Math.abs(this.centerZ - z));
    if (level !== this.level || distance > 6) {
      this.cursor = 0;
      this.centerX = x; this.centerZ = z;
      this.level = level;
      this.moving = true;
    }
    const zooming = Math.abs(km - this.lastKm) > km * .015;
    if (zooming) { this.lastKm = km; this.moving = true; }
    const w = this.width, count = this.offsets.length * 2;
    const batch = this.moving ? 512 : Math.ceil(count * dt / 1.5);
    for (let n = 0; n < batch; n++) {
      const fine = this.cursor & 1, mult = 1 + fine;
      const off = this.offsets[this.cursor >> 1]!;
      const dx = off % w - w / 2, dz = Math.floor(off / w) - w / 2;
      const i = Math.round(this.centerX * mult) + dx, j = Math.round(this.centerZ * mult) + dz;
      const zoom = km * mult / step;
      // Preparar el nivel siguiente antes de que su peso en el shader deje de ser cero.
      const radius = Math.min(26.5 / this.spacing, zoom * 1.2 + 2, (49 / this.spacing - zoom) * 5.3);
      this.visit(i, j, level - fine, step / mult, radius > 0 && dx * dx + dz * dz < radius * radius);
      if (++this.cursor === count) {
        this.cursor = 0;
        this.moving = distance > .5 || zooming;
        this.centerX = x; this.centerZ = z;
        break;
      }
      // Limitar también las consultas al relieve cuando el reloj tiene poca resolución.
      if (this.samples >= 240 || ((n & 3) === 3 && performance.now() >= end)) break;
    }
    if (distance > .5) this.moving = true;
    for (let kind = 0; kind < 6; kind++) {
      const mesh = this.meshes[kind]!;
      mesh.visible = mesh.count > 0;
      if (this.dirty[kind]) {
        mesh.instanceMatrix.needsUpdate = true;
        this.dirty[kind] = 0;
      }
    }
  }
}
