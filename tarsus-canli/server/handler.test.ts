import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { cached, handle } from './handler.ts';
import { meta as ucak, quota } from './sources/ucak.ts';
import { crc32 } from 'node:zlib';
import { fetchTrafico } from './sources/trafico.ts';

console.error = () => {};
const req = (path: string) => handle(new Request(`http://x${path}`));

test('caché: comparte la llamada, sirve lo último bueno y no martillea', async () => {
  let t = 0, calls = 0, fail = false;
  const read = cached(60, async () => { calls++; if (fail) throw new Error('caída'); return calls; }, () => t);
  assert.deepEqual(await Promise.all([read(), read()]), [{ value: 1, ok: true }, { value: 1, ok: true }]);
  assert.equal(calls, 1);
  fail = true;
  t = 61_000;
  assert.deepEqual(await read(), { value: 1, ok: false });
  t = 62_000;
  await read();
  assert.equal(calls, 2);
  fail = false;
  t = 100_000;
  assert.deepEqual(await read(), { value: 3, ok: true });
});

test('cuota de ucak: nunca más de ráfaga + reposición en 24 h', () => {
  let t = 0, used = 0;
  const take = quota(150, 350, () => t);
  for (; t < 86_400_000; t += 180_000) if (take(3)) used += 3;
  assert.ok(used <= 500 && used > 450, String(used));
});

test('ucak: una pestaña abierta todo el día no agota la cuota', () => {
  let t = 0, next = 0, denied = 0, used = 0;
  const take = quota(60, 440, () => t);
  for (; t < 86_400_000; t += 60_000) if (t >= next) { if (take(3)) used += 3; else denied++; next = t + ucak.ttl * 1000; }
  assert.equal(denied, 0); assert.ok(used <= 500, String(used));
});

test('ucak: la red de entrega no reparte posiciones vencidas', async (t) => {
  const adsb = readFileSync(new URL('./fixtures/adsb.json', import.meta.url), 'utf8');
  t.mock.method(globalThis, 'fetch', async () => new Response(adsb));
  const r = await req('/api/capa?id=ucak');
  assert.equal((await r.json() as any).status, 'ok'); assert.doesNotMatch(r.headers.get('cache-control')!, /while-revalidate/);
});

test('imagen: la marca cambia si cambia el contenido, aunque sea del mismo día', async (t) => {
  const png = readFileSync(new URL('./fixtures/kar.png', import.meta.url));
  t.mock.method(globalThis, 'fetch', async () => new Response(png, { headers: { 'content-type': 'image/png' } }));
  const r = await req('/api/raster?id=kar');
  assert.equal(r.headers.get('etag'), `"kar-${crc32(new Uint8Array(await r.arrayBuffer()))}"`);
});

test('ids fuera de la lista blanca: 400', async () => {
  for (const p of ['/api/capa?id=nope', '/api/capa?id=__proto__', '/api/capa', '/api/raster?id=constructor'])
    assert.equal((await req(p)).status, 400, p);
});

test('tráfico: si Cataluña no responde, la capa lo dice', async (t) => {
  const dgt = readFileSync(new URL('./fixtures/dgt.xml', import.meta.url), 'utf8');
  t.mock.method(globalThis, 'fetch', async (u: string) => (u.includes('dgt.es') ? new Response(dgt) : u.includes('euskadi') ? Response.json({ totalPages: 1, incidences: [] }) : new Response('<html>mantenimiento</html>')));
  const l = await fetchTrafico();
  assert.ok(l.items.length); assert.equal(l.partial?.text, 'Sin datos de Cataluña ahora'); assert.ok(['08', '48'].every((p) => l.partial!.prov!.includes(p)));
});

test('fuente caída sin dato previo, luego buena', async (t) => {
  let up = false;
  const csv = 'cod_estacion,nombre,tipo,latitud,longitud,activa,fecha,indice,debido_a\n1,X,FONDO,40,-3,true,'
    + `${new Date().toISOString().slice(0, 19)},2,O3\n`;
  t.mock.method(globalThis, 'fetch', async () => new Response(up ? csv : 'no', { status: up ? 200 : 500 }));
  t.mock.timers.enable({ apis: ['Date'], now: Date.now() });

  const bad = await req('/api/capa?id=olcum');
  assert.equal(bad.status, 503);
  assert.equal((await req('/api/capa?id=olcum&x=1')).status, 400);
  assert.equal(bad.headers.get('cache-control'), 'public, s-maxage=30, stale-if-error=86400');
  assert.deepEqual([(await bad.json() as any).status, (await (await req('/api/capa?id=olcum')).json() as any).items], ['error', []]);
  assert.equal((await req('/api/raster?id=bulut')).status, 502);

  up = true;
  t.mock.timers.tick(31_000);
  const good = await req('/api/capa?id=olcum');
  assert.match(good.headers.get('cache-control')!, /s-maxage=3600, stale-while-revalidate=3600, stale-if-error=86400/);
  assert.equal((await good.json() as any).status, 'ok');
  const again = await handle(new Request('http://x/api/capa?id=olcum', { headers: { 'If-None-Match': good.headers.get('etag')! } }));
  assert.deepEqual([again.status, await again.text()], [304, '']); // lo que no ha cambiado no se vuelve a mandar
  t.mock.timers.tick(3_000_000); // a la red de entrega solo se le deja lo que falta
  assert.match((await req('/api/capa?id=olcum')).headers.get('cache-control')!, /s-maxage=600,/);

  up = false;
  t.mock.timers.tick(601_000);
  const stale = await (await req('/api/capa?id=olcum')).json() as any;
  assert.deepEqual([stale.status, stale.items.length], ['stale', 1]);
});
