import assert from 'node:assert/strict';
import { test } from 'node:test';
import { bitmap } from './bitmap.ts';

test('tres fallos seguidos: se deja de preguntar a ese servidor, y solo a ese', async () => {
  let calls = 0, up = false;
  Object.assign(globalThis, {
    createImageBitmap: async () => ({ ok: true }),
    fetch: async (u: string) => { calls++; if (u.includes('caido') && !up) throw new Error('sin respuesta'); return new Response('x', u.includes('falta') ? { status: 404 } : { headers: { 'content-type': 'image/webp' } }); },
  });
  const caido = () => assert.rejects(bitmap('https://caido.es/1.webp'));
  await caido(); await caido(); up = true; assert.ok(await bitmap('https://caido.es/1.webp')); up = false; // un acierto pone la cuenta a cero
  await caido(); await caido(); await caido(); assert.equal(calls, 6);
  await caido(); assert.equal(calls, 6);
  assert.ok(await bitmap('https://otro.es/1.webp')); assert.equal(await bitmap('https://otro.es/falta.webp'), null);
});
