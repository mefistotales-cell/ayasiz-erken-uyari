import type { Object3D, PerspectiveCamera, Raycaster, Scene, Texture, Vector3, WebGLRenderer } from 'three';
import type { Feature } from '../../shared/contract';

/** Uniforms compartidos: usa la MISMA referencia en tus materiales (`uniforms: { uTime: world.uniforms.uTime }`). */
export interface SharedUniforms {
  uTime: { value: number };          // segundos
  uSunDir: { value: Vector3 };       // unitario, hacia el sol
  uDay: { value: number };           // 0 noche … 1 día
  uCamKm: { value: number };         // distancia cámara-objetivo en km
  uHaze: { value: Vector3 };         // color de la bruma (RGB lineal)
  uClouds: { value: Texture | null };
}
export interface World {
  scene: Scene; camera: PerspectiveCamera; renderer: WebGLRenderer;
  uniforms: SharedUniforms;
  /** Posición en la escena. altM = metros sobre el MAR; ya aplica la exageración vertical. */
  project(lon: number, lat: number, altM?: number, out?: Vector3): Vector3;
  /** Altitud real del terreno en metros (0 en el mar). */
  groundAt(lon: number, lat: number): number;
  /** project() sobre el terreno, con `liftM` metros por encima. */
  onGround(lon: number, lat: number, liftM?: number, out?: Vector3): Vector3;
  /** Distancia cámara-objetivo en km. Vista general ≈ 1100; comarca ≈ 40. */
  camKm(): number;
  /** Tamaño en unidades de escena de 1 px de pantalla a esa posición. Úsalo para marcadores de tamaño constante. */
  pxToWorld(at: Vector3): number;
  reducedMotion: boolean;
  /** Zonas de pantalla tapadas por paneles: ahí no se ponen rótulos. */
  covered?: DOMRect[];
}
/** Cada capa 3D. Una clase por archivo en src/layers. */
export interface LayerView<T> {
  readonly object: Object3D;
  update(items: T[]): void;
  setVisible(on: boolean): void;
  /** Por fotograma. dt en segundos. */
  tick?(dt: number, t: number): void;
  /** Devuelve lo que hay bajo el cursor. `ndc` está ya en el raycaster; tolerancia ~10 px. */
  pick?(ray: Raycaster): { feature: Feature; distance: number } | null;
  /** Resalta el elemento seleccionado (null = nada). */
  select?(f: Feature | null): void;
}
