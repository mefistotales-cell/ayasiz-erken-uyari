import { Raycaster, Vector2 } from 'three';
import type { Ayaz, Feature, FuenteEstatica, LayerId, Mahalle, RasterId, Yer, YerTahmin } from '../shared/contract';
import { poll } from './data/store';
import { rasterStatus } from './data/vigencia';
import { createLayers } from './layers/index';
import type { LayerView } from './world/types';
import { createStage } from './world/index';
import { xToLon, zToLat } from './world/geo';
import { mount } from './ui/index';
import type { Actions, AppState, ToggleId, UI, View } from './ui/types';
import { inside } from './game/facts';
import { deal, load, save, today, visit } from './game/index';
import { hourDecimal } from './ui/format';

const canvas = document.querySelector<HTMLCanvasElement>('#mapa')!;
const RASTERS: RasterId[] = ['bulut', 'yagmur', 'simsek'];
/** Uzaklık sahne birimindedir: 10 birim 1 km. */
const VIEWS: Record<View, [lon: number, lat: number, km: number, az?: number, tilt?: number]> = {
  ilce: [34.85, 37.055, 1180], merkez: [34.895, 36.917, 75, 0.1], ova: [35.0, 36.84, 300], kiyi: [34.9, 36.755, 190, -0.15],
  berdan: [34.879, 36.985, 120, 0.1], pamukluk: [34.681, 37.078, 120, 0.2], gulek: [34.787, 37.287, 150, 0.25], bolkar: [34.64, 37.375, 190, 0.35],
};
const state: AppState = {
  layers: {}, rasterTimes: {}, light: 'ahora', selected: null, yerler: [], mahalleler: [], fuentes: [], ready: false, progress: 0, game: load(), saved: true, tahmin: {}, busy: false,
  visible: { bulut: true, yagmur: true, simsek: true, ayaz: true, hava: false, yangin: true, deprem: true, olcum: true, ortu: false, ucak: true, yerler: true, mahalleler: true },
};
let dirty = true;
const changed = () => { dirty = true; };
const json = <T>(u: string, d: T): Promise<T> => fetch(u).then((r) => (r.ok ? (r.json() as Promise<T>) : d)).catch(() => d);
/** Vazgeçilmez bir dosyayı gelene kadar ister. */
const insist = <T>(u: string, use: (x: T) => void) => void json<T | null>(u, null).then((x) => { if (x) { use(x); changed(); } else setTimeout(insist, 45_000, u, use); });

let stage: Awaited<ReturnType<typeof createStage>>;
let views: ReturnType<typeof createLayers>;
let ui: UI;
const view = (id: ToggleId) => (views as unknown as Partial<Record<ToggleId, LayerView<unknown>>>)[id];

const actions: Actions = {
  toggle(id, on = !state.visible[id]) {
    state.visible[id] = on;
    if (id === 'ortu') stage.toggles.ortu = on; else if (id in stage.toggles) syncRasters(); else view(id)?.setVisible(on);
    changed();
  },
  setLight(l) { state.light = l; changed(); },
  select(f) {
    state.selected = f; for (const v of Object.values(views) as LayerView<unknown>[]) v.select?.(f);
    if (f?.kind === 'yer') forecast(f.data.id);
    changed(); link();
  },
  visit(c) {
    // Zaten yakınsa ve yer görünüyorsa kamera uzaklaşmaz
    const km = c.tur === 'merkez' ? 62 : c.tur === 'sehir' ? 15 : 24, r = stage.rig, near = r.km < km * 1.7;
    r.flyTo(c.lon, c.lat, near ? r.km : km, near ? r.az : 0, near ? r.tilt : 0.2); play({ kind: 'yer', data: c });
  },
  open(f, km) { const { lon, lat } = f.data; if (f.kind in state.visible) actions.toggle(f.kind as ToggleId, true); stage.rig.flyTo(lon, lat, km); play(f); },
  view(v) { stage.rig.flyTo(...fit(v)); },
  zoom: (f) => stage.rig.zoom(1 / f),
  north: () => stage.rig.north(),
};
/** Bir yerin kendi hava tahmini: kartı açılınca istenir, 30 dakikada bir tazelenir. */
const asking = new Set<string>();
function forecast(id: string) {
  const t = state.tahmin[id]; if (asking.has(id) || (t && Date.now() - Date.parse(t.fetchedAt) < 1800e3)) return;
  asking.add(id);
  void json<YerTahmin | null>(`api/yer?id=${id}`, null).then((x) => { asking.delete(id); if (x) state.tahmin[id] = x; else { state.tahmin[id] ??= null; setTimeout(() => { if (state.selected?.kind === 'yer' && state.selected.data.id === id) forecast(id); }, 45_000); } changed(); });
}
/** Ayaz noktasını içinde olduğu mahallenin alanıyla boyar; merkez noktası bütün şehir mahallelerini. */
const paintAreas = (items: Ayaz[]): Ayaz[] => items.map((a) => ({ ...a, polygons: a.id === 'tarsus' ? state.mahalleler.filter((m) => m.sinir === 'osm').flatMap((m) => m.rings) : state.mahalleler.find((m) => m.code === a.mah)?.rings ?? [] }));
/** Kişinin yaptığı seçim: kartı açar, yeni bir mahalle açabilir ya da görev bitirebilir. */
function play(f: Feature | null) {
  actions.select(f); if (!f) return;
  const r = visit(state.game, f, state); state.game = r.next; state.saved = save(r.next); views.yerler.found(r.next.mahalleler); views.mahalleler.found(r.next.mahalleler, r.events.find((e) => e.type === 'mahalle')?.code); changed(); ui.celebrate(r.events);
}
/** Günün görevlerini, seçecek veri gelince dağıtır; sonra hedefi kalmayan var mı diye yeniden bakar. */
function missions(force: boolean) {
  if (!state.yerler.length || !(force || state.game.dia.fecha === today() || ['hava', 'ucak', 'deprem', 'yangin', 'ayaz', 'olcum'].every((l) => state.layers[l as LayerId]))) return;
  const next = deal(state.game, today(), state); if (next !== state.game) { state.game = next; state.saved = save(next); changed(); }
}
/** Çok eski görüntü şu anınmış gibi çizilmez. */
function syncRasters() { for (const r of RASTERS) stage.toggles[r] = state.visible[r] && rasterStatus(state.rasterTimes[r], Date.now()) !== 'stale'; }
/** Dar ekranda aynı alan sığsın diye daha uzaktan; geniş ekranda sol sütunun açık bıraktığı yere ortalanır. */
function fit(v: View): (typeof VIEWS)[View] {
  const [lon, lat, km, az, tilt] = VIEWS[v], oran = innerWidth / innerHeight, k = Math.min(1.9, Math.max(1, (v === 'ilce' ? 0.8 : 1.3) / oran));
  return v === 'ilce' && innerWidth >= 900 ? [lon - 0.1, lat, km, az, tilt] : [lon, lat, km * k, az, tilt];
}

// --- Paylaşılabilir adres: #boylam,enlem,uzaklık,dönüş
let linkTimer = 0;
function link() { clearTimeout(linkTimer); linkTimer = window.setTimeout(() => { const r = stage.rig, p = where(); history.replaceState(null, '', `#${p.lon.toFixed(3)},${p.lat.toFixed(3)},${Math.round(r.km)}${Math.abs(r.az) > 0.05 ? `,${r.az.toFixed(2)}` : ''}`); }, 700); }
const where = () => ({ lon: xToLon(stage.rig.target.x), lat: zToLat(stage.rig.target.z) });
function fromLink(): boolean { const n = location.hash.slice(1).split(',').map(Number); if (n.length < 3 || n.some((v) => !Number.isFinite(v))) return false; stage.rig.set(n[0]!, n[1]!, Math.min(2600, Math.max(7, n[2]!)), n[3] ?? 0); return true; }

/** Elle seçilen saat → bugünün o anı (TSİ). */
function clock(): Date {
  const now = new Date(); if (state.light === 'ahora') return now;
  return new Date(now.getTime() + (state.light - hourDecimal(now)) * 3600e3);
}

function pickAt(x: number, y: number): Feature | null {
  const ray = new Raycaster(); ray.setFromCamera(new Vector2((x / innerWidth) * 2 - 1, -(y / innerHeight) * 2 + 1), stage.camera);
  let best: { feature: Feature; distance: number } | null = null;
  for (const [id, v] of Object.entries(views) as [ToggleId, LayerView<unknown>][]) {
    if (!state.visible[id]) continue;
    const h = v.pick?.(ray); if (h && (!best || h.distance < best.distance)) best = h;
  }
  return best?.feature ?? null;
}
function place(x: number, y: number): Feature | null {
  const p = stage.screenToGround(x, y); return p && spot(p);
}
function spot(p: { lon: number; lat: number }): Feature | null {
  const m = state.mahalleler.find((b) => inside(p, b.rings)); if (!m) return null;
  let near: Yer | null = null, d = Infinity; const k = Math.cos((p.lat * Math.PI) / 180);
  for (const c of state.yerler) { const e = ((c.lon - p.lon) * k) ** 2 + (c.lat - p.lat) ** 2; if (e < d) { d = e; near = c; } }
  return { kind: 'nokta', data: { ...p, elevationM: Math.round(stage.groundAt(p.lon, p.lat)), biome: stage.biomeAt(p.lon, p.lat), mahalle: m, nearest: near } };
}

/** Örtü ya da yer adları gelmeden bir noktaya dokunulduysa kartı kendiliğinden tamamlanır. */
function again() { const f = state.selected; if (f?.kind === 'nokta') { const { lon, lat } = f.data, now = spot({ lon, lat }); if (now) play(now); } }

async function start() {
  ui = mount(document.querySelector<HTMLElement>('#ui')!, actions);
  const paint = () => { if (dirty) { dirty = false; ui.render(state); } };
  paint();
  const cekim = import.meta.env.DEV && new URLSearchParams(location.search).has('film');
  try { stage = await createStage(canvas, cekim ? await json<Record<string, string[]>>('film/tiles.json', {}) : undefined); }
  catch (e) { console.error(e); document.body.insertAdjacentHTML('beforeend', '<p style="position:fixed;inset:auto 0 12%;z-index:99;text-align:center;color:#f4efe4;font:16px system-ui;padding:0 24px">Bu tarayıcı 3B haritayı çizemiyor. Chrome, Safari, Edge ya da Firefox\'un yeni bir sürümünü dene.</p>'); return; }
  stage.clock = clock;
  views = createLayers(stage);
  for (const v of Object.values(views) as LayerView<unknown>[]) stage.scene.add(v.object);
  for (const [id, on] of Object.entries(state.visible) as [ToggleId, boolean][]) if (!(id in stage.toggles)) view(id)?.setVisible(on);
  const linked = fromLink(); if (!linked) { const f = fit('ilce'); stage.rig.set(f[0], f[1], f[2] * 1.5, -0.25); }

  poll((id) => id !== 'hal' && !state.visible[id], (id, layer) => {
    if (id === 'ayaz') layer = { ...layer, items: paintAreas(layer.items as Ayaz[]) } as never;
    (state.layers as Record<LayerId, unknown>)[id] = layer;
    if (id !== 'hal') view(id)?.update(layer.items);
    // Açık kart yeni veriyi izler; o şey artık yoksa kapanır.
    const sel = state.selected;
    if (sel && sel.kind === id) { const now = (layer.items as { id: string }[]).find((i) => i.id === (sel.data as { id: string }).id); if (now) state.selected = { kind: id, data: now } as unknown as Feature; else actions.select(null); }
    missions(false); changed();
  });
  let asked = 0;
  const rasters = () => {
    if (document.hidden) return;
    syncRasters(); changed(); if (Date.now() - asked < 290_000) return; asked = Date.now();
    for (const r of RASTERS) stage.refresh(r).then((t) => { state.rasterTimes[r] = t; }).catch((e) => { state.rasterTimes[r] ??= null; asked = Date.now() - 230_000; console.warn(`${r} katmanı yok:`, String(e)); }).finally(() => { syncRasters(); changed(); });
  };
  /** Haritayı göstermek için gerekmeyen her şey arazi yerine oturana kadar bekler; ağı ondan çalmaz. */
  let on = false;
  const live = () => {
    if (on) return; on = true;
    insist<Yer[]>('data/yerler.json', (c) => { state.yerler = c; views.yerler.update(c); views.yerler.found(state.game.mahalleler); missions(false); again(); });
    insist<{ mahalleler: Mahalle[] }>('geo/mahalleler.json', (b) => {
      state.mahalleler = b.mahalleler; views.mahalleler.update(b.mahalleler as never); views.mahalleler.found(state.game.mahalleler);
      const a = state.layers.ayaz; if (a) { a.items = paintAreas(a.items); views.ayaz.update(a.items); }
      again();
    });
    void json<FuenteEstatica[]>('data/kaynaklar.json', []).then((f) => { state.fuentes = f; changed(); });
    stage.extras(again); rasters(); setInterval(rasters, 60_000); document.addEventListener('visibilitychange', rasters);
  };
  setTimeout(live, 8000);

  // Tıklama mı sürükleme mi
  canvas.addEventListener('click', (e) => { if (stage.rig.moved > 6) return; const f = pickAt(e.clientX, e.clientY) ?? place(e.clientX, e.clientY); if (f?.kind === 'yer') actions.visit(f.data); else play(f); });
  canvas.addEventListener('dblclick', (e) => { const p = stage.screenToGround(e.clientX, e.clientY); if (p) stage.rig.flyTo(p.lon, p.lat, stage.rig.km * 0.4, stage.rig.az, stage.rig.tilt); });
  let hover = { x: 0, y: 0, dirty: false };
  canvas.addEventListener('pointermove', (e) => { if (e.pointerType === 'mouse') hover = { x: e.clientX, y: e.clientY, dirty: true }; });
  window.addEventListener('keydown', (e) => { if (e.key === 'Escape' && state.selected && !document.querySelector('dialog[open]')) actions.select(null); });

  const cover = () => { stage.covered = [...document.querySelectorAll('#ui .ev-surface, #ui .ev-card')].map((e) => e.getBoundingClientRect()).filter((r) => r.width && r.height);
    const card = innerWidth < 900 && state.selected && document.querySelector('#ui .ev-card')?.getBoundingClientRect(); stage.low = card && card.width > innerWidth * 0.7 ? innerHeight - card.top : 0; };
  // Tanıtım filmi yalnız geliştirme sunucusunda: kareleri tools/film/cek.mjs ister, harita kendi kendine çizmez
  if (cekim) {
    for (const k of ['ayaz', 'olcum', 'yangin', 'deprem', 'ucak', 'bulut', 'yagmur', 'simsek'] as ToggleId[]) actions.toggle(k, false);
    stage.camera.clearViewOffset(); document.querySelector<HTMLElement>('#ui')!.hidden = true; live();
    const tik = (dt: number) => { for (const [id, v] of Object.entries(views) as [ToggleId, LayerView<unknown>][]) if (v.object.visible || state.visible[id]) v.tick?.(dt, stage.uniforms.uTime.value); };
    await (await import('./film')).film(stage, { mahalleler: views.mahalleler as never, yerler: views.yerler, tik }, () => state.mahalleler, () => state.yerler); return;
  }
  let last = performance.now(), n = 0, based = 0;
  stage.renderer.setAnimationLoop((t) => {
    // Kamera dururken 30 kare yeter: işin ve pilin yarısı
    if (state.ready && !state.busy && stage.rig.still && t - last < 30) return;
    const dt = Math.min(0.1, Math.max(0, (t - last) / 1000)); last = t;
    stage.frame(dt);
    for (const [id, v] of Object.entries(views) as [ToggleId, LayerView<unknown>][]) if (v.object.visible || state.visible[id]) v.tick?.(dt, stage.uniforms.uTime.value);
    if (!state.ready) { const p = stage.progress(); if (p !== state.progress) { state.progress = p; changed(); } if (p >= 1 && !based) { based = t; live(); } if (based && (!stage.terrain.stats().queue || t - based > 3500)) { state.ready = true; changed(); if (!linked) stage.rig.flyTo(...fit('ilce')); } }
    if (++n % 4 === 0) { if (hover.dirty && stage.rig.still) { hover.dirty = false; canvas.style.cursor = pickAt(hover.x, hover.y) ? 'pointer' : ''; } if (n % 48 === 0 && state.ready) link(); if (n % 12 === 0) cover(); }
    if (n % 12 === 0) { const b = stage.terrain.stats().queue > 2; if (b !== state.busy) { state.busy = b; changed(); } if (n % 1800 === 0) missions(true); }
    ui.frame(stage.rig.az);
    paint();
  });
  setTimeout(() => missions(true), 15_000);
}
void start();
