import * as T from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { BIOMES } from '../../shared/contract';
import { altToY, BOX, lonToX, latToZ, sun, xToLon, zToLat } from './geo';
import { noiseTexture } from './noise';
import { Terrain, type Manifest } from './terrain';
import { Clouds, CLOUD_Y, noise3D } from './clouds';
import { Weather } from './weather';
import { light, sky } from './sky';
import { Rig } from './rig';
import { Flora } from './flora';
import { Yapilar } from './yapilar';
import * as R from './rasters';
import type { World } from './types';

export interface Stage extends World {
  rig: Rig; terrain: Terrain;
  /** 'ahora' o una fecha con la hora elegida. */
  clock: () => Date;
  toggles: { bulut: boolean; yagmur: boolean; simsek: boolean; ortu: boolean };
  biomeAt(lon: number, lat: number): number;
  screenToGround(x: number, y: number): { lon: number; lat: number } | null;
  /** Biomas y kar: se piden cuando el terreno ya está puesto. */
  extras(ready: () => void): void;
  refresh(id: 'bulut' | 'yagmur' | 'simsek'): Promise<string | null>;
  /** Píxeles que tapa por abajo la ficha abierta en móvil: el mapa se centra en lo que queda libre. */
  low: number;
  frame(dt: number): void; progress(): number;
}

/** `ek`: filmin daha ince zemin karoları (yalnız geliştirmede, public/film). */
export async function createStage(canvas: HTMLCanvasElement, ek?: Manifest['img']): Promise<Stage> {
  const coarse = matchMedia('(pointer: coarse)').matches, reduced = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const renderer = new T.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance' });
  renderer.setPixelRatio(Math.min(devicePixelRatio, coarse ? 1.5 : 1.6)); renderer.toneMapping = T.ACESFilmicToneMapping; renderer.toneMappingExposure = 0.82;
  const scene = new T.Scene(), camera = new T.PerspectiveCamera(33, 1, 1, 9000);
  const box = new T.Vector4(BOX.x0, BOX.z0, BOX.x1 - BOX.x0, BOX.z1 - BOX.z0);
  const dark = () => { const t = new T.DataTexture(new Uint8Array([0]), 1, 1, T.RedFormat); t.needsUpdate = true; return t; };

  const loading = Promise.all([
    fetch('geo/tiles.json').then((r) => r.json() as Promise<Manifest>), R.global('geo/mask.webp'), R.relief('geo/base-h.webp'),
  ]);
  const noise = noiseTexture(), vol = noise3D(); // se calculan mientras llega lo de arriba
  const [manifest, mask, relief] = await loading; if (ek) Object.assign(manifest.img, ek);
  for (let i = 0; i < relief.m.length; i++) relief.half[i] = T.DataUtils.toHalfFloat(altToY(relief.m[i]!));
  const rel = new T.DataTexture(relief.half, relief.w, relief.h, T.RedFormat, T.HalfFloatType); rel.internalFormat = 'R16F'; rel.magFilter = rel.minFilter = T.LinearFilter; rel.needsUpdate = true;
  mask.wrapS = mask.wrapT = T.ClampToEdgeWrapping;
  const lut = BIOMES.map((b) => new T.Vector3(...(b ? new T.Color(b.color).toArray() : [0, 0, 0])).addScalar(0));
  const v3 = () => ({ value: new T.Vector3() });
  const u = {
    uTime: { value: 0 }, uDay: { value: 1 }, uCamKm: { value: 1200 }, uSunDir: { value: new T.Vector3(0, 1, 0) }, uHaze: v3(), uSunCol: v3(), uSkyAmb: v3(), uZenith: v3(),
    uBox: { value: box }, uNoise: { value: noise }, uMask: { value: mask }, uRelief: { value: rel },
    uNight: { value: dark() as T.Texture }, uBiome: { value: dark() as T.Texture }, uClouds: { value: dark() as T.Texture }, uRain: { value: dark() as T.Texture }, uSnow: { value: dark() as T.Texture },
    uLut: { value: lut.map((c) => new T.Vector3(Math.sqrt(c.x), Math.sqrt(c.y), Math.sqrt(c.z))) },
    uBiomeOn: { value: 0 }, uCloudOn: { value: 0 }, uRainOn: { value: 0 }, uSnowOn: { value: 0 }, uCloudY: { value: CLOUD_Y }, uShadowQ: { value: coarse ? 0 : 1 }, uTexKm: { value: 1 },
  };
  const terrain = new Terrain(u, manifest, coarse ? 4 : 8, coarse ? 0.36 : 0.25);
  const clouds = new Clouds(u, coarse ? 14 : 20, vol), weather = new Weather(u, clouds, reduced);
  scene.add(sky(u), terrain.group, clouds.mesh, weather.group); terrain.upload = (t) => renderer.initTexture(t);

  const coarseH = (x: number, z: number) => {
    const a = Math.round(((x - BOX.x0) / box.z) * relief.w), b = Math.round(((z - BOX.z0) / box.w) * relief.h);
    return a >= 0 && b >= 0 && a < relief.w && b < relief.h ? relief.m[b * relief.w + a]! : 0;
  };
  const groundXZ = (x: number, z: number) => terrain.height(x, z) ?? coarseH(x, z);
  const rig = new Rig(camera, canvas, groundXZ, reduced);

  const rt = new T.WebGLRenderTarget(1, 1, { type: T.HalfFloatType, samples: 4 });
  const composer = new EffectComposer(renderer, rt), bloom = new UnrealBloomPass(new T.Vector2(1, 1), 0.3, 0.55, 0.9);
  // Revelado final: sombras hacia el verde azulado, luces cálidas, color más vivo de día y bordes algo más oscuros.
  const develop = new OutputPass(); develop.needsSwap = false; (develop.uniforms as Record<string, T.IUniform>).uDay = u.uDay;
  develop.material.fragmentShader = develop.material.fragmentShader.replace('varying vec2 vUv;', 'varying vec2 vUv; uniform float uDay;').replace(/}\s*$/, `
    vec3 c = gl_FragColor.rgb; float l = dot(c, vec3(.299, .587, .114)), sat = max(c.r, max(c.g, c.b)) - min(c.r, min(c.g, c.b));
    vec3 tone = mix(vec3(.9, 1.01, 1.06), vec3(1.), smoothstep(.1, .6, l));
    tone *= mix(vec3(1.), vec3(1.04, 1.01, .95), smoothstep(.02, .2, c.r - c.b) * smoothstep(.3, .8, l)); c *= tone;
    c = mix(vec3(l), c, 1. + uDay * .3 * (1. - sat));
    c = mix(c, smoothstep(-.06, 1.04, c), .45 * uDay);
    vec2 q = vUv - .5; c *= 1. - dot(q, q) * .32;
    gl_FragColor.rgb = c;
  }`);
  composer.addPass(new RenderPass(scene, camera)); composer.addPass(bloom); composer.addPass(develop);
  let lift = 14;
  const resize = () => { const w = innerWidth, h = innerHeight; renderer.setSize(w, h, false); composer.setPixelRatio(renderer.getPixelRatio()); composer.setSize(w, h); clouds.resize(w * renderer.getPixelRatio(), h * renderer.getPixelRatio()); camera.aspect = w / h;
    // Centra el mapa en el hueco que dejan los paneles
    if (w >= 900) camera.setViewOffset(w, h, -150, -8, w, h); else camera.setViewOffset(w, h, 0, lift, w, h); };
  addEventListener('resize', resize); resize();
  // Calidad adaptable: si el equipo no llega a ~28 fps se recorta (por encima puede ser el ahorro de batería, que limita a 30), en este orden, resolución hasta 1x, pasos de nube, sombras y resolución por debajo de 1x.
  let slow = 0, seen = 0;
  const adapt = (dt: number) => {
    if (dt > 0.09) return; // pestaña en segundo plano o parón de carga
    seen++; if (dt > 0.036) slow++;
    if (seen < 90) return;
    if (slow > 60) {
      const r = renderer.getPixelRatio(), ratio = (v: number) => { renderer.setPixelRatio(v); resize(); }, steps = clouds.uniforms.uSteps!;
      if (r > 1) ratio(Math.max(1, r * 0.82)); else if (steps.value > 14) steps.value = 14; else if (u.uShadowQ.value) u.uShadowQ.value = 0; else if (r > 0.75) ratio(0.75);
    }
    seen = slow = 0;
  };

  let biome: { d: Uint8Array; w: number; h: number } | null = null;
  let lamps = false, snowGoal = 0; // las luces nocturnas solo se bajan cuando oscurece

  const biomeXZ = (x: number, z: number) => { if (!biome) return 0; const i = Math.floor(((x - BOX.x0) / box.z) * biome.w), j = Math.floor(((z - BOX.z0) / box.w) * biome.h); return i >= 0 && j >= 0 && i < biome.w && j < biome.h ? biome.d[j * biome.w + i]! : 0; };
  const flora = new Flora({ uniforms: u, groundXZ, biomeXZ, reduced, coarse }); scene.add(flora.group);
  const yapilar = new Yapilar({ uniforms: u, groundXZ }); scene.add(yapilar.group);

  const ray = new T.Raycaster(), dir = new T.Vector3();
  const stage: Stage = {
    scene, camera, renderer, rig, terrain, uniforms: u as World['uniforms'], reducedMotion: reduced, clock: () => new Date(),
    toggles: { bulut: true, yagmur: true, simsek: true, ortu: false },
    project: (lon, lat, alt = 0, out = new T.Vector3()) => out.set(lonToX(lon), altToY(alt), latToZ(lat)),
    groundAt: (lon, lat) => groundXZ(lonToX(lon), latToZ(lat)),
    onGround(lon, lat, lift = 0, out = new T.Vector3()) { const x = lonToX(lon), z = latToZ(lat); return out.set(x, altToY(groundXZ(x, z) + lift), z); },
    camKm: () => rig.km,
    pxToWorld: (at) => (2 * Math.tan((camera.fov * Math.PI) / 360) * Math.max(0.01, dir.copy(at).sub(camera.position).dot(camera.getWorldDirection(new T.Vector3())))) / innerHeight,
    biomeAt: (lon, lat) => biomeXZ(lonToX(lon), latToZ(lat)),
    screenToGround(x, y) {
      ray.setFromCamera(new T.Vector2((x / innerWidth) * 2 - 1, -(y / innerHeight) * 2 + 1), camera);
      const o = ray.ray.origin, d = ray.ray.direction; let t = 0; const step = rig.km / 220;
      for (let i = 0; i < 1600; i++) { t += step; const px = o.x + d.x * t, py = o.y + d.y * t, pz = o.z + d.z * t; if (py <= altToY(groundXZ(px, pz))) return { lon: xToLon(px), lat: zToLat(pz) }; }
      return null;
    },
    extras(ready) {
      const insist = (get: () => Promise<void>) => void get().catch(() => setTimeout(insist, 45_000, get));
      insist(async () => { biome = await R.bytes('geo/ortu.webp'); u.uBiome.value = R.tex(biome.d, biome.w, biome.h, false); ready(); });
      insist(async () => { u.uSnow.value = await R.snow(); snowGoal = 1; });
    },
    async refresh(id) {
      if (id === 'bulut') { const r = await R.clouds(); u.uClouds.value.dispose(); u.uClouds.value = r.texture; return r.time; }
      const r = await R.mask(id);
      if (id === 'yagmur') { u.uRain.value.dispose(); u.uRain.value = r.texture; weather.setRain(r.data, r.w, r.h); } else weather.setRays(r.data, r.w, r.h);
      return r.time;
    },
    low: 0, progress: () => terrain.loadedRoots / terrain.rootCount,
    frame(dt) {
      const goal = stage.low ? stage.low / 2 - 36 : 14;
      if (innerWidth < 900 && Math.abs(goal - lift) > 0.5) { lift = reduced ? goal : lift + (goal - lift) * Math.min(1, dt * 5); camera.setViewOffset(innerWidth, innerHeight, 0, lift, innerWidth, innerHeight); }
      if (!rig.still) adapt(dt); // en reposo se dibuja a 30 fps a propósito
      rig.update(dt); u.uTime.value += dt; u.uCamKm.value = rig.km;
      const s = sun(stage.clock(), xToLon(rig.target.x), zToLat(rig.target.z)), L = light(s.elevDeg);
      if (s.elevDeg > -4) dir.set(s.dir[0], Math.max(s.dir[1], 0.035), s.dir[2]).normalize(); else dir.set(-0.45, 0.62, -0.64).normalize(); // luna
      if (L.day < 1 && !lamps) { lamps = true; void R.global('geo/night.webp', T.RedFormat).then((t) => { u.uNight.value = t; }).catch(() => {}); }
      u.uSunDir.value.lerp(dir, Math.min(1, dt * 6)).normalize();
      const k = Math.min(1, dt * 6), a = new T.Vector3();
      u.uSunCol.value.lerp(a.set(...L.sun), k); u.uSkyAmb.value.lerp(a.set(...L.amb), k); u.uHaze.value.lerp(a.set(...L.haze), k); u.uZenith.value.lerp(a.set(...L.zenith), k); u.uDay.value += (L.day - u.uDay.value) * k;
      const to = (x: { value: number }, g: number) => { x.value += (g - x.value) * Math.min(1, dt * 4); };
      to(u.uBiomeOn, stage.toggles.ortu ? 1 : 0); to(u.uCloudOn, stage.toggles.bulut ? 1 : 0); to(u.uRainOn, stage.toggles.yagmur ? 1 : 0); to(u.uSnowOn, snowGoal);
      clouds.mesh.visible = u.uCloudOn.value > 0.01 && rig.km > 110; weather.rainOn = stage.toggles.yagmur ? 1 : 0; weather.raysOn = stage.toggles.simsek ? 1 : 0; weather.tick(dt);
      bloom.enabled = u.uDay.value < 0.97; bloom.strength = 0.06 + 0.2 * (1 - u.uDay.value); bloom.threshold = 0.35 + 0.65 * u.uDay.value;
      terrain.update(camera, rig.ahead()); if (biome && !ek) flora.tick(dt, rig.target, rig.km, camera); yapilar.tick(dt, rig.target, rig.km); clouds.render(renderer, camera); composer.render(dt);
    },
  };
  return stage;
}
