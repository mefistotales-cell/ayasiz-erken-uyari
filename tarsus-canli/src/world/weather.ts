import * as T from 'three';
import { BOX } from './geo';
import { OUT } from './glsl';
import { CLOUD_Y, type Clouds } from './clouds';

/** Cortinas de yagmur y relámpagos, colocados donde el satélite ve yagmur y simsek. El instante de cada destello es decorativo. */
export class Weather {
  readonly group = new T.Group();
  private rain: T.InstancedMesh; private bolt: T.Mesh; private spots: T.Vector2[] = [];
  private next = 2; private flash = 0; rainOn = 1; raysOn = 1; private n = 0;
  private uni: Record<string, T.IUniform>;
  constructor(shared: Record<string, T.IUniform>, private clouds: Clouds, private reduced: boolean) {
    const g = new T.PlaneGeometry(1, 1); g.translate(0, 0.5, 0);
    this.uni = { ...shared, uOn: { value: 1 } };
    const m = new T.ShaderMaterial({ uniforms: this.uni, transparent: true, depthWrite: false, side: T.DoubleSide,
      vertexShader: /* glsl */ `varying vec2 vU; varying float vS; uniform vec3 uSunDir;
      void main(){ vU = uv; vec4 o = modelMatrix * instanceMatrix * vec4(0.,0.,0.,1.); vS = fract(o.x * .37 + o.z * .71);
        vec3 r = normalize(cross(cameraPosition - o.xyz, vec3(0.,1.,0.))); float w = length(instanceMatrix[0].xyz), h = length(instanceMatrix[1].xyz);
        vec3 p = o.xyz + r * position.x * w + vec3(position.y * h * .14, position.y * h, 0.); gl_Position = projectionMatrix * viewMatrix * vec4(p, 1.); }`,
      fragmentShader: /* glsl */ `varying vec2 vU; varying float vS; uniform float uTime, uDay, uOn, uCamKm; uniform sampler2D uNoise;
      void main(){ float k = smoothstep(260., 40., uCamKm); // de cerca, hilos finos en vez de brochazos
        float s = texture2D(uNoise, vec2(vU.x * mix(.55, 2.6, k) + vS, vU.y * mix(.05, .09, k) + uTime * .22 + vS * 3.)).a; s = smoothstep(.42, .8, s);
        float e = smoothstep(0., .3, vU.x) * smoothstep(1., .7, vU.x) * smoothstep(0., .1, vU.y) * smoothstep(1., .55, vU.y);
        gl_FragColor = vec4(mix(vec3(.12,.17,.26), vec3(.62,.7,.8), uDay), mix(.1 + s * .3, .04 + s * .24, k) * e * uOn * smoothstep(1500., 500., uCamKm)); ${OUT} }` });
    this.rain = new T.InstancedMesh(g, m, 1400); this.rain.count = 0; this.rain.frustumCulled = false; this.rain.renderOrder = 40;
    this.bolt = new T.Mesh(new T.BufferGeometry(), new T.MeshBasicMaterial({ color: new T.Color(5, 5.6, 7), transparent: true, depthWrite: false, side: T.DoubleSide })); this.bolt.visible = false; this.bolt.frustumCulled = false; this.bolt.renderOrder = 60;
    this.group.add(this.rain, this.bolt);
  }
  private cells(d: Uint8Array, w: number, h: number, max: number) {
    const all: number[] = []; for (let i = 0; i < d.length; i++) if (d[i]) all.push(i);
    const step = Math.max(1, all.length / max), out: T.Vector2[] = [];
    for (let k = 0, n = Math.min(max, all.length); k < n; k++) { const i = all[Math.floor(k * step)]!, j = Math.sin(i * 12.9898) * 43758.5453, f = j - Math.floor(j); out.push(new T.Vector2(BOX.x0 + (((i % w) + f) / w) * (BOX.x1 - BOX.x0), BOX.z0 + ((Math.floor(i / w) + f) / h) * (BOX.z1 - BOX.z0))); }
    return out;
  }
  setRain(d: Uint8Array, w: number, h: number) {
    const c = this.cells(d, w, h, 1400), m = new T.Matrix4(); this.n = c.length;
    c.forEach((p, i) => { m.makeScale(13, CLOUD_Y, 1).setPosition(p.x, 0, p.y); this.rain.setMatrixAt(i, m); }); this.rain.count = c.length; this.rain.instanceMatrix.needsUpdate = true;
  }
  setRays(d: Uint8Array, w: number, h: number) { this.spots = this.cells(d, w, h, 400); }
  tick(dt: number) {
    this.uni.uOn!.value += (this.rainOn - this.uni.uOn!.value) * Math.min(1, dt * 5); this.rain.visible = this.n > 0 && this.uni.uOn!.value > 0.01;
    this.flash = Math.max(0, this.flash - dt * 3.2); this.next -= dt;
    if (this.next < 0 && this.spots.length && this.raysOn) {
      this.next = 0.5 + Math.random() * 6 / Math.sqrt(this.spots.length / 12 + 1); this.flash = this.reduced ? 0.35 : 1;
      const p = this.spots[Math.floor(Math.random() * this.spots.length)]!; (this.clouds.uniforms.uFlashAt!.value as T.Vector3).set(p.x, 0, p.y); this.strike(p);
    }
    this.clouds.uniforms.uFlash!.value = this.flash * this.raysOn; this.bolt.visible = this.flash > 0.45 && this.raysOn > 0; (this.bolt.material as T.MeshBasicMaterial).opacity = this.flash;
  }
  private strike(p: T.Vector2) {
    const v: number[] = [], k = Math.max(0.12, (this.uni.uCamKm!.value as number) / 1400);
    const seg = (x: number, y: number, z: number, n: number, w: number) => { for (let i = 0; i < n; i++) { const X = x + (Math.random() - 0.5) * 3.4, Z = z + (Math.random() - 0.5) * 3.4, Y = Math.max(0, y - CLOUD_Y / 9); v.push(x - w, y, z, x + w, y, z, X + w, Y, Z, x - w, y, z, X + w, Y, Z, X - w, Y, Z); if (Math.random() < 0.22 && w > 0.1 * k) seg(X, Y, Z, 3, w * 0.5); x = X; y = Y; z = Z; } };
    seg(p.x, CLOUD_Y, p.y, 9, k * 0.8); this.bolt.geometry.dispose(); this.bolt.geometry = new T.BufferGeometry().setAttribute('position', new T.Float32BufferAttribute(v, 3));
  }
}
