import assert from 'node:assert/strict';
import { test } from 'node:test';
import type { Ayaz, Layer } from '../../shared/contract.ts';
import { bySeverity, rasterStatus, settle } from './vigencia.ts';

const T = Date.parse('2026-12-31T00:01:00Z'), iso = (min: number) => new Date(T + min * 60_000).toISOString();
const layer = (id: string, items: object[], fetched = -1, updated: string | null = iso(fetched)) =>
  ({ id, updatedAt: updated, fetchedAt: iso(fetched), status: 'ok', source: { name: '', url: '', license: '' }, items }) as unknown as Layer<any>;
const aviso = (level: string, from: number, to: number, active: boolean) => ({ id: level + from, level, onset: iso(from), expires: iso(to), active }) as Ayaz;

test('un aviso caducado desaparece y uno previsto entra en vigor sin volver a pedir datos', () => {
  const l = settle(layer('ayaz', [aviso('rojo', -120, -2, true), aviso('naranja', -1, 60, false), aviso('amarillo', 30, 60, false)]), T);
  assert.deepEqual(l.items.map((a) => [a.level, a.active]), [['naranja', true], ['amarillo', false]]);
});
test('en una zona con varios ayaz manda el vigente y luego el más grave', () => {
  assert.deepEqual([aviso('amarillo', 10, 90, false), aviso('naranja', 20, 90, false), aviso('amarillo', -10, 90, true)].sort(bySeverity).map((a) => a.id), ['amarillo-10', 'naranja20', 'amarillo10']);
});
test('una respuesta «ok» vieja se marca atrasada', () => {
  assert.equal(settle(layer('trenes', [], -4), T).status, 'ok');
  assert.equal(settle(layer('trenes', [], -6), T).status, 'stale');
  assert.equal(settle(layer('energia', [{}], -1, iso(-180)), T).status, 'stale');
});
test('posiciones y focos fuera de plazo no se pintan', () => {
  assert.equal(settle(layer('ucak', [{ at: iso(-2) }, { at: iso(-16) }]), T).items.length, 1);
  assert.equal(settle(layer('barcos', [{ at: iso(-100) }, { at: iso(-190) }]), T).items.length, 1);
  assert.equal(settle(layer('yangin', [{ at: iso(-60) }, { at: iso(-1500) }]), T).items.length, 1);
});
test('imágenes de satélite', () => assert.deepEqual([undefined, null, iso(-30), iso(-80)].map((t) => rasterStatus(t, T)), ['pending', 'error', 'ok', 'stale']));
