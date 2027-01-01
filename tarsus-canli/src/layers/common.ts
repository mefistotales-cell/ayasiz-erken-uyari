import {
  BufferGeometry, DoubleSide, DynamicDrawUsage, Group, InstancedMesh, Matrix4, Mesh,
  PlaneGeometry, Raycaster, RingGeometry, ShaderMaterial, Vector3,
  type IUniform, type Material,
} from 'three';
import type { Feature } from '../../shared/contract';
import type { LayerView, World } from '../world/types';

export type PointData = { lon: number; lat: number; id: string };
export const key = (d: PointData) => d.id;
export const clamp = (x: number) => Math.min(1, Math.max(0, x));
export const radians = Math.PI / 180;
export interface Site<T> {
  data: T;
  pos: Vector3;
  shown: boolean;
  /** Tan lejos que no se dibuja: tampoco se puede tocar. */
  far?: boolean;
}
export function dispose(mesh: Mesh) {
  mesh.geometry.dispose();
  (mesh.material as Material).dispose();
  if (mesh instanceof InstancedMesh) mesh.dispose();
}

export const header = `
uniform float uAlpha, uTime, uDay, uPixel, uCamKm;
uniform vec3 uSunDir;
`;
export const output = `
gl_FragColor.a *= uAlpha;
#include <tonemapping_fragment>
#include <colorspace_fragment>
`;

// For flat, camera-facing or horizontal effects. instanceMatrix stores
// anchor, pixel diameter and optional parameters, never an actual rotation.
export function quadVertex(facing: boolean, size: string, offset = '') {
  return `
  varying vec2 v;
  varying vec4 p;
  void main(){
    v=uv*2.-1.;
    p=instanceMatrix[0];
    vec4 c=modelViewMatrix*instanceMatrix[3];
    float px=-c.z*uPixel;
    float size=${size};
    ${offset}
    ${facing ? 'c.xy+=position.xy*size;' : 'c+=modelViewMatrix*vec4(position.x*size,0.,-position.y*size,0.);'}
    gl_Position=projectionMatrix*c;
  }`;
}

export abstract class Layer<T extends PointData, S extends Site<T> = Site<T>> implements LayerView<T> {
  readonly object = new Group();
  readonly alpha = { value: 0 };
  readonly pixel = { value: 0 };
  protected sites: S[] = [];
  protected byId = new Map<string, S>();
  protected selected?: string;
  protected target = 0;
  protected readonly matrix = new Matrix4();
  private sampled = 0;
  private refresh = 0;
  private marker?: Mesh;
  private cursor = new Vector3();

  constructor(protected world: World, readonly kind: Exclude<Feature['kind'],'nokta'>, order = 10) {
    this.object.name = kind;
    this.object.visible = false;
    this.object.renderOrder = order;
  }
  protected unitsPerPixel(pos: Vector3) {
    const view=this.world.camera.matrixWorldInverse.elements;
    return this.pixel.value*Math.max(.01,-view[2]*pos.x-view[6]*pos.y-view[10]*pos.z-view[14]);
  }
  protected shader(vertex: string, fragment: string, uniforms?: Record<string, IUniform>) {
    const { uDay, uTime, uCamKm, uSunDir } = this.world.uniforms;
    const material = new ShaderMaterial({
      uniforms: { uDay, uTime: this.world.reducedMotion ? { value: 0 } : uTime,
        uCamKm, uSunDir, uAlpha: this.alpha, uPixel: this.pixel, ...uniforms },
      transparent: true, depthWrite: false, side: DoubleSide,
      vertexShader: header + vertex, fragmentShader: header + fragment,
    });
    material.forceSinglePass = true;
    return material;
  }
  protected batch(old: InstancedMesh | undefined, geometry: BufferGeometry, material: ShaderMaterial, count = this.sites.length, order = 0) {
    if (old) { this.object.remove(old); dispose(old); }
    const mesh = new InstancedMesh(geometry, material, Math.max(1,count));
    mesh.instanceMatrix.setUsage(DynamicDrawUsage);
    mesh.count = count;
    mesh.frustumCulled = false;
    mesh.renderOrder = order;
    this.object.add(mesh);
    return mesh;
  }
  protected quad(old: InstancedMesh | undefined, vertex: string, fragment: string, count?: number, order?: number) {
    return this.batch(old, new PlaneGeometry(), this.shader(vertex, `
    varying vec2 v;
    varying vec4 p;
    void main(){${fragment}
      ${output}
    }`), count, order);
  }
  protected stamp(mesh: InstancedMesh, i: number, pos: Vector3, a=0, b=0, c=0, d=0) {
    this.matrix.set(a,0,0,pos.x, b,1,0,pos.y, c,0,1,pos.z, d,0,0,1);
    mesh.setMatrixAt(i,this.matrix);
  }
  protected make(data: T) {
    return { data, pos: new Vector3(), shown: true } as S;
  }
  protected fix(s: S, data: T, _fresh: boolean) {
    s.data = data;
    this.sample(s);
  }
  protected sample(s: S) {
    this.world.onGround(s.data.lon,s.data.lat,32,s.pos);
  }
  update(items: T[]) {
    const previous = this.byId;
    this.byId = new Map();
    this.sites = [];
    for (const data of items) {
      const id = key(data);
      const old = previous.get(id);
      const site = old ?? this.make(data);
      this.fix(site,data,!old);
      this.byId.set(id,site);
      this.sites.push(site);
    }
    this.sampled = this.world.camKm();
    this.refresh = 0;
    this.build();
  }
  protected build() {}
  protected frame(_dt: number, _t: number, _resample: boolean) {}
  protected resampleSite(s: S) { this.sample(s); }
  /** 1 cerca, 0 en el horizonte: a ras de suelo, lo que está a cientos de km se amontonaría en una línea. */
  protected near(pos: Vector3) { const far = 70+4.5*this.world.camKm(); return clamp((far-pos.distanceTo(this.world.camera.position))/(.25*far)); }
  setVisible(on: boolean) {
    this.target = +on;
    if (on) this.object.visible = true;
  }
  tick(dt: number,t: number) {
    if (!this.target && !this.alpha.value) { this.object.visible = false; return; }
    const step = this.world.reducedMotion ? 1 : dt/.3;
    this.alpha.value = clamp(this.alpha.value + (this.target ? step : -step));
    this.object.visible = this.alpha.value > 0;
    this.pixel.value = 2/(this.world.camera.projectionMatrix.elements[5]*Math.max(1,this.world.renderer.domElement.clientHeight));
    const distance = this.world.camKm();
    if (Math.abs(distance-this.sampled) > this.sampled*.25) {
      this.sampled = distance;
      this.refresh = this.sites.length;
    }
    // Budget elevation reads across frames, even for thousands of points.
    const resample = this.refresh > 0;
    const end = Math.max(0,this.refresh-256);
    while (this.refresh>end) this.resampleSite(this.sites[--this.refresh]);
    if (this.sites.length) this.frame(dt,t,resample);
    if (this.marker) {
      const s = this.selected && this.byId.get(this.selected);
      this.marker.visible = !!s && s.shown;
      if (s && s.shown) {
        this.marker.position.copy(s.pos);
        this.marker.quaternion.copy(this.world.camera.quaternion);
        this.marker.scale.setScalar(this.unitsPerPixel(s.pos)*15);
      }
    }
  }
  select(f: Feature | null) {
    this.selected = f?.kind === this.kind ? key(f.data as PointData) : undefined;
    if (this.selected && !this.marker) {
      this.marker = new Mesh(new RingGeometry(.88,1,64),this.shader(`
        varying float r;
        void main(){r=length(position.xy); gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}
      `,`varying float r;
        void main(){
          gl_FragColor=vec4(mix(vec3(.026,.017,.007),vec3(2.,1.62,.76),step(.919,r)),.95);
          ${output}
        }`));
      (this.marker.material as ShaderMaterial).depthTest = false; // entero, aunque el terreno pase por delante
      this.marker.renderOrder = 20;
      this.object.add(this.marker);
    }
  }
  protected result(s:S,distance:number) {
    return { feature: {kind:this.kind,data:s.data} as unknown as Feature,distance };
  }
  pick({ray}: Raycaster) {
    if (!this.target || this.alpha.value < .05) return null;
    let best = 11, distance = Infinity, hit: S | undefined;
    for (const s of this.sites) {
      if (!s.shown || s.far) continue;
      const d = this.cursor.subVectors(s.pos,ray.origin).dot(ray.direction);
      if (d<=0) continue;
      const px = Math.sqrt(ray.distanceSqToPoint(s.pos))/this.unitsPerPixel(s.pos);
      if (px<best || (px===best && d<distance)) {
        best = px; hit = s; distance = d;
      }
    }
    return hit ? this.result(hit,distance) : null;
  }
}
