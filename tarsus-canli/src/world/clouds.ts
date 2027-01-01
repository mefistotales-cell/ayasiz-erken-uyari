import * as T from 'three';
import { BOX } from './geo';
import { COMMON } from './glsl';

/** Ruido 3D repetible (Worley invertido + valor) para dar volumen a las bulut. */
export function noise3D(n = 48): T.Data3DTexture {
  let a = 11; const rnd = () => { a |= 0; a = (a + 0x6d2b79f5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const worley = (c: number) => {
    const pts = Float32Array.from({ length: c * c * c * 3 }, rnd), out = new Float32Array(n ** 3);
    for (let z = 0, i = 0; z < n; z++) for (let y = 0; y < n; y++) for (let x = 0; x < n; x++, i++) {
      const u = (x / n) * c, v = (y / n) * c, w = (z / n) * c, X = Math.floor(u), Y = Math.floor(v), Z = Math.floor(w); let d = 9;
      for (let k = -1; k < 2; k++) for (let j = -1; j < 2; j++) for (let l = -1; l < 2; l++) {
        const q = ((((Z + k + c) % c) * c + ((Y + j + c) % c)) * c + ((X + l + c) % c)) * 3;
        const e = (X + l + pts[q]! - u) ** 2 + (Y + j + pts[q + 1]! - v) ** 2 + (Z + k + pts[q + 2]! - w) ** 2; if (e < d) d = e;
      }
      out[i] = 1 - Math.min(1, Math.sqrt(d));
    }
    return out;
  };
  const w1 = worley(4), w2 = worley(8), w3 = worley(16), d = new Uint8Array(n ** 3);
  for (let i = 0; i < d.length; i++) d[i] = Math.min(255, (w1[i]! * 0.58 + w2[i]! * 0.28 + w3[i]! * 0.14) * 255);
  const t = new T.Data3DTexture(d, n, n, n); t.format = T.RedFormat; t.wrapS = t.wrapT = t.wrapR = T.RepeatWrapping; t.minFilter = t.magFilter = T.LinearFilter; t.unpackAlignment = 1; t.needsUpdate = true;
  return t;
}

/** Bulut tabakası sahne biriminde: kalınlık España viva'daki gibi, tabanı Toros eteklerinin üstünde. Gerçek bulut yüksekliği DEĞİLDİR. */
const Y0 = 30, Y1 = 58;
export const CLOUD_Y = 40;

const FRAG = /* glsl */ `
precision highp sampler3D;
${COMMON}
varying vec3 vP;
uniform sampler2D uClouds; uniform sampler3D uVol; uniform float uCloudOn, uSteps, uFlash; uniform vec3 uFlashAt;
const float Y0 = ${Y0.toFixed(2)}, Y1 = ${Y1.toFixed(2)};
float cover(vec2 xz){ vec2 g = boxUv(xz); return texture(uClouds, g).r * inBox(g) * smoothstep(0., .2, g.y); }
float dens(vec3 p, float c){
  float h = (p.y - Y0) / (Y1 - Y0);
  float top = .1 + .9 * c; // más fría = más alta
  float prof = smoothstep(0., .07, h) * (1. - smoothstep(top * .55, top, h));
  float sc = mix(.024, .0135, smoothstep(150., 800., uCamKm));
  vec3 q = vec3(p.x, p.y * 1.5, p.z) * sc + vec3(uTime * .0011, 0., uTime * .0004);
  float n = texture(uVol, q).r * .68 + texture(uVol, q * 3.1).r * .32;
  float k = smoothstep(1100., 300., uCamKm); // de cerca, cúmulos sueltos en vez de velo
  return smoothstep(.0, mix(.42, .2, k), c * mix(1.18, 1.06, k) - (1. - n) * mix(.82, 1.16, k)) * prof;
}
void main(){
  vec3 ro = cameraPosition, rd = normalize(vP - ro);
  float t0 = (Y1 - ro.y) / rd.y, t1 = (Y0 - ro.y) / rd.y; if (t0 > t1){ float s = t0; t0 = t1; t1 = s; }
  if (ro.y < Y1 && ro.y > Y0) t0 = 0.;
  t0 = max(t0, 0.); t1 = min(t1, t0 + 420.);
  if (t1 <= t0) discard;
  // salto barato: si no hay nube en el tramo, fuera
  vec3 a = ro + rd * t0, b = ro + rd * t1;
  float any = max(max(cover(a.xz), cover(b.xz)), max(cover(mix(a, b, .33).xz), cover(mix(a, b, .66).xz)));
  if (any < .02) discard;
  float n = uSteps, dt = (t1 - t0) / n;
  float j = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(.06711056, .00583715))));
  float T0 = 1.; vec3 L = vec3(0.); float dist = 0., wsum = 0.;
  float mu = dot(rd, uSunDir); float phase = .72 + .9 * pow(max(mu, 0.), 8.) + .16 * mu * mu;
  float ext = 5.2 / (Y1 - Y0);
  for (float i = 0.; i < n; i++){
    vec3 p = a + rd * dt * (i + j); float c = cover(p.xz); if (c < .02) continue;
    float d = dens(p, c); if (d < .004) continue;
    vec3 s = p + uSunDir * 5.; float ds = dens(s, cover(s.xz)) * 2.2;
    float hh = (p.y - Y0) / (Y1 - Y0);
    vec3 li = mix(uSunCol, vec3(dot(uSunCol, vec3(.34))), .55 * uDay) * exp(-ds * 2.3) * phase * 1.02 * smoothstep(-.06, .05, uSunDir.y) + uSkyAmb * (.5 + 1.05 * hh);
    if (uFlash > .001) li += vec3(.75, .82, 1.) * uFlash * 6. * exp(-distance(p.xz, uFlashAt.xz) * .09);
    float al = 1. - exp(-d * dt * ext * 1.9);
    L += T0 * al * li; dist += T0 * al * (t0 + dt * i); wsum += T0 * al; T0 *= 1. - al;
    if (T0 < .03) break;
  }
  float A = (1. - T0) * uCloudOn * smoothstep(110., 270., uCamKm) * mix(.7, .84, smoothstep(220., 1000., uCamKm));
  if (A < .004) discard;
  vec3 col = L / max(1. - T0, .001); col /= 1. + dot(col, vec3(.3, .59, .11)) * .62; // sin quemar: los datos se leen encima
  gl_FragColor = vec4(haze(col, ro + rd * dist / max(wsum, .001)) * A, A);
}`;

/** Las bulut son blandas: se calculan a media resolución aparte y se pegan en la escena como una sola lámina. */
export class Clouds {
  /** La lámina que va en la escena. */
  readonly mesh: T.Mesh; readonly uniforms: Record<string, T.IUniform>;
  private low = new T.Scene(); private rt = new T.WebGLRenderTarget(1, 1, { type: T.HalfFloatType, depthBuffer: false });
  constructor(shared: Record<string, T.IUniform>, steps: number, vol: T.Data3DTexture) {
    this.uniforms = { ...shared, uVol: { value: vol }, uSteps: { value: steps }, uFlash: { value: 0 }, uFlashAt: { value: new T.Vector3() } };
    const box = new T.Mesh(new T.BoxGeometry(BOX.x1 - BOX.x0, Y1 - Y0, BOX.z1 - BOX.z0), new T.ShaderMaterial({ uniforms: this.uniforms, blending: T.NoBlending, depthWrite: false, side: T.BackSide, depthTest: false,
      vertexShader: 'varying vec3 vP; void main(){ vec4 w = modelMatrix * vec4(position,1.); vP = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }', fragmentShader: FRAG }));
    box.position.set((BOX.x0 + BOX.x1) / 2, (Y0 + Y1) / 2, (BOX.z0 + BOX.z1) / 2); box.frustumCulled = false; this.low.add(box);
    this.mesh = new T.Mesh(new T.PlaneGeometry(2, 2), new T.ShaderMaterial({ uniforms: { t: { value: this.rt.texture } }, transparent: true, depthTest: false, depthWrite: false,
      blending: T.CustomBlending, blendSrc: T.OneFactor, blendDst: T.OneMinusSrcAlphaFactor,
      vertexShader: 'varying vec2 v; void main(){ v = uv; gl_Position = vec4(position.xy, 0., 1.); }',
      // cuatro muestras a medio píxel: borran el grano del muestreo
      fragmentShader: 'uniform sampler2D t; varying vec2 v; void main(){ vec2 p = .75 / vec2(textureSize(t, 0)); gl_FragColor = (texture2D(t, v + p) + texture2D(t, v - p) + texture2D(t, v + vec2(p.x, -p.y)) + texture2D(t, v + vec2(-p.x, p.y))) * .25; if (gl_FragColor.a < .003) discard; }' }));
    this.mesh.frustumCulled = false; this.mesh.renderOrder = 50;
  }
  resize(w: number, h: number) { this.rt.setSize(Math.max(1, w >> 1), Math.max(1, h >> 1)); }
  render(r: T.WebGLRenderer, cam: T.Camera) {
    if (!this.mesh.visible) return;
    const a = r.getClearAlpha(); r.setClearAlpha(0); r.setRenderTarget(this.rt); r.clear(); r.render(this.low, cam); r.setRenderTarget(null); r.setClearAlpha(a);
  }
}
