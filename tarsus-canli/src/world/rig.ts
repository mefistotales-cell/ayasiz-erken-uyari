import * as T from 'three';
import { altToY, latToZ, lonToX } from './geo';

const D = Math.PI / 180, MIN = 7, MAX = 2600, GLIDE = 3.4;
const clamp = (v: number, a: number, b: number) => Math.min(b, Math.max(a, v));
const smooth = (a: number, b: number, v: number) => { const t = clamp((v - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };

const KEYS: Record<string, T.Vector4> = {}; // x, z, giro, inclinación
for (const [keys, x, z, turn, tilt] of [['arrowleft a', -1, 0, 0, 0], ['arrowright d', 1, 0, 0, 0], ['arrowup w', 0, -1, 0, 0], ['arrowdown s', 0, 1, 0, 0], ['q', 0, 0, -1, 0], ['e', 0, 0, 1, 0], ['r', 0, 0, 0, 1], ['f', 0, 0, 0, -1]] as const) for (const k of keys.split(' ')) KEYS[k] = new T.Vector4(x, z, turn, tilt);

/** Cámara de mapa: arrastrar mueve, rueda acerca al cursor, botón derecho o dos dedos giran e inclinan. */
export class Rig {
  target = new T.Vector3(); km = 1200; az = 0; tilt = 0; // tilt = ajuste del usuario sobre la inclinación automática
  private goal = { x: 0, z: 0, km: 1200, az: 0, tilt: 0 };
  private flight: { t: number; dur: number; from: number[]; to: number[]; hop: number } | null = null;
  private ptr = new Map<number, { x: number; y: number }>();
  private grab: T.Vector3 | null = null; private pinch: { d: number; a: number; y: number } | null = null;
  private ray = new T.Raycaster(); private plane = new T.Plane(new T.Vector3(0, 1, 0), 0); private v = new T.Vector2();
  private next = new T.PerspectiveCamera(); private there = new T.Vector3();
  moved = 0; busy = false;
  /** Velocidad del arrastre (unidades/s) para soltar con inercia, y teclas apretadas. */
  private vel = { x: 0, z: 0, at: 0 }; private glide = false; private held = new Set<string>(); private push = new T.Vector4(0, 0, 0, 0);
  onInteract = () => {};

  constructor(private cam: T.PerspectiveCamera, private el: HTMLElement, private ground: (x: number, z: number) => number, private reduced: boolean) {
    el.style.touchAction = 'none';
    el.addEventListener('contextmenu', (e) => e.preventDefault());
    el.addEventListener('pointerdown', (e) => this.down(e)); el.addEventListener('pointermove', (e) => this.move(e));
    for (const n of ['pointerup', 'pointercancel'] as const) el.addEventListener(n, (e) => { this.release(e.timeStamp); this.ptr.delete(e.pointerId); this.grab = null; this.pinch = null; this.busy = this.ptr.size > 0; });
    el.addEventListener('wheel', (e) => { e.preventDefault(); this.stop(); this.onInteract(); const k = e.deltaMode ? 16 : 1; this.zoomAt(Math.exp(clamp(e.deltaY * k, -240, 240) * (e.ctrlKey ? 0.009 : 0.0016)), e.clientX, e.clientY); }, { passive: false });
    window.addEventListener('keydown', (e) => this.key(e)); window.addEventListener('keyup', (e) => this.held.delete(e.key.toLowerCase())); window.addEventListener('blur', () => this.held.clear());
  }
  /** Al soltar, el mapa sigue con la velocidad que llevaba la mano y se frena solo. */
  private release(now: number) {
    const v = this.vel, s = Math.hypot(v.x, v.z); if (!this.grab || this.reduced || now - v.at > 70 || s < this.km * 0.12) return;
    const k = Math.min(1, (this.km * 3.2) / s) / GLIDE; this.goal.x = this.target.x + v.x * k; this.goal.z = this.target.z + v.z * k; this.glide = true;
  }
  private stop() { if (this.glide) { this.glide = false; this.goal.x = this.target.x; this.goal.z = this.target.z; } if (this.flight) { this.flight = null; this.sync(); } }
  private sync() { Object.assign(this.goal, { x: this.target.x, z: this.target.z, km: this.km, az: this.az, tilt: this.tilt }); }
  private hit(cx: number, cy: number, y: number) {
    const r = this.el.getBoundingClientRect(); this.v.set(((cx - r.left) / r.width) * 2 - 1, -((cy - r.top) / r.height) * 2 + 1);
    this.ray.setFromCamera(this.v, this.cam); this.plane.constant = -y;
    const p = this.ray.ray.intersectPlane(this.plane, new T.Vector3()); return p && p.distanceTo(this.cam.position) < this.km * 6 ? p : null;
  }
  private down(e: PointerEvent) {
    this.el.setPointerCapture(e.pointerId); this.el.focus({ preventScroll: true }); this.stop(); this.onInteract();
    this.ptr.set(e.pointerId, { x: e.clientX, y: e.clientY }); this.moved = 0; this.busy = true; this.vel = { x: 0, z: 0, at: e.timeStamp };
    this.grab = this.ptr.size === 1 && e.button === 0 && !e.ctrlKey && !e.shiftKey ? this.hit(e.clientX, e.clientY, this.target.y) : null;
    this.pinch = null;
  }
  private move(e: PointerEvent) {
    const p = this.ptr.get(e.pointerId); if (!p) return;
    const dx = e.clientX - p.x, dy = e.clientY - p.y; this.moved += Math.abs(dx) + Math.abs(dy); p.x = e.clientX; p.y = e.clientY;
    if (this.ptr.size === 2) {
      const [a, b] = [...this.ptr.values()] as [{ x: number; y: number }, { x: number; y: number }];
      const d = Math.hypot(a.x - b.x, a.y - b.y), an = Math.atan2(b.y - a.y, b.x - a.x), y = (a.y + b.y) / 2;
      if (this.pinch) { this.zoomAt(this.pinch.d / d, (a.x + b.x) / 2, y); let da = an - this.pinch.a; if (da > Math.PI) da -= 2 * Math.PI; if (da < -Math.PI) da += 2 * Math.PI; this.goal.az -= da; this.goal.tilt = clamp(this.goal.tilt - (y - this.pinch.y) * 0.004, -1, 0.5); }
      this.pinch = { d, a: an, y }; return;
    }
    if (this.grab) { const q = this.hit(e.clientX, e.clientY, this.target.y); if (q) {
      const mx = this.grab.x - q.x, mz = this.grab.z - q.z, v = this.vel, dt = (e.timeStamp - v.at) / 1000, f = v.at && dt < 0.12 ? 0.45 : 1;
      if (v.at && dt > 0.001) { v.x += (mx / dt - v.x) * f; v.z += (mz / dt - v.z) * f; } v.at = e.timeStamp;
      this.goal.x = this.target.x + mx; this.goal.z = this.target.z + mz; this.target.x = this.goal.x; this.target.z = this.goal.z; this.place(); } }
    else { this.goal.az -= dx * 0.005; this.goal.tilt = clamp(this.goal.tilt + -dy * 0.004, -1, 0.5); }
  }
  private key(e: KeyboardEvent) {
    if (e.metaKey || e.ctrlKey || e.altKey || (e.target as HTMLElement | null)?.closest?.('input, textarea, select, dialog')) return;
    const k = e.key.toLowerCase();
    if (k === '+' || k === '-') { e.preventDefault(); this.onInteract(); this.zoom(k === '+' ? 0.75 : 1.33); }
    else if (k in KEYS) { e.preventDefault(); this.onInteract(); if (!this.held.size) this.stop(); this.held.add(k); }
  }
  /** Teclas mantenidas: arranque y frenada suaves, como un personaje que echa a andar. */
  private walk(dt: number) {
    const w = this.push, g = this.goal, a = new T.Vector4(0, 0, 0, 0); for (const k of this.held) a.add(KEYS[k]!);
    w.lerp(a.clampScalar(-1, 1), this.reduced ? 1 : 1 - Math.exp(-dt * 9)); if (w.lengthSq() < 1e-5) return;
    const s = this.km * 0.85 * dt, c = Math.cos(this.az), n = Math.sin(this.az);
    g.x += (w.x * c + w.y * n) * s; g.z += (w.y * c - w.x * n) * s; g.az += w.z * dt * 1.5; g.tilt = clamp(g.tilt + w.w * dt * 0.8, -1, 0.5);
  }
  private zoomAt(f: number, cx: number, cy: number) {
    const p = this.hit(cx, cy, this.target.y), k = clamp(this.goal.km * f, MIN, MAX), r = 1 - k / this.goal.km; this.goal.km = k;
    if (p) { this.goal.x += (p.x - this.goal.x) * r; this.goal.z += (p.z - this.goal.z) * r; }
  }
  zoom(f: number) { this.stop(); this.goal.km = clamp(this.goal.km * f, MIN, MAX); }
  north() { this.stop(); this.az = Math.atan2(Math.sin(this.az), Math.cos(this.az)); this.goal.az = 0; this.goal.tilt = 0; }
  set(lon: number, lat: number, km: number, az = 0, tilt = 0) { this.target.set(lonToX(lon), 0, latToZ(lat)); Object.assign(this, { km, az, tilt }); this.sync(); this.place(); }
  flyTo(lon: number, lat: number, km = this.goal.km, az = 0, tilt = 0) {
    if (this.reduced) { this.set(lon, lat, km, az, tilt); return; }
    const x = lonToX(lon), z = latToZ(lat), L = Math.hypot(x - this.target.x, z - this.target.z);
    this.az = Math.atan2(Math.sin(this.az), Math.cos(this.az));
    const top = Math.max(this.km, km), hop = L > top * 0.9 ? Math.log(Math.min(MAX, L * 1.15) / top) : 0;
    this.flight = { t: 0, dur: clamp(0.9 + Math.log2(1 + L / 60) * 0.32 + Math.abs(Math.log2(km / this.km)) * 0.2, 1, 4.2), from: [this.target.x, this.target.z, Math.log(this.km), this.az, this.tilt], to: [x, z, Math.log(km), az, tilt], hop: Math.max(0, hop) };
  }
  update(dt: number) {
    if (this.flight) {
      const f = this.flight; f.t = Math.min(1, f.t + dt / f.dur);
      const e = f.t < 0.5 ? 4 * f.t ** 3 : 1 - (-2 * f.t + 2) ** 3 / 2, l = (i: number) => f.from[i]! + (f.to[i]! - f.from[i]!) * e;
      this.target.x = l(0); this.target.z = l(1); this.km = Math.exp(l(2) + f.hop * Math.sin(Math.PI * e)); this.az = l(3); this.tilt = l(4);
      if (f.t >= 1) { this.flight = null; } this.sync();
    } else {
      this.walk(dt); const g = this.goal; g.x = clamp(g.x, lonToX(33.95), lonToX(35.9)); g.z = clamp(g.z, latToZ(37.72), latToZ(36.15));
      const ease = (r: number) => (this.reduced ? 1 : 1 - Math.exp(-dt * r)), k = ease(9), m = this.glide ? ease(GLIDE) : k;
      this.target.x += (g.x - this.target.x) * m; this.target.z += (g.z - this.target.z) * m; if (this.glide && Math.hypot(g.x - this.target.x, g.z - this.target.z) < this.km * 0.0008) this.glide = false;
      this.az += (g.az - this.az) * k; this.tilt += (g.tilt - this.tilt) * k;
      this.km = Math.exp(Math.log(this.km) + (Math.log(g.km) - Math.log(this.km)) * k);
    }
    const y = altToY(this.ground(this.target.x, this.target.z)); this.target.y += (y - this.target.y) * (1 - Math.exp(-dt * 5));
    this.place();
  }
  /** Nadie toca nada y la cámara ya ha llegado. */
  get still() {
    const g = this.goal;
    return !this.flight && !this.ptr.size && !this.held.size && Math.hypot(g.x - this.target.x, g.z - this.target.z) < this.km * 1e-3 && Math.abs(Math.log(g.km / this.km)) + Math.abs(g.az - this.az) + Math.abs(g.tilt - this.tilt) < 1e-3;
  }
  private place(cam = this.cam, at = this.target, km = this.km, az = this.az, tilt = this.tilt) {
    // De lejos casi cenital; de cerca, a ras de paisaje
    const auto = 63 - 25 * smooth(Math.log(25), Math.log(1250), Math.log(km));
    const p = clamp(auto * D + tilt, 0.02, 80 * D), s = Math.sin(p) * km;
    cam.position.set(at.x + Math.sin(az) * s, at.y + Math.cos(p) * km, at.z + Math.cos(az) * s);
    const floor = altToY(this.ground(cam.position.x, cam.position.z)) + km * 0.05 + 0.15; if (cam.position.y < floor) cam.position.y = floor;
    cam.near = Math.max(0.05, km * 0.03); cam.far = km * 12 + 900; cam.updateProjectionMatrix();
    cam.lookAt(at); cam.updateMatrixWorld();
  }
  /** Durante un vuelo, la cámara ya puesta en el destino: sirve para ir pidiendo ese terreno antes de llegar. */
  ahead(): T.PerspectiveCamera | null {
    if (!this.flight) return null; const [x, z, km, az, tilt] = this.flight.to as [number, number, number, number, number];
    this.next.copy(this.cam); this.place(this.next, this.there.set(x, altToY(this.ground(x, z)), z), Math.exp(km), az, tilt); return this.next;
  }
}
