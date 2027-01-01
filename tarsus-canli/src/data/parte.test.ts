import assert from 'node:assert/strict';
import { test } from 'node:test';
import { edgeKm, inside } from '../game/facts.ts';
import type { AppState } from '../ui/types.ts';
import { cuando, fmtAge, fmtDateTime, lugarSismo, natural } from '../ui/format.ts';
import { cerca, parte } from './parte.ts';

const NOW = Date.parse('2026-12-30T12:00:00Z'), iso = (h: number) => new Date(NOW + h * 3600e3).toISOString();
const box: [number, number][][] = [[[-4, 40], [-3, 40], [-3, 41], [-4, 41]]];
const pueblo = { ine: '1', name: 'Pueblo', lon: -3.5, lat: 40.5, pop: 10 }, lejos = { ine: '2', name: 'Lejos', lon: -7, lat: 38, pop: 10 };
const aviso = (id: string, zoneId: string, level: string, active: boolean) => ({ id, zoneId, zone: `Costa - ${zoneId}`, phenomenon: 'Vientos', level, active, onset: iso(active ? -1 : 5), expires: iso(9), lon: -3.5, lat: 40.5, polygons: box });
const via = (id: string, kind: string, h: number, lon = -3.5) => ({ id, kind, severity: 'alta', road: id, text: '', since: iso(h), lon, lat: 40.5 });
const foco = (id: string, frpMW: number, likelyIndustrial = false) => ({ id, frpMW, likelyIndustrial, at: iso(-3), lon: -3.6, lat: 40.5 });
const layer = (items: object[], status = 'ok') => ({ status, items, updatedAt: iso(-1), fetchedAt: iso(0) });
const state = (layers: object) => ({ yerler: [pueblo, lejos], layers }) as unknown as AppState;
const full = {
  ayaz: layer([aviso('a', 'z1', 'amarillo', true), aviso('b', 'z1', 'rojo', false), aviso('c', 'z2', 'naranja', true)]),
  yangin: layer([foco('f1', 5), foco('f2', 40), foco('fabrica', 90, true)]),
  trafico: layer([via('vieja', 'corte', -9000), via('nueva', 'corte', -2), via('golpe', 'accidente', -1), via('obra', 'obras', -1), via('antiguo', 'accidente', -3000), via('otra', 'corte', -1, 2)]),
  deprem: layer([{ id: 's', mag: 3.1, place: 'S CACÍN.GR', at: iso(-30), lon: -3.9, lat: 37 }]),
};

test('el parte cuenta lo que hay y pone primero lo urgente', () => {
  const [a, f, t, s] = parte(state(full), NOW);
  assert.deepEqual([a!.head, a!.sub, a!.level], ['2 ayaz del hava en vigor', 'El más grave, naranja; 1 previsto', 'naranja']);
  assert.deepEqual(a!.lines.map((l) => [l.sub, l.level]), [['z2', 'naranja'], ['z1', 'amarillo']]); // una línea por zona
  assert.equal(f!.head, '2 focos de calor en 24 h'); assert.deepEqual([f!.lines[0]!.title, f!.lines[0]!.sub], ['Cerca de Pueblo', 'Intensidad térmica moderada (40,0 MW)']); // la fábrica no cuenta
  assert.deepEqual([t!.head, t!.sub], ['3 cortes de carretera', 'En 24 h, 2 cortes nuevos y 1 accidente']); assert.equal(t!.lines.at(-1)!.title, 'vieja, corte'); assert.equal(t!.lines.length, 4);
  assert.deepEqual([s!.head, s!.lines[0]!.sub], ['1 terremoto en 10 días', 'Al sur de Cacín']);
});
test('si a una fuente le falta un trozo, se dice y no se da por vacío', () => {
  const roads = (partial: object) => state({ ...full, yerler: 0, trafico: { ...layer([]), partial } }), lleida = { ...lejos, ine: '3', prov: '25', lon: -6.9 };
  assert.deepEqual([parte(roads({ prov: ['25'], text: 'Sin datos de Cataluña ahora' }), NOW)[2]!].map((g) => [g.head, g.status, g.sub]), [['Carreteras', 'partial', 'Sin datos de Cataluña ahora']]);
  assert.equal(parte(roads({ prov: ['01'] }), NOW)[2]!.status, 'ok'); // un límite de siempre no es un fallo
  const at = (partial: object, c: object) => cerca({ ...roads(partial), yerler: [pueblo, lejos, lleida] } as never, c as never, NOW).gaps;
  assert.deepEqual([at({ prov: ['25'] }, lejos), at({ prov: ['25'] }, pueblo), at({}, pueblo)], [['algún corte de carretera'], [], ['algún corte de carretera']]);
});
test('sin respuesta no se dice «ninguno»', () => {
  const [a, f, t] = parte(state({ yangin: layer([], 'error'), trafico: layer([], 'ok') }), NOW);
  assert.deepEqual([a!.status, f!.status, f!.sub, t!.head], ['loading', 'error', 'La fuente no responde ahora', 'Ningún corte de carretera']);
});
test('lo que pasa cerca de un municipio', () => {
  const c = cerca(state(full), pueblo as never, NOW); assert.deepEqual(c.lines.map((l) => l.feature.kind), ['ayaz', 'ayaz', 'yangin', 'yangin', 'trafico', 'trafico', 'trafico']); assert.equal(c.lines[4]!.title, 'golpe, accidente');
  assert.deepEqual(cerca(state(full), lejos as never, NOW), { lines: [], more: 0, unknown: [], gaps: [], loading: false });
  assert.deepEqual(cerca(state({ ...full, trafico: layer([], 'stale') }), lejos as never, NOW).unknown, ['carreteras']); assert.equal(cerca(state({}), lejos as never, NOW).loading, true);
});
test('dentro, fuera y al borde de una zona', () => {
  assert.equal(inside(pueblo, box), true); assert.equal(edgeKm(pueblo, box), 0); assert.equal(edgeKm(pueblo, []), Infinity);
  assert.ok(Math.abs(edgeKm({ lon: -3.5, lat: 41.1 }, box) - 11.06) < 0.1);
});
test('fechas y nombres que se entienden', () => {
  const now = new Date(NOW); assert.deepEqual([iso(-24), iso(2), iso(12)].map((t) => cuando(t, -3, now)), ['ayer, 13:00', 'hoy, 15:00', 'mañana, 01:00']); assert.equal(cuando(iso(2), -16, now), 'hoy, 14:00');
  assert.match(fmtDateTime('2020-11-21T17:50:51Z')!, /^21 nov 2020, 18:50$/);
  assert.deepEqual([-24, -24 * 70, -24 * 1134].map((h) => fmtAge(iso(h), NOW)), ['hace 1 día', 'hace 2 meses', 'hace 3 años']);
  assert.deepEqual(['SE FUENGIROLA.MA', 'S KHENIFRA.MAC', 'GOLFO DE CÁDIZ', 'SW CABO DE SAN VICENTE', 'AZORES-CABO DE SAN VICENTE'].map(lugarSismo), ['Al sureste de Fuengirola', 'Al sur de Khenifra (Marruecos)', 'Golfo de Cádiz', 'Al suroeste de Cabo de San Vicente', 'Azores-Cabo de San Vicente']);
  assert.deepEqual(['EL CIEGO', 'Pardo, El', 'Algorta (BBIZI2)'].map(natural), ['El Ciego', 'El Pardo', 'Algorta (BBIZI2)']);
});
