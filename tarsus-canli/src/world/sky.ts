import * as T from 'three';
import { COMMON, OUT } from './glsl';

/** Cúpula: cielo, sol y estrellas. También es el mar lejano por debajo del horizonte. */
export function sky(shared: Record<string, T.IUniform>): T.Mesh {
  const m = new T.ShaderMaterial({
    uniforms: shared, side: T.BackSide, depthWrite: false, depthTest: false,
    vertexShader: 'varying vec3 vD; void main(){ vD = position; vec4 p = projectionMatrix * mat4(mat3(viewMatrix)) * vec4(position,1.); gl_Position = p.xyww; }',
    fragmentShader: /* glsl */ `
${COMMON}
varying vec3 vD;
float hash(vec3 p){ p = fract(p * .1031); p += dot(p, p.zyx + 31.32); return fract((p.x + p.y) * p.z); }
void main(){
  vec3 d = normalize(vD); float up = max(d.y, 0.);
  vec3 c = mix(uHaze, uZenith, 1. - exp(-up * 5.5));
  float s = max(dot(d, uSunDir), 0.);
  c += uSunCol * (pow(s, 1800.) * 14. + pow(s, 48.) * .12 + pow(s, 7.) * .05) * smoothstep(-.09, .02, uSunDir.y);
  vec3 g = d * 210.; vec3 i = floor(g); float h = hash(i);
  float st = step(.9965, h) * smoothstep(.55, .0, length(fract(g) - .5)) * (h - .9965) / .0035;
  c += vec3(.85, .9, 1.) * st * (1. - uDay) * smoothstep(.02, .25, d.y) * (.75 + .25 * sin(uTime * 2. + h * 9000.));
  if (d.y < 0.){
    vec3 p = cameraPosition + d * min(cameraPosition.y / max(-d.y, 1e-4), 40000.);
    vec3 sea = vec3(.0042, .0216, .0527) * (uSunCol * max(uSunDir.y, 0.) + uSkyAmb * 1.15) + mix(uHaze, uZenith, .55) * (.02 + .78 * pow(1. + max(d.y, -1.), 5.));
    c = haze(sea, p);
  }
  gl_FragColor = vec4(c, 1.);
  ${OUT}
}` });
  const mesh = new T.Mesh(new T.IcosahedronGeometry(1, 5), m); mesh.frustumCulled = false; mesh.renderOrder = -10;
  return mesh;
}

const mix = (a: number[], b: number[], t: number) => a.map((v, i) => v + (b[i]! - v) * t) as [number, number, number];
const ramp = (e: number, stops: [number, number[]][]): [number, number, number] => {
  if (e <= stops[0]![0]) return stops[0]![1] as [number, number, number];
  for (let i = 1; i < stops.length; i++) if (e <= stops[i]![0]) { const [a, x] = stops[i - 1]!, [b, y] = stops[i]!; return mix(x, y, (e - a) / (b - a)); }
  return stops.at(-1)![1] as [number, number, number];
};
/** Colores de luz según la altura del sol en grados. De noche hay luna tenue para que se lea el relieve. */
export function light(e: number) {
  return {
    day: Math.min(1, Math.max(0, (e + 5) / 14)),
    sun: ramp(e, [[-7, [0.05, 0.095, 0.2]], [-2, [0.12, 0.085, 0.1]], [1, [1.5, 0.62, 0.26]], [6, [2.5, 1.5, 0.86]], [16, [2.9, 2.35, 1.75]], [35, [3.0, 2.75, 2.35]]]),
    amb: ramp(e, [[-12, [0.05, 0.09, 0.19]], [-5, [0.085, 0.11, 0.2]], [0, [0.24, 0.24, 0.34]], [8, [0.3, 0.38, 0.52]], [30, [0.31, 0.42, 0.58]]]),
    haze: ramp(e, [[-12, [0.012, 0.019, 0.038]], [-6, [0.05, 0.05, 0.09]], [-1, [0.5, 0.25, 0.19]], [4, [0.78, 0.55, 0.42]], [14, [0.46, 0.67, 0.8]], [35, [0.42, 0.69, 0.88]]]),
    zenith: ramp(e, [[-12, [0.003, 0.006, 0.017]], [-6, [0.013, 0.023, 0.06]], [0, [0.07, 0.11, 0.23]], [10, [0.07, 0.24, 0.5]], [35, [0.045, 0.23, 0.58]]]),
  };
}
